# HomeService

Home services marketplace MVP with **trust & safety** as the core design principle. Customers post jobs with escrow payments, masters in radius accept work, support handles disputes and emergency incidents, every privileged action is audited.

> **Status:** Backend complete (Stage 2b). Frontend MVP complete (Stage 3b) — all roles can authenticate and exercise the full order, payment, dispute, emergency and support flows. Live WebSocket chat and live notification stream are wired. Demo data via `make seed`.
>
> Two ways to run:
> - **Docker** — see "Quick start" below.
> - **Native / no-Docker** — see [`LOCAL_RUN.md`](LOCAL_RUN.md).

## Stack

- **Backend:** Python 3.12 · Django 5 · DRF · Django Channels (ASGI) · Simple JWT · PostgreSQL + PostGIS · Redis · Celery · drf-spectacular
- **Frontend:** React 18 · TypeScript 5 · Vite 5 · React Router 6 · TanStack Query 5 · Axios · Zustand
- **Infra:** Docker Compose · Daphne (ASGI) · `postgis/postgis:16-3.4`

## Architecture overview

```
homeservice/
├── backend/                      # Django REST + Channels (see ARCHITECTURE.md)
│   ├── config/                   # settings, urls, asgi, celery
│   ├── apps/{users,profiles,categories,orders,payments,disputes,support,reviews,chat,notifications,common}/
│   ├── tests/
│   ├── conftest.py / pytest.ini
│   ├── Dockerfile / entrypoint.sh
│   └── requirements.txt
├── frontend/                     # React + TypeScript SPA
│   ├── src/
│   │   ├── api/                  # axios client with JWT refresh + endpoint functions
│   │   ├── store/                # zustand auth store
│   │   ├── router/               # route definitions
│   │   ├── components/           # Layout, Guards, StatusBadge, OrderCard
│   │   ├── pages/{public,customer,master,support,shared}/
│   │   ├── types/                # TS types mirroring backend serializers
│   │   └── styles/
│   ├── Dockerfile
│   ├── package.json / tsconfig.json / vite.config.ts
│   └── index.html
├── docker-compose.yml            # db (postgis), redis, backend, celery-worker, celery-beat, frontend
├── .env.example
├── Makefile
├── README.md                     # this file
├── ARCHITECTURE.md               # domain design & flows
└── BACKEND_VERIFICATION.md       # runtime verification guide
```

## Quick start (exact commands)

Requires Docker and Docker Compose.

```bash
# 1. Clone and enter
cd homeservice

# 2. Create .env
make env                  # copies .env.example → .env

# 3. Build images (backend, frontend)
make build                # ~3-5 min first time (installs GDAL + npm deps)

# 4. Start the stack
make up                   # starts db, redis, backend, celery-worker, celery-beat, frontend
                          # backend auto-runs `migrate` on startup (see entrypoint.sh)

# 5. Seed demo data
make seed                 # creates categories, demo users and demo orders

# 6. Run backend tests
make test                 # runs pytest inside the backend container

# 7. (Optional) Create an admin
make createsuperuser

# Open:
#   http://localhost:5173/            # React SPA  ← start here
#   http://localhost:8000/api/docs/   # Swagger UI
#   http://localhost:8000/admin/      # Django admin
```

### Expected result

- `make up` → all 6 services healthy/Up: `db`, `redis`, `backend`, `celery-worker`, `celery-beat`, `frontend`.
- `make seed` prints `Seed complete.` and lists the demo users.
- `make test` runs the backend test suite. The full suite requires PostGIS, which the `db` service provides. Tests are run inside the `backend` container against the same Postgres container.
- `http://localhost:5173/` redirects to `/login`. Logging in with `+70000000001` (customer), `+70000000002` (master), or `+70000000003` (support) lands on the role-specific dashboard.
- `http://localhost:8000/api/docs/` returns the Swagger UI for all endpoints.

### How the SPA talks to the API

Two equivalent paths, depending on how you run:

- **Docker mode (default):** `VITE_API_URL=http://localhost:8000` is injected via `docker-compose.yml`. The browser makes direct cross-origin requests to the backend; `CORS_ALLOWED_ORIGINS` in `.env` lists `http://localhost:5173`.
- **Pure-local dev:** if you `cd frontend && npm install && npm run dev` without `VITE_API_URL` set, Axios uses relative URLs (`/api/...`) and Vite's dev proxy (`vite.config.ts`) forwards them to `http://localhost:8000`.

## Demo users

After `make seed`:

| Role     | Phone           |
| -------- | --------------- |
| customer | `+70000000001`  |
| master   | `+70000000002`  |
| support  | `+70000000003`  |
| judges   | `+7000000001{0,1,2}` (master role, verified, with completed orders) |

OTP codes are written to backend logs (the dev SMS provider prints them) and also returned in the response body when `DEBUG=True`. To log in:

```bash
# Step 1 — request an OTP (returns the code in DEBUG mode)
curl -X POST http://localhost:8000/api/auth/request-otp/ \
  -H 'Content-Type: application/json' \
  -d '{"phone": "+70000000001"}'

# Step 2 — verify and receive JWT
curl -X POST http://localhost:8000/api/auth/verify-otp/ \
  -H 'Content-Type: application/json' \
  -d '{"phone": "+70000000001", "code": "1234", "role": "customer"}'
```

## API documentation

- **OpenAPI schema:** `GET /api/schema/`
- **Swagger UI:** `GET /api/docs/`

Endpoint groups (all under `/api/`):

| Group         | Path prefix             |
| ------------- | ----------------------- |
| Auth          | `/api/auth/`            |
| Profiles      | `/api/profile/me/`, `/api/masters/...` |
| Categories    | `/api/categories/`      |
| Orders        | `/api/orders/`          |
| Payments      | `/api/payments/`        |
| Disputes      | `/api/disputes/`        |
| Support       | `/api/support/incidents/`, `/api/support/action-log/`, `/api/support/block-user/` |
| Reviews       | `/api/orders/{id}/reviews/`, `/api/users/{id}/reviews/` |
| Chat          | `/api/orders/{id}/chat/`, `/api/chat/rooms/{id}/messages/` |
| Notifications | `/api/notifications/`   |

## WebSocket endpoints

Auth: pass JWT as `?token=<access>`.

- `ws://localhost:8000/ws/orders/{order_id}/chat/` — per-order chat (customer / assigned master / support).
- `ws://localhost:8000/ws/notifications/` — personal notification stream.

## Order lifecycle (status machine)

```
created
  └─ pay → payment_pending → published        (escrow held)
                              └─ master takes (atomic) → assigned
                                                          └─ start → in_progress
                                                                       └─ mark-done → work_marked_done
                                                                                       └─ confirm (after cooldown) → confirmed → payout
At any active stage:
  → open-dispute   → dispute_opened    → 3 judges vote → resolved_paid / resolved_partial / resolved_refund
  → emergency      → emergency_flagged → support resolves → same set, plus optional block / force_close
```

Statuses: `created`, `payment_pending`, `published`, `assigned`, `in_progress`, `work_marked_done`, `confirmed`, `dispute_opened`, `emergency_flagged`, `resolved_paid`, `resolved_partial`, `resolved_refund`, `cancelled`, `blocked`.

## Security guarantees enforced by the backend

- `request.user` is the **only** source of truth for `customer` / `master` / `support` identity on every privileged action. Payload `customer_id`/`master_id` overrides are ignored.
- Order status transitions go through the service layer (`apps.orders.services`). No `PATCH /orders/{id}/` to change status.
- `take_order` runs under `transaction.atomic()` + `select_for_update()`; a double-take is impossible.
- Address privacy lives in the serializer (`OrderReadSerializer`). The full `address_full` and exact coordinates are returned only to the customer of the order, the **assigned** master, or support. Browsing masters see `address_public_area` and rounded coordinates.
- `confirm` is blocked before `can_confirm_after` (cooldown ≈ 60 min) and while `dispute_opened` / `emergency_flagged`.
- Every support action writes a `SupportActionLog` row. There is no untracked path: `resolve_incident` and `support_block_user` are the only entry points and both log.
- Card data is **never** stored. The `PaymentProvider` abstraction returns only opaque provider IDs.
- OTP endpoint is rate-limited (`5/min`), emergency endpoint is rate-limited (`5/hour`).
- Chat WS rejects connections from non-participants (`code=4403`).

## Tests

```bash
make test                   # runs pytest inside backend container

# Or, with more output:
docker compose exec backend pytest -v

# Specific file:
docker compose exec backend pytest tests/test_orders.py -v
```

Covered:

- `test_auth.py` — OTP request / verify / wrong code / JWT issuance / `me` requires auth.
- `test_orders.py` — customer-only order creation, payload `customer_id` ignored, available-orders radius/category filtering, atomic double-take prevention, role-gated `start`/`mark-done`/`confirm`, cooldown enforcement.
- `test_address_privacy.py` — full vs. rounded address by viewer role.
- `test_payments.py` — pending payment on order creation, hold publishes order, confirm captures and creates payout.
- `test_disputes.py` — dispute creation, judge assignment, only-judge-can-vote, majority → `resolved_paid`/`resolved_refund`, single-vote-per-judge.
- `test_emergency_support.py` — emergency flags order, blocks confirmation, support resolutions write `SupportActionLog`, non-support cannot resolve, block-user writes audit row.
- `test_reviews.py` — two-sided hidden, auto-publish on second review, rating recomputation, no double review.
- `test_chat_notifications.py` — chat room created on order take, access for participants / support / blocked for outsiders, `notify_user` survives Channels failure.

## Manual scenario walkthrough

```bash
# 1) Seed
make seed

# 2) Authenticate as the customer (+70000000001).
#    Use Swagger UI at /api/docs/ for interactive testing.

# 3) Create an order:
POST /api/orders/
{
  "category_id": <cleaning id>,
  "title": "Cleaning",
  "description": "...",
  "address_full": "Tverskaya 7, ap. 42",
  "address_public_area": "Tverskoy district",
  "latitude": 55.76,
  "longitude": 37.62,
  "price": "3000.00"
}

# 4) Pay (mock provider holds the funds, order → published):
POST /api/orders/{id}/pay/

# 5) Authenticate as master (+70000000002), list available orders:
GET /api/orders/available/

# 6) Take, start, mark-done:
POST /api/orders/{id}/take/
POST /api/orders/{id}/start/
POST /api/orders/{id}/mark-done/

# 7) As customer — try to confirm immediately. Backend returns 400 (cooldown).

# 8) Wait CONFIRM_DELAY_MINUTES (60 min in prod, or override in .env):
POST /api/orders/{id}/confirm/   # order → confirmed, payout scheduled

# Dispute / emergency / support workflows are exercised by the test suite.
```

## Environment variables

See `.env.example`. Key knobs:

| Var                       | Default              | Purpose                                          |
| ------------------------- | -------------------- | ------------------------------------------------ |
| `DJANGO_SECRET_KEY`       | dev-secret-key       | **Change in production.**                         |
| `DEBUG`                   | True                 | Set `False` in production.                       |
| `CONFIRM_DELAY_MINUTES`   | 60                   | Cooldown between `mark-done` and `confirm`.      |
| `DISPUTE_JUDGES_COUNT`    | 3                    | Judges per dispute.                              |
| `REVIEW_AUTO_PUBLISH_DAYS`| 7                    | Auto-publish unpaired reviews after this many days. |
| `PAYMENT_PROVIDER`        | mock                 | `mock` or `yookassa` (stubbed).                  |
| `SMS_PROVIDER`            | dev                  | `dev` logs OTPs.                                 |

## MVP limitations (intentional, documented)

- `MockPaymentProvider` is the default and only working provider; `YooKassaProvider` is a stub.
- `DevSMSProvider` logs OTPs to console; no real SMS gateway is wired.
- Tests cannot run without PostGIS — the suite assumes a PostGIS-enabled Postgres.
- File uploads (avatars, documents) write to the backend container's filesystem; in production this should be S3 or similar.
- WebSockets require **ASGI** (Daphne). When running locally without Docker, `python manage.py runserver` will NOT support `/ws/...`; use `daphne -b 0.0.0.0 -p 8000 config.asgi:application`. See `LOCAL_RUN.md`.
- The frontend has no automated tests yet; manual testing via the running SPA is the verification path.
- Styling is intentionally minimal global CSS — no Tailwind, no design system.
