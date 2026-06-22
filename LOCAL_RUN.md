# Local Run Without Docker

This guide walks you through running HomeService end-to-end on your own machine without Docker. You'll run a local PostgreSQL with the PostGIS extension, local Redis, a Python virtual environment for the Django backend and Celery workers, and the Vite dev server for the frontend.

If anything below fails, jump to [Troubleshooting](#troubleshooting) — every common failure has a fix listed.

---

## 1. System requirements

| Component | Version | Required for |
| --- | --- | --- |
| Python | 3.12+ | Backend |
| Node.js | 20+ | Frontend |
| PostgreSQL | 14+ | Backend storage |
| PostGIS | 3.x extension | Geo queries (master radius / order location) |
| Redis | 6+ | Celery broker, Channels layer |
| GDAL, GEOS, PROJ | system libs | GeoDjango (PointField, distance) |

The GeoDjango system libraries (`GDAL`, `GEOS`, `PROJ`) are **required** even for local dev — there is no SQLite fallback in this project, by design.

### Install on macOS (Homebrew)

```bash
brew install python@3.12 node postgresql@16 postgis redis gdal geos proj
brew services start postgresql@16
brew services start redis
```

### Install on Ubuntu / Debian

```bash
sudo apt update
sudo apt install -y python3.12 python3.12-venv python3-pip \
    nodejs npm \
    postgresql postgresql-contrib postgresql-postgis postgis \
    redis-server \
    gdal-bin libgdal-dev libgeos-dev libproj-dev binutils
sudo systemctl enable --now postgresql redis-server
```

### Install on Windows

Windows is the rough path — recommended approach is **WSL2 with Ubuntu** and the Ubuntu commands above. Native Windows works too with [OSGeo4W](https://trac.osgeo.org/osgeo4w/) for GDAL/GEOS/PROJ, the official Python installer, [Memurai](https://www.memurai.com/) or [Redis on Windows](https://github.com/microsoftarchive/redis) for Redis, and [PostgreSQL](https://www.postgresql.org/download/windows/) with the StackBuilder-installed PostGIS bundle. The Python venv activation is the only command that differs (see below).

---

## 2. Database setup

Create a Postgres role and database, then enable PostGIS:

```bash
# Become the postgres superuser. On macOS/Homebrew use your own login; on Ubuntu use postgres.
sudo -u postgres psql        # Ubuntu
# OR
psql postgres                # macOS Homebrew (no sudo needed)

# Inside psql:
CREATE USER homeservice WITH PASSWORD 'homeservice';
CREATE DATABASE homeservice OWNER homeservice;
\c homeservice
CREATE EXTENSION IF NOT EXISTS postgis;
GRANT ALL ON SCHEMA public TO homeservice;
ALTER USER homeservice CREATEDB;       -- needed so pytest can create the test DB
\q
```

Verify the extension:

```bash
psql -U homeservice -d homeservice -h localhost -c "SELECT PostGIS_full_version();"
```

You should see the PostGIS version string.

---

## 3. Backend (Django + DRF + Channels)

### 3.1 Create the virtual environment

```bash
cd backend
python3.12 -m venv .venv
```

Activate it:

| Platform | Command |
| --- | --- |
| macOS / Linux (bash, zsh) | `source .venv/bin/activate` |
| Linux (fish) | `source .venv/bin/activate.fish` |
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` |
| Windows cmd.exe | `.\.venv\Scripts\activate.bat` |
| WSL2 (Ubuntu under Windows) | `source .venv/bin/activate` |

### 3.2 Install Python dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

If `psycopg[binary]` fails on macOS arm64, install the system Postgres dev headers first: `brew install libpq && export LDFLAGS="-L$(brew --prefix libpq)/lib" CPPFLAGS="-I$(brew --prefix libpq)/include"` then re-run `pip install`.

If `Pillow` fails, install `libjpeg` and `zlib` dev headers (`brew install jpeg zlib` on macOS, `sudo apt install libjpeg-dev zlib1g-dev` on Ubuntu).

### 3.3 Create a backend-local .env

Create **`backend/.env`** with these values (this is the non-Docker variant — note `localhost` everywhere):

```ini
# Django
DJANGO_SECRET_KEY=dev-local-not-for-production
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Database (local PostgreSQL with PostGIS)
POSTGRES_DB=homeservice
POSTGRES_USER=homeservice
POSTGRES_PASSWORD=homeservice
POSTGRES_HOST=localhost
POSTGRES_PORT=5432

# Redis (single local instance, db 0 for Celery + Channels)
REDIS_URL=redis://localhost:6379/0

# CORS — the Vite dev server origin
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

# Domain knobs
CONFIRM_DELAY_MINUTES=60
DISPUTE_JUDGES_COUNT=3
REVIEW_AUTO_PUBLISH_DAYS=7
OTP_TTL_SECONDS=300

# Providers
PAYMENT_PROVIDER=mock
SMS_PROVIDER=dev
```

> Note: `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` are read from `REDIS_URL` directly by `config/celery.py` (Django settings derive them from `REDIS_URL`). You don't need to set them separately, but if you want to point Celery at a different Redis DB you can override them by adding `CELERY_BROKER_URL=redis://localhost:6379/1` to the env and modifying `config/celery.py` — not required for the default setup.

### 3.4 Run system check & migrations

```bash
python manage.py check
python manage.py migrate
```

Expected: `System check identified no issues (0 silenced).` followed by Django applying every migration including the 10 handwritten ones (users, categories, profiles, orders, payments, chat, notifications, reviews, disputes, support).

### 3.5 Seed demo data

```bash
python manage.py seed_demo_data
```

Expected final line: `Seed complete.` plus the three demo phone numbers.

### 3.6 Run the Django dev server

For HTTP-only development, the built-in `runserver` is fine:

```bash
python manage.py runserver 0.0.0.0:8000
```

Browse `http://localhost:8000/api/docs/` — you should see the Swagger UI. Browse `http://localhost:8000/admin/` for the Django admin (create a superuser first with `python manage.py createsuperuser` if you want admin access).

**WebSockets require ASGI**, so for full feature parity (live chat + live notifications) use Daphne instead:

```bash
pip install daphne   # already in requirements.txt
daphne -b 0.0.0.0 -p 8000 config.asgi:application
```

`runserver` will serve HTTP fine but `ws://localhost:8000/ws/...` connections will fail because Django's dev server doesn't speak ASGI. Use Daphne for any real testing.

---

## 4. Celery (worker + beat)

Celery has to talk to the same Redis as Channels. Run these in **two separate terminals**, each with the virtual environment activated:

**Terminal A — worker:**

```bash
cd backend
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
celery -A config worker -l info
```

Expected: a banner ending with `[tasks]` listing `apps.payments.tasks.scheduled_payout`, `apps.users.tasks.expire_old_otps`, etc., followed by `celery@<host> ready.`

**Terminal B — beat (scheduler):**

```bash
cd backend
source .venv/bin/activate
celery -A config beat -l info
```

Expected: `beat: Starting...` and periodic logs like `Scheduler: Sending due task expire-old-otps`.

You can skip Celery if you only want to click around the UI manually — payouts will sit in `scheduled` status instead of moving to `paid`, but order/dispute/emergency flows will work. For full coverage run both.

---

## 5. Frontend (React + Vite)

In a fresh terminal:

```bash
cd frontend
npm install
npm run dev
```

Expected: `VITE v5.x.x ready in NNN ms` and the local URL printed (default `http://localhost:5173`).

Open `http://localhost:5173`. The HomePage loads with sign-in / register links. Demo phones:

| Role | Phone |
| --- | --- |
| customer | `+70000000001` |
| master | `+70000000002` |
| support | `+70000000003` |

OTP codes appear in the Django console (the dev SMS provider logs them) and also in the response body while `DEBUG=True`.

### 5.1 How the frontend reaches the backend

Two equivalent paths — both work without any code changes:

1. **Vite proxy mode (default for `npm run dev`):** when `VITE_API_URL` is unset, axios uses relative URLs (`/api/...`) and Vite's dev proxy forwards them to `http://localhost:8000`. WebSocket connections (`/ws/...`) are also proxied via `vite.config.ts`. This is the simplest path.

2. **Direct CORS mode:** set `VITE_API_URL=http://localhost:8000` before `npm run dev`. Axios then makes absolute requests and the browser does CORS preflights against the backend, which is allowed because `localhost:5173` is listed in `CORS_ALLOWED_ORIGINS`. Use this if you want to host the frontend on a different origin than `localhost:5173`.

### 5.2 Create an optional `frontend/.env.local`

You normally don't need any env vars on the frontend in proxy mode. If you do want direct mode:

```ini
# frontend/.env.local
VITE_API_URL=http://localhost:8000
```

---

## 6. Full local startup checklist

When you bring everything up cold, the order matters:

1. PostgreSQL running and `homeservice` database + PostGIS extension exist.
2. Redis running (`redis-cli ping` returns `PONG`).
3. Backend venv activated, `python manage.py migrate` already applied.
4. (Optional) `python manage.py seed_demo_data` to get demo orders.
5. Backend running with **Daphne** (not `runserver`) if you want WebSockets.
6. Celery worker running.
7. Celery beat running (optional).
8. Frontend `npm run dev` running.
9. Open `http://localhost:5173`.

A typical multi-pane terminal layout:

```
pane 1: daphne -b 0.0.0.0 -p 8000 config.asgi:application
pane 2: celery -A config worker -l info
pane 3: celery -A config beat -l info
pane 4: cd frontend && npm run dev
```

---

## 7. Running the backend test suite locally

```bash
cd backend
source .venv/bin/activate
pytest -x
```

Pytest-django will create a test database `test_homeservice`. The Postgres user must have `CREATEDB` (we set that in section 2). When the test DB is created, pytest-django copies the template — **and PostGIS is not always in the template by default**. If pytest fails on the first run with `type "geometry" does not exist`, run:

```bash
psql -U homeservice -d postgres -h localhost -c "CREATE DATABASE test_homeservice;"
psql -U homeservice -d test_homeservice -h localhost -c "CREATE EXTENSION IF NOT EXISTS postgis;"
pytest -x --reuse-db
```

The `--reuse-db` tells pytest-django not to drop/recreate the database, so the extension persists between runs.

---

## 8. Manual flow you should be able to click through

After everything is up and you've seeded demo data:

1. Open `http://localhost:5173/`, hit **Sign in**, log in with `+70000000001` (customer).
2. You'll land on `/customer`. Click **New order** → fill the form → submit.
3. On the order detail page, click **Pay (mock hold)**. The order should transition to `published`.
4. Open an incognito window, log in with `+70000000002` (master). Go to **Available**. Your published order should appear (the seed assumes the master is configured in Moscow with cleaning/plumbing categories; if you created an order in a different category or far from Moscow it won't show).
5. Click the order → **Take this order** → **Start work** → **Mark done**.
6. Switch back to the customer window. The status shows `work_marked_done` with a cooldown banner. You can shorten the cooldown for testing by editing `Order.can_confirm_after` directly via `python manage.py shell` or by setting `CONFIRM_DELAY_MINUTES=0` in the backend `.env` before creating the order.
7. Click **Confirm completion** — order becomes `confirmed`, a `Payout` row appears, the Celery worker picks it up and marks it `paid`.
8. Open a third window for `+70000000003` (support) and verify the audit log under **Audit log** is empty (no support actions happened yet). To exercise support: from the customer window, raise a 🚨 emergency on a different active order, then switch to support and resolve it. Check the audit log — a row should appear.

---

## 9. Troubleshooting

### 9.1 "type 'geometry' does not exist" on migrate

The PostGIS extension is not enabled on the database Django connects to.

```bash
psql -U homeservice -d homeservice -h localhost -c "CREATE EXTENSION IF NOT EXISTS postgis;"
python manage.py migrate
```

### 9.2 GDAL / GEOS / PROJ "library not found"

`django.contrib.gis` needs these shared libraries at runtime. Symptoms include `OSError: Could not find the GDAL library` or `OSError: dlopen(libgeos_c.1.dylib...)`.

**macOS Homebrew:**

```bash
brew install gdal geos proj
# If Django still can't find them, point it explicitly in your shell rc:
export GDAL_LIBRARY_PATH="$(brew --prefix gdal)/lib/libgdal.dylib"
export GEOS_LIBRARY_PATH="$(brew --prefix geos)/lib/libgeos_c.dylib"
```

**Ubuntu:**

```bash
sudo apt install -y gdal-bin libgdal-dev libgeos-dev libproj-dev binutils
```

**Windows native:** install OSGeo4W, then add its `bin` to PATH and set `GDAL_LIBRARY_PATH=C:\OSGeo4W\bin\gdal303.dll` (version varies). The easier route is WSL2.

### 9.3 Redis: "Connection refused" / "connecting to localhost:6379"

Redis isn't running.

- macOS: `brew services start redis`. Verify: `redis-cli ping` → `PONG`.
- Ubuntu: `sudo systemctl start redis-server`. Verify: `redis-cli ping`.
- Windows: start Memurai/Redis service from Services.msc.

If `redis-cli ping` works but Django/Celery still can't connect, check `REDIS_URL` in `backend/.env` — `redis://localhost:6379/0` is the default; some installs bind to `127.0.0.1` only or use a non-default port.

### 9.4 Celery starts but tasks aren't picked up

- Symptom: Celery worker shows no `Received task ...` lines when you confirm an order.
- Check the broker URL: `celery -A config inspect ping` should succeed.
- Confirm `apps.payments.tasks` is in the worker's task list at startup (the boot banner prints `[tasks]`).
- If `apps.payments.tasks.scheduled_payout` is missing, you ran the worker from the wrong directory. Always run from `backend/` so `config.celery` is importable.

### 9.5 CORS errors in the browser console

Symptom: `Access to XMLHttpRequest at 'http://localhost:8000/api/...' from origin 'http://localhost:5173' has been blocked by CORS policy`.

Fix: make sure `backend/.env` contains:

```
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Restart Django. If you use a different frontend port (e.g. `5174`), add it.

Alternatively, **delete `VITE_API_URL`** from `frontend/.env.local` and let the Vite proxy handle it — then there's no cross-origin request at all.

### 9.6 Frontend calls the wrong host (e.g. `localhost:5173/api/...` returns 404)

This happens when:

- `VITE_API_URL` is unset (so axios uses relative URLs) **and**
- the Vite dev server proxy isn't applying (e.g. you opened a built `dist/` instead of running `npm run dev`).

Either run `npm run dev` (the proxy is dev-server only), or set `VITE_API_URL=http://localhost:8000`.

For a production-style local test:

```bash
cd frontend
VITE_API_URL=http://localhost:8000 npm run build
npm run preview     # serves the dist on 4173 by default
```

You'll need to add `http://localhost:4173` to `CORS_ALLOWED_ORIGINS`.

### 9.7 WebSocket connects but immediately closes

WS close codes used by the backend:

| Code | Meaning |
| --- | --- |
| 4401 | No / invalid JWT in `?token=` |
| 4403 | Authenticated but not a participant of the room |
| 4404 | Chat room doesn't exist (order has no master yet) |

If you see `WebSocket connection to 'ws://localhost:8000/ws/...' failed`, the most common cause is that you're running `python manage.py runserver` instead of Daphne. The dev server doesn't speak ASGI. Switch to:

```bash
daphne -b 0.0.0.0 -p 8000 config.asgi:application
```

### 9.8 Migrations fail with "relation already exists"

Migration replay is confused about state. Easiest recovery:

```bash
# Drop and recreate the schema (loses ALL data):
psql -U homeservice -d postgres -h localhost -c "DROP DATABASE homeservice;"
psql -U homeservice -d postgres -h localhost -c "CREATE DATABASE homeservice OWNER homeservice;"
psql -U homeservice -d homeservice -h localhost -c "CREATE EXTENSION IF NOT EXISTS postgis;"
python manage.py migrate
python manage.py seed_demo_data
```

If the handwritten initial migrations drift from `models.py` (e.g. you change a model), regenerate them:

```bash
# After dropping the database:
rm backend/apps/*/migrations/0001_initial.py
python manage.py makemigrations
python manage.py migrate
```

### 9.9 `seed_demo_data` fails with `IntegrityError`

Run with `--reset` to wipe demo rows before re-seeding:

```bash
python manage.py seed_demo_data --reset
```

This drops only demo data created by the seed (categories, demo users, demo orders). It leaves any other data alone unless it conflicts with the seed phones.

### 9.10 Login works but every subsequent API call returns 401

- Open the browser devtools, Network tab. Confirm `Authorization: Bearer ...` is being sent.
- If yes and you still get 401, your access token is expired and the refresh failed. Open the Application tab → Local Storage → delete `homeservice.access` and `homeservice.refresh`, then sign in again.
- If no, the axios interceptor isn't attaching the header — usually because the page was opened before login and `localStorage` was set after. Hard-refresh.

### 9.11 "EADDRINUSE: address already in use" on `npm run dev`

Another process is on port 5173. Either kill it (`lsof -nP -iTCP:5173 -sTCP:LISTEN` on macOS/Linux) or pick a different port:

```bash
npm run dev -- --port 5174
```

Add `http://localhost:5174` to `CORS_ALLOWED_ORIGINS` if you do.

### 9.12 The frontend looks unstyled

`src/styles/global.css` should be imported by `src/App.tsx`. If you see raw HTML, the import is missing — confirm:

```bash
grep "import './styles/global.css'" frontend/src/App.tsx
```

---

## 10. What's not in this MVP

- No real SMS gateway. The dev provider logs OTPs to console.
- No real payment provider. The mock provider always succeeds.
- No HTTPS. Add a reverse proxy (caddy / nginx) for that.
- No avatar / document upload UI yet. Backend supports it, frontend doesn't expose the form.
- No automated frontend tests.
- Styles are intentionally plain CSS — Tailwind / design system is a follow-up.

Anything else: open an issue with the full error message and the log from the relevant pane (Django, Celery, browser console).
