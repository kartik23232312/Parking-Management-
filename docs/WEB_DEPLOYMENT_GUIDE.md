# ParkSmart Web Edition — Deployment & Hosting Guide

ParkSmart is a **pure Web Application** (`python main.py` / `python web_app.py` / `wsgi:application`) powered by Python's standard-library WSGI engine, SQLite database with WAL mode, RBAC security, decimal billing engine, printable official receipts, and TQM Q09 Bug Tracker.

---

## 1. Run Locally in Your Browser

No extra web framework installation is required — the web backend uses Python's standard-library WSGI server (`wsgiref` + `ThreadingMixIn`).

```bash
# Optional: Seed demo data (Admin: admin / Admin@1234, Attendant: attendant_demo / Attendant@1234)
python web_app.py --demo

# Start web server on http://127.0.0.1:8000 and open in browser
python web_app.py --open
```

If you haven't seeded demo data, the website opens the **First-Run Administrator Setup Wizard** automatically so you can create your own Admin credentials securely.

---

## 2. Deploy Online (Upload to a Website)

### Option A: Render (Recommended — Free Tier & Blueprint Ready)
This repository includes [`render.yaml`](../render.yaml) and [`Procfile`](../Procfile).
1. Push your project to GitHub (`git push origin main`).
2. Create a free account at [render.com](https://render.com).
3. Click **New + → Blueprint** (or **Web Service**) and connect your `Parking-Management-` repository.
4. Render automatically detects `render.yaml`:
   - **Build Command:** `pip install -r requirements-web.txt`
   - **Start Command:** `gunicorn wsgi:application --bind 0.0.0.0:$PORT --workers 2 --threads 4`
   - **Health Check:** `/api/health`
5. Click **Deploy**. Once live, open your `https://<your-app>.onrender.com` URL and complete the First-Run Setup!

> **Note on Persistent Data on Free Hosting:** Free ephemeral instances reset local disk files on redeploy/sleep. To preserve `parksmart.db` permanently on Render, attach a persistent disk (e.g., mounted at `/var/data`) and set environment variable `PARKSMART_DB_PATH=/var/data/parksmart.db`.

---

### Option B: Railway
1. Push your project to GitHub.
2. Go to [railway.app](https://railway.app) → **New Project → Deploy from GitHub Repo**.
3. Railway automatically reads `Procfile` and `requirements.txt`.
4. (Optional) Add a **Volume** mounted at `/data` and set `PARKSMART_DB_PATH=/data/parksmart.db` + `PARKSMART_SECRET_KEY=<random-secret>`.

---

### Option C: PythonAnywhere
1. Create a free account at [pythonanywhere.com](https://www.pythonanywhere.com).
2. Upload the project folder (or `git clone` it in a Bash console into `/home/<username>/Parking-Management-`).
3. Go to the **Web** tab → **Add a new web app** → **Manual configuration** → **Python 3.12**.
4. Open the **WSGI configuration file** and replace its contents with:
   ```python
   import sys
   path = '/home/<your-username>/Parking-Management-'
   if path not in sys.path:
       sys.path.insert(0, path)

   from wsgi import application
   ```
5. Click **Reload** and open `https://<your-username>.pythonanywhere.com`.

---

### Option D: Docker (Any VPS, Cloud Run, Fly.io, DigitalOcean)
```bash
docker build -t parksmart-web .
docker run -p 8000:8000 -v parksmart_data:/app/data -e PARKSMART_SECRET_KEY="change-me" parksmart-web
```

---

## 3. Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `PORT` | `8000` | Port bound by `web_app.py` / Gunicorn |
| `HOST` | `0.0.0.0` | Network interface bound by `web_app.py` |
| `PARKSMART_DB_PATH` | `data/parksmart.db` | Custom SQLite path (useful for persistent cloud volumes) |
| `PARKSMART_SECRET_KEY` | Auto-generated & saved in SQLite | Secret key for HMAC-SHA256 session cookies |
