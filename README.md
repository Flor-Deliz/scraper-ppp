Aplicación web desplegada en **AWS EC2 (Ubuntu)** que permite buscar **prácticas pre-profesionales** ingresando solo la **carrera** (y ubicación opcional).  
Integra un enfoque **multi-fuente**:

- ✅ **Computrabajo** (scraping)
- ✅ **Indeed** (scraping básico)
- 🔗 **Google Jobs** (link de búsqueda)
- 🔗 **LinkedIn** (link de búsqueda)

Incluye **historial en SQLite** y **exportación CSV** para evidencias (PPP).

---

## 📌 Funcionalidades (PPP)
- Búsqueda por **carrera** y **ubicación opcional**
- Selector de **fuente** (multi-fuente)
- Resultados en tabla web
- **Historial** de consultas (SQLite)
- Exportación de historial a **CSV**
- Healthcheck (`/health`) para monitoreo

---

## 🧱 Arquitectura
Browser → (HTTP/80) → AWS EC2 (Docker + FastAPI) → (HTTP/HTTPS) → Portales de empleo

Persistencia: **SQLite** dentro de un volumen Docker (`/data/app.db`).

---

## 🛣️ Endpoints
- `/` → Formulario de búsqueda
- `/practicas/run` (POST) → Ejecuta scraping / genera links
- `/history` → Historial (últimos 200)
- `/export.csv` → Descarga CSV del historial
- `/health` → Estado del servicio

---

## ⚙️ Requisitos
- Ubuntu 22.04/24.04 (AWS)
- Docker instalado
- Puertos abiertos en AWS Security Group:
  - `80/tcp` (HTTP)
  - `22/tcp` (SSH) — recomendado restringir por IP
