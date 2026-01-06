import sqlite3
from typing import List, Dict, Any, Optional
from datetime import datetime

DB_PATH = "/data/scraper_ppp.db"

def _conn():
    return sqlite3.connect(DB_PATH)

def init_db():
    con = _conn()
    cur = con.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS runs (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      created_at TEXT NOT NULL,
      url TEXT NOT NULL,
      mode TEXT NOT NULL,
      selector TEXT,
      status TEXT NOT NULL,
      items_count INTEGER NOT NULL,
      error TEXT
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS items (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      run_id INTEGER NOT NULL,
      field TEXT NOT NULL,
      value TEXT NOT NULL,
      extra TEXT,
      FOREIGN KEY(run_id) REFERENCES runs(id) ON DELETE CASCADE
    )
    """)
    con.commit()
    con.close()

def create_run(url: str, mode: str, selector: str, status: str, items_count: int, error: str = "") -> int:
    con = _conn()
    cur = con.cursor()
    created_at = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    cur.execute(
        "INSERT INTO runs (created_at, url, mode, selector, status, items_count, error) VALUES (?,?,?,?,?,?,?)",
        (created_at, url, mode, selector or "", status, items_count, error or "")
    )
    run_id = cur.lastrowid
    con.commit()
    con.close()
    return run_id

def add_items(run_id: int, rows: List[Dict[str, str]]):
    if not rows:
        return
    con = _conn()
    cur = con.cursor()
    cur.executemany(
        "INSERT INTO items (run_id, field, value, extra) VALUES (?,?,?,?)",
        [(run_id, r.get("field",""), r.get("value",""), r.get("extra","")) for r in rows]
    )
    con.commit()
    con.close()

def list_runs(limit: int = 20) -> List[Dict[str, Any]]:
    con = _conn()
    cur = con.cursor()
    cur.execute("SELECT id, created_at, url, mode, selector, status, items_count, error FROM runs ORDER BY id DESC LIMIT ?", (limit,))
    rows = cur.fetchall()
    con.close()
    keys = ["id","created_at","url","mode","selector","status","items_count","error"]
    return [dict(zip(keys, r)) for r in rows]

def get_run(run_id: int) -> Optional[Dict[str, Any]]:
    con = _conn()
    cur = con.cursor()
    cur.execute("SELECT id, created_at, url, mode, selector, status, items_count, error FROM runs WHERE id=?", (run_id,))
    r = cur.fetchone()
    con.close()
    if not r:
        return None
    keys = ["id","created_at","url","mode","selector","status","items_count","error"]
    return dict(zip(keys, r))

def get_items(run_id: int, limit: int = 300) -> List[Dict[str, str]]:
    con = _conn()
    cur = con.cursor()
    cur.execute("SELECT field, value, extra FROM items WHERE run_id=? LIMIT ?", (run_id, limit))
    rows = cur.fetchall()
    con.close()
    return [{"field": a, "value": b, "extra": c or ""} for (a,b,c) in rows]

def delete_run(run_id: int) -> None:
    con = _conn()
    cur = con.cursor()
    cur.execute("DELETE FROM items WHERE run_id=?", (run_id,))
    cur.execute("DELETE FROM runs WHERE id=?", (run_id,))
    con.commit()
    con.close()
