# Backend Verification Guide

This document describes how to bring up the HomeService backend, what each step should produce, and how to recover from the two most likely runtime issues (PostGIS extension and migration-replay).

---

## 0. Prerequisites

- Docker Engine ≥ 20.10
- Docker Compose v2 (`docker compose ...`, not the legacy `docker-compose`)
- 2 GB free disk for the postgis image, GDAL build, and the Postgres data volume
- Ports `8000`, `5432`, `6379` free on the host

---

## 1. Exact command sequence

Run these from the project root (where `Makefile` lives).

```bash
make env       # 1. Create .env from .env.example (one-time)
make build     # 2. Build the backend image
make up        # 3. Start all 5 services (db, redis, backend, celery-worker, celery-beat)
make seed      # 4. Insert demo data
make test      # 5. Run the pytest suite
```

### 1.1 `make env`

**Action:** Copies `.env.example` to `.env`. If `.env` already exists, this is a no-op.

**Expected output:**

```
Created .env
```

or nothing if `.env` already exists.

### 1.2 `make build`

**Action:** Runs `docker compose build`. Builds the `backend` image. First-time build downloads `python:3.12-slim`, installs apt deps (`libpq-dev`, `gdal-bin`, `libgdal-dev`, `libgeos-dev`, `libproj-dev`, `binutils`, `netcat-openbsd`), then `pip install -r requirements.txt`.

**Time:** ~3–5 minutes on first build, depending on network.

**Expected final lines:**

```
 => => exporting to image
 => => writing image sha256:...
 => => naming to docker.io/library/homeservice-backend
```

**Common failure:** `Could not find a version that satisfies the requirement <pkg>` — your network can't reach pypi. Re-run, or use a `--build-arg PIP_INDEX_URL=...` to point at a mirror.

### 1.3 `make up`

**Action:** Runs `docker compose up -d` and prints the URLs.

The backend's `entrypoint.sh` waits for `db:5432` to be reachable, then runs `python manage.py migrate --noinput`, then starts Daphne on `0.0.0.0:8000`.

**Expected output (from `make up`):**

```
[+] Running 5/5
 ✔ Container homeservice-db-1            Healthy
 ✔ Container homeservice-redis-1         Healthy
 ✔ Container homeservice-backend-1       Started
 ✔ Container homeservice-celery-worker-1 Started
 ✔ Container homeservice-celery-beat-1   Started
API:    http://localhost:8000/api/
Docs:   http://localhost:8000/api/docs/
Admin:  http://localhost:8000/admin/
```

**Sanity check (after ~15 s):**

```bash
docker compose ps
# All 5 services should be Up. db and redis should report (healthy).

curl -s http://localhost:8000/api/schema/ | head -c 200
# Should return the start of an OpenAPI YAML document.

curl -sS http://localhost:8000/api/docs/ -o /dev/null -w "%{http_code}\n"
# Should print 200.
```

**To inspect migration output of the first boot:**

```bash
make logs   # tails docker compose logs -f backend
# Expected line block:
#   Waiting for Postgres at db:5432...
#   Postgres is up.
#   Running migrations...
#   Operations to perform:
#     Apply all migrations: admin, auth, ...
#   Applying users.0001_initial... OK
#   Applying categories.0001_initial... OK
#   ... (10 of ours)
#   Starting ASGI server (Daphne)...
#   Listening on TCP address 0.0.0.0:8000
```

### 1.4 `make seed`

**Action:** Runs `docker compose exec backend python manage.py seed_demo_data --reset`.

**Expected final output:**

```
Wiping demo data...
Seeding categories...
Seeding demo users...
Seeding orders...
Seed complete.
Demo users:
  customer: +70000000001
  master:   +70000000002
  support:  +70000000003
OTP codes are printed to backend logs (dev SMS provider).
```

After this, the database contains 9 service categories, 7 users (3 main + 3 judges + 1 extra master), and 6 demo orders covering every interesting state: `published`, `assigned`, `in_progress`, `work_marked_done`, `emergency_flagged`, `dispute_opened`.

### 1.5 `make test`

**Action:** Runs `docker compose exec backend pytest -x`.

**Expected output skeleton:**

```
============================= test session starts =============================
platform linux -- Python 3.12.x, pytest-8.2.2, pluggy-...
django: settings: config.settings (from ini)
rootdir: /app, configfile: pytest.ini
plugins: django-4.8.0, asyncio-0.23.7
collected 32 items

tests/test_address_privacy.py .....                                      [ 15%]
tests/test_auth.py ......                                                [ 34%]
tests/test_chat_notifications.py .....                                   [ 50%]
tests/test_disputes.py ......                                            [ 68%]
tests/test_emergency_support.py ......                                   [ 87%]
tests/test_orders.py ...........                                         [121%]   (numbers approximate)
tests/test_payments.py ...                                               [ ...]
tests/test_reviews.py ....                                               [ ...]

============================= 32 passed in N.NNs ==============================
```

Each test creates its own database transaction and rolls back. The first run is slower because pytest-django creates the test database (`test_homeservice`) and applies all migrations.

---

## 2. Known runtime risks (and how to fix)

### 2.1 PostGIS extension is not enabled in the database

**Symptom:** First `make up` boot — migration step fails with one of:

```
django.db.utils.ProgrammingError: type "geometry" does not exist
```
or
```
django.db.utils.OperationalError: could not find function "st_geomfromewkb"
```

**Why:** The `postgis/postgis:16-3.4` image enables the extension for the database named in `POSTGRES_DB` automatically. But if you ever changed `POSTGRES_DB` after the volume was created, the new database won't have the extension.

**Fix:**

```bash
make psql
# Inside the psql prompt:
homeservice=# CREATE EXTENSION IF NOT EXISTS postgis;
homeservice=# \q

# Then re-run migrations:
make migrate
```

For the test database the same applies:

```bash
docker compose exec db psql -U homeservice -d postgres -c "CREATE DATABASE test_homeservice;"
docker compose exec db psql -U homeservice -d test_homeservice -c "CREATE EXTENSION IF NOT EXISTS postgis;"
```

(pytest-django will then reuse this database when invoked with `--reuse-db`.)

### 2.2 Handwritten migrations fail to apply

The 10 initial migrations were authored by hand because the sandbox lacked network access for `pip install Django`. They follow the standard `makemigrations` shape, but the index names are deterministic strings (e.g. `orders_status_idx`) instead of Django's hash-suffixed defaults.

**If `migrate` fails with a model/field mismatch** — e.g. `Cannot add field 'X' because column already exists`, or `relation "table_y" does not exist`:

```bash
# 1. Wipe everything and start clean:
make down
docker compose down -v       # NOTE the -v: removes the postgres data volume
make up                      # rebuilds, fresh db, migrations replay from scratch
```

**If `migrate` complains about missing migrations in detection mode** — e.g. `Your models have changes that are not yet reflected in a migration`:

```bash
# Have Django regenerate migrations from the model files (the source of truth):
docker compose exec backend rm -f apps/*/migrations/0001_initial.py
docker compose exec backend python manage.py makemigrations users
docker compose exec backend python manage.py makemigrations
docker compose exec backend python manage.py migrate
```

The handwritten migrations are a starting point. The `models.py` files are the canonical schema and `makemigrations` will faithfully regenerate from them.

### 2.3 Celery worker can't reach Redis

**Symptom:** `make logs celery-worker` shows `[ERROR/MainProcess] consumer: Cannot connect to redis://redis:6379/0`.

**Fix:** Almost always a startup-order race — the worker doesn't have a `condition: service_healthy` hard guarantee for Redis on first boot. Wait 5 seconds and run `docker compose restart celery-worker celery-beat`.

### 2.4 Port already in use

**Symptom:** `Error starting userland proxy: listen tcp 0.0.0.0:8000: bind: address already in use`.

**Fix:** Either stop the conflicting service (`lsof -nP -iTCP:8000 -sTCP:LISTEN`) or edit `docker-compose.yml` and remap, e.g. `"18000:8000"`.

### 2.5 Channels / WebSocket connections close immediately

**Symptom:** WS connects but closes with code 4401 right away.

**Fix:** The middleware refuses unauthenticated connections. Pass a valid JWT as `?token=...`. Codes used:

| Code | Meaning |
| --- | --- |
| 4401 | No / invalid JWT in `?token=` |
| 4403 | Authenticated but not a participant of the order/room |
| 4404 | Chat room does not exist (order has no master yet) |

---

## 3. What was statically verified

Run inside the sandbox where this code was authored (no Django runtime available):

| Check | Method | Status |
| --- | --- | --- |
| Syntax of all 152 Python files | `ast.parse` per file | ✅ all pass |
| `.env.example` ↔ `settings.py` env-var symmetry | `grep` cross-check (16 vars) | ✅ all match |
| `docker-compose.yml` services ↔ `Makefile` targets | `grep` | ✅ Makefile only references real services |
| `config/urls.py` includes every app's `urls.py` | `grep` | ✅ 10 of 10 apps |
| `config/asgi.py` imports WS routes + middleware | `grep` | ✅ `chat.middleware.JWTAuthMiddleware` + `chat.routing.websocket_urlpatterns` |
| Celery beat-scheduled tasks resolve to defined functions | `grep` against task module contents | ✅ `publish_pending_reviews`, `expire_old_otps`, `auto_escalate_long_open_disputes` |
| Migration dependency DAG | manual review | ✅ users → categories → profiles/orders → payments/chat/notifications/reviews/disputes → support |
| Cross-app calls (`notify_user`, `ensure_chat_room`, etc.) resolve | `grep` for definitions vs call sites | ✅ |
| `pytest.ini` points at `config.settings` | `cat` | ✅ |

---

## 4. What still requires real Docker runtime verification

These can only be confirmed by running the stack:

- `docker compose build` actually succeeds (system apt packages install cleanly).
- `migrate` applies cleanly on a fresh PostGIS database.
- All 32+ pytest cases pass green inside the running container.
- `make seed` populates the database without integrity violations.
- The `/api/docs/` Swagger UI renders without errors.
- Daphne accepts WebSocket upgrades and the JWT middleware extracts users correctly.
- Celery worker picks up the `scheduled_payout` task when an order is confirmed.
- The dispute majority-vote test reaches `resolved_paid` via the actual transaction-locked code path.

If any of these fail at runtime, the root cause is most likely one of the issues in §2 (PostGIS extension or handwritten-migration drift). Both have documented fixes above.

---

## 5. Quick recovery cheatsheet

```bash
# Nuke everything and start fresh (loses all data):
make down
docker compose down -v
make up
make seed

# Rebuild backend image only (after editing requirements.txt):
docker compose build backend
make restart

# Inspect a running container:
docker compose exec backend bash

# Open a Django shell:
make shell

# Open psql:
make psql
```

## 6. Smoke-test the API manually

```bash
# 1. Request an OTP (DEBUG=True returns the code in the response)
curl -s -X POST http://localhost:8000/api/auth/request-otp/ \
  -H 'Content-Type: application/json' \
  -d '{"phone":"+70000000001"}'
# → {"detail":"OTP sent.","dev_code":"1234"}

# 2. Verify OTP, get JWT
curl -s -X POST http://localhost:8000/api/auth/verify-otp/ \
  -H 'Content-Type: application/json' \
  -d '{"phone":"+70000000001","code":"1234","role":"customer"}'
# → {"access":"...","refresh":"...","user":{...}}

# 3. Use access token
TOKEN=<paste the access>
curl -s http://localhost:8000/api/auth/me/ -H "Authorization: Bearer $TOKEN"
# → user record
```

If steps 1–3 succeed, the auth path is fully working and the rest of the API is reachable.
