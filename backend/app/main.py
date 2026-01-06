from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse, StreamingResponse
import requests
from bs4 import BeautifulSoup
from urllib.parse import quote_plus, urljoin
import sqlite3
from datetime import datetime
import csv
import io
import os

APP_TITLE = "Buscador de Prácticas PPP (AWS)"
DB_PATH = os.environ.get("DB_PATH", "/data/app.db")

app = FastAPI(title=APP_TITLE)

# -------------------------
# DB
# -------------------------
def db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
      CREATE TABLE IF NOT EXISTS practicas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        carrera TEXT NOT NULL,
        ubicacion TEXT,
        fuente TEXT NOT NULL,
        titulo TEXT NOT NULL,
        empresa TEXT,
        lugar TEXT,
        modalidad TEXT,
        horario TEXT,
        link TEXT NOT NULL
      );
    """)
    return conn

def insert_rows(rows):
    conn = db()
    cur = conn.cursor()
    cur.executemany("""
      INSERT INTO practicas
      (created_at, carrera, ubicacion, fuente, titulo, empresa, lugar, modalidad, horario, link)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, rows)
    conn.commit()
    conn.close()

def fetch_history(limit=200):
    conn = db()
    cur = conn.cursor()
    cur.execute("""
      SELECT id, created_at, carrera, ubicacion, fuente, titulo, empresa, lugar, modalidad, horario, link
      FROM practicas
      ORDER BY id DESC
      LIMIT ?
    """, (limit,))
    data = cur.fetchall()
    conn.close()
    return data

# -------------------------
# Helpers
# -------------------------
def headers():
    return {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) ScraperPPP/1.0",
        "Accept-Language": "es-PE,es;q=0.9,en;q=0.8",
    }

def clean(txt: str) -> str:
    return " ".join((txt or "").split())

# -------------------------
# Scrapers (safe/public)
# -------------------------
def scrape_computrabajo(carrera: str, ubicacion: str, limit: int = 20):
    base = "https://pe.computrabajo.com"
    q = f"practicas pre profesionales {carrera}".strip()
    if ubicacion:
        q = f"{q} {ubicacion}"
    url = f"{base}/trabajo-de-practicas-preprofesionales?e={quote_plus(q)}"

    r = requests.get(url, headers=headers(), timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    cards = soup.select("article.box_offer")
    out = []
    for card in cards[:limit]:
        a = card.select_one("h2 a")
        if not a:
            continue
        title = clean(a.get_text(" ", strip=True))
        link = urljoin(base, a.get("href", ""))

        company = ""
        c = card.select_one("p.fs16")
        if c:
            company = clean(c.get_text(" ", strip=True))

        place = ""
        p = card.select_one("p.fs13")
        if p:
            place = clean(p.get_text(" ", strip=True))

        out.append({
            "fuente": "Computrabajo",
            "titulo": title,
            "empresa": company,
            "lugar": place,
            "modalidad": "",
            "horario": "",
            "link": link,
        })
    return out, url

def scrape_indeed(carrera: str, ubicacion: str, limit: int = 20):
    # Indeed cambia HTML a veces; este es scraping básico de listados
    base = "https://pe.indeed.com"
    q = f"practicas pre profesionales {carrera}".strip()
    params = f"q={quote_plus(q)}"
    if ubicacion:
        params += f"&l={quote_plus(ubicacion)}"
    url = f"{base}/jobs?{params}"

    r = requests.get(url, headers=headers(), timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    out = []
    cards = soup.select("a.tapItem")
    for card in cards[:limit]:
        title = clean(card.get_text(" ", strip=True))[:140]
        link = card.get("href", "")
        link = urljoin(base, link)

        # empresa/lugar no siempre fácil; intentamos aproximación
        company = ""
        comp = card.select_one('[data-testid="company-name"]')
        if comp:
            company = clean(comp.get_text(" ", strip=True))

        place = ""
        loc = card.select_one('[data-testid="text-location"]')
        if loc:
            place = clean(loc.get_text(" ", strip=True))

        out.append({
            "fuente": "Indeed",
            "titulo": title,
            "empresa": company,
            "lugar": place,
            "modalidad": "",
            "horario": "",
            "link": link,
        })
    return out, url

def link_google_jobs(carrera: str, ubicacion: str):
    q = f"practicas pre profesionales {carrera}".strip()
    if ubicacion:
        q = f"{q} {ubicacion}"
    url = f"https://www.google.com/search?q={quote_plus(q)}&ibp=htl;jobs"
    return [{
        "fuente": "Google Jobs (link)",
        "titulo": f"Ver resultados en Google Jobs para: {q}",
        "empresa": "",
        "lugar": ubicacion,
        "modalidad": "",
        "horario": "",
        "link": url,
    }], url

def link_linkedin(carrera: str, ubicacion: str):
    # Sin scraping (PPP seguro). Solo generamos el link de búsqueda.
    q = f"practicas pre profesionales {carrera}".strip()
    if ubicacion:
        q = f"{q} {ubicacion}"
    url = f"https://www.linkedin.com/jobs/search/?keywords={quote_plus(q)}"
    return [{
        "fuente": "LinkedIn (link)",
        "titulo": f"Abrir búsqueda en LinkedIn para: {q}",
        "empresa": "",
        "lugar": ubicacion,
        "modalidad": "",
        "horario": "",
        "link": url,
    }], url

# -------------------------
# UI
# -------------------------
def page_layout(body: str) -> str:
    return f"""
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{APP_TITLE}</title>
  <style>
    body {{ font-family: system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif; background:#0b1220; color:#e6edf7; margin:0; padding:24px; }}
    .container {{ max-width: 1050px; margin: 0 auto; }}
    .card {{ background:#0f1a2f; border:1px solid #1e2a45; border-radius:14px; padding:18px; margin:14px 0; }}
    h1 {{ margin:0 0 6px; font-size:28px; }}
    .muted {{ color:#9fb0cf; }}
    input, select {{ width:100%; padding:12px; border-radius:10px; border:1px solid #2a3b5f; background:#0b1324; color:#e6edf7; margin-top:6px; }}
    label {{ display:block; margin-top:10px; font-weight:600; }}
    button {{ margin-top:14px; padding:12px 16px; border:0; border-radius:12px; background:#3aa0ff; color:#08101f; font-weight:700; cursor:pointer; }}
    a {{ color:#7bc7ff; text-decoration:none; }}
    table {{ width:100%; border-collapse:collapse; }}
    th, td {{ border-bottom:1px solid #223457; padding:10px; vertical-align:top; }}
    th {{ text-align:left; color:#bcd0f5; }}
    .topbar {{ display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap; }}
    .btnlink {{ display:inline-block; padding:10px 14px; border-radius:12px; border:1px solid #2a3b5f; background:#0b1324; color:#e6edf7; }}
    .pill {{ display:inline-block; padding:4px 10px; border-radius:999px; border:1px solid #2a3b5f; margin-right:6px; color:#bcd0f5; }}
  </style>
</head>
<body><div class="container">{body}</div></body></html>
"""

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/", response_class=HTMLResponse)
def home():
    body = f"""
    <div class="topbar">
      <div>
        <h1>Buscador de Prácticas Pre-Profesionales (PPP)</h1>
        <div class="muted">Busca por carrera (y ubicación opcional) en múltiples fuentes. Historial en SQLite + exportación CSV.</div>
      </div>
      <div>
        <a class="btnlink" href="/history">Historial</a>
      </div>
    </div>

    <div class="card">
      <form method="post" action="/practicas/run">
        <label>Carrera (solo carrera)</label>
        <input name="carrera" placeholder="Ej: Ingeniería Informática, Administración, Contabilidad" required>

        <label>Ubicación (opcional)</label>
        <input name="ubicacion" placeholder="Ej: Cusco, Lima, Remoto">

        <label>Fuente</label>
        <select name="fuente">
          <option value="computrabajo">Computrabajo (scraping)</option>
          <option value="indeed">Indeed (scraping básico)</option>
          <option value="google_jobs">Google Jobs (link)</option>
          <option value="linkedin">LinkedIn (link)</option>
        </select>

        <button type="submit">Buscar prácticas</button>
      </form>

      <div style="margin-top:10px" class="muted">
        Nota PPP: LinkedIn y algunos portales bloquean scraping (antibot/login). Por eso aquí se entrega como enlace de búsqueda (seguro y profesional).
      </div>
    </div>

    <div class="card">
      <h3>Buenas prácticas (PPP)</h3>
      <ul>
        <li>Usa timeouts, límites y User-Agent (ya incluido).</li>
        <li>Evita login y sitios con antibot para pruebas iniciales.</li>
        <li>Guarda evidencias: historial, CSV, logs Docker, capturas.</li>
      </ul>
    </div>
    """
    return page_layout(body)

@app.post("/practicas/run", response_class=HTMLResponse)
def practicas_run(carrera: str = Form(...), ubicacion: str = Form(""), fuente: str = Form("computrabajo")):
    carrera = carrera.strip()
    ubicacion = ubicacion.strip()

    if fuente == "computrabajo":
        items, used_url = scrape_computrabajo(carrera, ubicacion, limit=20)
    elif fuente == "indeed":
        items, used_url = scrape_indeed(carrera, ubicacion, limit=20)
    elif fuente == "google_jobs":
        items, used_url = link_google_jobs(carrera, ubicacion)
    elif fuente == "linkedin":
        items, used_url = link_linkedin(carrera, ubicacion)
    else:
        items, used_url = [], ""

    now = datetime.utcnow().isoformat(timespec="seconds")
    rows = []
    for it in items:
        rows.append((now, carrera, ubicacion, it["fuente"], it["titulo"], it.get("empresa",""), it.get("lugar",""),
                    it.get("modalidad",""), it.get("horario",""), it["link"]))
    if rows:
        insert_rows(rows)

    body = f"""
    <div class="topbar">
      <div>
        <h1>Resultados</h1>
        <div class="muted">Consulta: <span class="pill">{carrera}</span> <span class="pill">{ubicacion or "Sin ubicación"}</span> — Fuente: <span class="pill">{fuente}</span></div>
        <div class="muted">URL usada (evidencia PPP): <a href="{used_url}" target="_blank" rel="noopener">{used_url}</a></div>
      </div>
      <div>
        <a class="btnlink" href="/">Nueva búsqueda</a>
        <a class="btnlink" href="/history">Historial</a>
      </div>
    </div>

    <div class="card">
      <table>
        <tr><th>#</th><th>Título</th><th>Empresa</th><th>Lugar</th><th>Fuente</th><th>Link</th></tr>
        {''.join([f"<tr><td>{i+1}</td><td>{it['titulo']}</td><td>{it.get('empresa','')}</td><td>{it.get('lugar','')}</td><td>{it['fuente']}</td><td><a href='{it['link']}' target='_blank' rel='noopener'>Abrir</a></td></tr>" for i,it in enumerate(items)]) if items else "<tr><td colspan='6'>No se encontraron resultados. Prueba otra carrera o agrega ubicación.</td></tr>"}
      </table>
    </div>
    """
    return page_layout(body)

@app.get("/history", response_class=HTMLResponse)
def history():
    data = fetch_history(limit=200)
    body = f"""
    <div class="topbar">
      <div>
        <h1>Historial (últimos 200)</h1>
        <div class="muted">SQLite: {DB_PATH}</div>
      </div>
      <div>
        <a class="btnlink" href="/">Inicio</a>
        <a class="btnlink" href="/export.csv">Exportar CSV</a>
      </div>
    </div>

    <div class="card">
      <table>
        <tr>
          <th>ID</th><th>Fecha</th><th>Carrera</th><th>Ubicación</th><th>Fuente</th>
          <th>Título</th><th>Empresa</th><th>Lugar</th><th>Link</th>
        </tr>
        {''.join([f"<tr><td>{r[0]}</td><td>{r[1]}</td><td>{r[2]}</td><td>{r[3] or ''}</td><td>{r[4]}</td><td>{r[5]}</td><td>{r[6] or ''}</td><td>{r[7] or ''}</td><td><a href='{r[10]}' target='_blank' rel='noopener'>Abrir</a></td></tr>" for r in data]) if data else "<tr><td colspan='9'>Aún no hay historial. Haz una búsqueda.</td></tr>"}
      </table>
    </div>
    """
    return page_layout(body)

@app.get("/export.csv")
def export_csv():
    data = fetch_history(limit=2000)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id","created_at","carrera","ubicacion","fuente","titulo","empresa","lugar","modalidad","horario","link"])
    for r in data:
        writer.writerow([r[0],r[1],r[2],r[3],r[4],r[5],r[6],r[7],r[8],r[9],r[10]])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition":"attachment; filename=practicas_ppp.csv"}
    )
