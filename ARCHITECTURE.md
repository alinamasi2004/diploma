# HomeService — Architecture

This document describes the backend domain model, lifecycle flows, and the security boundaries enforced by the service layer.

---

## 1. Backend app layout

```
backend/
├── config/                       # Django project: settings, urls, asgi, wsgi, celery
│   ├── settings.py
│   ├── urls.py                   # /api/ routes + Swagger
│   ├── asgi.py                   # HTTP + WebSocket router
│   └── celery.py                 # Celery app + beat schedule
└── apps/
    ├── common/                   # Abstract models, exceptions, role permissions
    ├── users/                    # Custom User (phone), OTP, JWT views
    ├── profiles/                 # Profile, MasterProfile (PostGIS PointField)
    ├── categories/               # ServiceCategory
    ├── orders/                   # Order + status machine + service layer
    ├── payments/                 # Payment, Payout, PaymentProvider abstraction
    ├── disputes/                 # Dispute, DisputeJudge, voting service
    ├── support/                  # EmergencyIncident, SupportActionLog
    ├── reviews/                  # Review, two-sided publishing
    ├── chat/                     # ChatRoom, Message, WS consumer, JWT WS auth
    └── notifications/            # Notification, best-effort WS push
```

Each app holds: `models.py`, `serializers.py`, `views.py`, `services.py` (where domain logic lives), `urls.py`, `admin.py`, `tasks.py` (Celery), `migrations/`. Cross-app calls go through service modules, never through serializers or views.

---

## 2. Domain modules and dependencies

```
            ┌─────────┐
            │  users  │  ← all apps depend on AUTH_USER_MODEL
            └────┬────┘
                 │
   ┌─────────────┼─────────────┬──────────────┐
   │             │             │              │
   ▼             ▼             ▼              ▼
profiles    categories   notifications      (auth)
   │             │             ▲
   │             │             │
   ▼             ▼             │
┌─────────────────────┐        │
│       orders        │────────┤    orders.services calls:
└─────────┬───────────┘        │      payments.services.create_pending_payment,
          │                    │      payments.services.capture_payment_and_schedule_payout,
   ┌──────┼──────┐             │      chat.services.ensure_chat_room,
   ▼      ▼      ▼             │      notifications.services.notify_user
payments chat   reviews        │
   │             ▲             │
   │             │             │
   ▼             │             │
┌─────────┐ ┌────┴────┐        │
│disputes │ │ support │────────┘
└─────────┘ └─────────┘
```

There are **no circular imports at module load time** — cross-app calls inside service functions import their dependencies locally (inside the function body) to break load-order cycles, e.g. `apps/orders/services.py` imports `apps.chat.services` and `apps.payments.services` inside function bodies.

---

## 3. Order lifecycle (status machine)

The full set of statuses is defined in `apps/orders/models.py::OrderStatus`. Allowed transitions are in `apps/orders/services.py::ALLOWED_TRANSITIONS`. Status changes happen **only** through service functions; there is no `PATCH /orders/{id}/` for status.

```
            ┌──────────┐
            │ created  │ ← POST /api/orders/
            └────┬─────┘
                 │ pay → mark_payment_pending
                 ▼
        ┌────────────────┐
        │ payment_pending │
        └────────┬───────┘
                 │ provider hold success → publish_after_hold
                 ▼
            ┌──────────┐  ← visible to masters via /api/orders/available/
            │published │
            └────┬─────┘
                 │ master.take_order (atomic, select_for_update)
                 ▼
            ┌──────────┐
            │ assigned │  ← ChatRoom auto-created
            └────┬─────┘
                 │ start_work (only by assigned master)
                 ▼
            ┌──────────────┐
            │ in_progress  │
            └────┬─────────┘
                 │ mark_done — sets done_marked_at + can_confirm_after
                 ▼
            ┌────────────────────┐
            │ work_marked_done   │
            └────┬───────────────┘
                 │ confirm_by_customer (only after can_confirm_after,
                 │                       only by customer,
                 │                       blocked if dispute_opened/emergency_flagged)
                 ▼
            ┌──────────┐
            │ confirmed│ → capture_payment_and_schedule_payout → Payout(SCHEDULED)
            └──────────┘                                          → Celery scheduled_payout

From assigned / in_progress / work_marked_done, two parallel branches:

    ─── open-dispute ────► dispute_opened ─── majority vote ────► resolved_paid
                                                              │
                                                              ├─► resolved_partial
                                                              │
                                                              └─► resolved_refund

    ─── emergency ──────► emergency_flagged ─── support ─────► resolved_paid
                                                              │ ├─► resolved_partial
                                                              │ ├─► resolved_refund
                                                              │ └─► cancelled
                                                              │ + always writes SupportActionLog
```

Terminal statuses (no further transitions): `confirmed`, `resolved_paid`, `resolved_partial`, `resolved_refund`, `cancelled`, `blocked`.

### Atomic take

```python
# apps/orders/services.py::take_order  (simplified)
with transaction.atomic():
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.status != PUBLISHED: raise InvalidStatusTransition(...)
    if order.master_id is not None: raise DomainError('Order already taken.')
    ...validate master profile, categories, availability...
    order.master = master_user
    order.status = ASSIGNED
    order.save()
```

Two parallel masters racing for the same order ends up with exactly one winner; the second one sees `master_id is not None` and is rejected.

---

## 4. Payment escrow flow

```
                 ┌────────────────────┐
                 │ PaymentProvider    │  abstract: hold / capture / refund / payout
                 │ - MockProvider     │  (default; returns ok with fake opaque ids)
                 │ - YooKassaProvider │  (stub for production)
                 └─────────┬──────────┘
                           │
                           ▼
order.create  ─►  Payment(status=pending)
order.pay     ─►  provider.hold()   ─►  Payment(status=held)        + order.status=published
order.confirm ─►  provider.capture()─►  Payment(status=captured)    + Payout(status=scheduled)
                                                                       │
                                                                       ▼
                                                       celery.scheduled_payout(payout_id)
                                                       provider.payout() ─► Payout(status=paid)

Resolution paths:
  pay_master       → provider.capture()              → Payment=captured, Payout scheduled
  partial_refund   → provider.refund(half)           → Payment=partially_refunded, partial Payout
  full_refund      → provider.refund(full)           → Payment=refunded, no Payout
```

All payment functions are **idempotent**:
- `initiate_hold` returns the existing held payment if called twice.
- `pay_master_full` checks `status == HELD` and noops otherwise.
- `refund_full` early-returns if Payment doesn't exist or is already terminal.
- `scheduled_payout` Celery task uses `select_for_update` and checks current `status` before acting.

**No card data is ever stored**. The Payment row holds only the provider's opaque `provider_payment_id`.

---

## 5. Dispute flow

```
                  Customer or Master  ── POST /api/orders/{id}/open-dispute/
                                              │
                                              ▼
                                       Dispute(status=opened)
                                       Order.status → dispute_opened
                                              │
                                              ▼
                              _select_judges(order, count=3)
                              ─ master role, is_verified, completed_orders_count > 0
                              ─ excludes order.customer and order.master
                              ─ ordered by arbitration_score desc, completed_orders_count desc
                              ─ fallback if not enough verified masters: relax to any masters
                                              │
                                              ▼
                                3 × DisputeJudge(vote=None)
                                Dispute.status → voting
                                              │
                                              ▼
                                Each judge POSTs /api/disputes/{id}/vote/
                                with vote ∈ {pay_master, partial_refund, full_refund}
                                              │
                                              ▼
                            cast_vote (atomic, select_for_update)
                            ─ Single vote per judge enforced
                            ─ After each vote, Counter is checked
                            ─ If any option has ≥ ⌈N/2⌉+1 votes (2 of 3) → _resolve()
                                              │
                                              ▼
                            _resolve(dispute, winning_vote):
                              ─ Dispute.status → resolved
                              ─ Order.status → resolved_paid / _partial / _refund
                              ─ Payment + Payout side-effects (see §4)
                              ─ Notify customer + master
```

A judge's vote cannot be changed after submission. If a dispute deadlocks at 1/1/1, no majority is reached and the dispute remains in `voting` until `auto_escalate_long_open_disputes` (48h) flags it for support.

---

## 6. Emergency / support flow

Emergency incidents are a separate path from disputes. They model real-world danger (aggression, refusal to leave, property damage). They:

- block normal `confirm_by_customer`,
- freeze payouts (the escrow stays `held` until support resolves),
- are visible only to support,
- can be resolved with any of the audited support actions below.

```
Customer or Master  ── POST /api/orders/{id}/emergency/  (rate-limited 5/hour)
                              │
                              ▼
                    EmergencyIncident(status=open, priority=high/critical)
                    Order.status → emergency_flagged
                              │
                              ▼
                    notify_support_role(...)
                              │
                              ▼
            Support POST /api/support/incidents/{id}/take/
            ─ Incident.status → in_review
            ─ Incident.support_operator = request.user
                              │
                              ▼
            Support POST /api/support/incidents/{id}/resolve/
            with action_type ∈ {
              full_refund, partial_refund, pay_master,
              block_master, block_customer, unblock_user,
              close_incident, force_close_order
            }
                              │
                              ▼
            resolve_incident (atomic):
              ─ Apply the action to Order + Payments (§4)
              ─ Write a SupportActionLog row with:
                  support_operator, order, incident,
                  action_type, comment,
                  previous_status, new_status, metadata
              ─ Incident.status → resolved
```

**Audit invariant.** Every privileged support action goes through `apps/support/services.py` (`resolve_incident` or `support_block_user`). Both functions write a `SupportActionLog` row before returning. There is no other code path that mutates user.is_blocked or that drives an order into `resolved_*` from support context. The audit log is append-only.

---

## 7. Review publishing logic

```
Both sides eligible to review once order.status ∈ {confirmed, resolved_paid, resolved_partial, resolved_refund}

submit_review(author):
  ─ Resolve target (customer ↔ master)
  ─ Reject if a Review row already exists for (order, author, target)
  ─ Create Review(is_published=False)
  ─ If both sides now have a review → _maybe_publish_pair:
        ─ Mark both Reviews as published, set published_at
        ─ For each Review.target, recompute_target_rating:
              avg(rating where is_published=true), count
              → Profile.rating, Profile.reviews_count

Otherwise the Review stays hidden. Other party sees only their own draft.

Auto-publish (Celery):
  publish_pending_reviews  runs every 15 minutes
  → for any Review older than REVIEW_AUTO_PUBLISH_DAYS that is still unpublished,
    force_publish_unpaired(order) publishes it and recomputes ratings.
```

Visibility rules (`apps/reviews/serializers.py::OrderReviewView.get`):

- Order participants and support see their own review even before publication.
- Other published reviews are visible to everyone.
- Unpublished reviews from the other side are never returned.

---

## 8. Chat and notifications

### Chat

- A `ChatRoom` is created **atomically by `take_order`** via `apps.chat.services.ensure_chat_room`. Idempotent: re-calling returns the existing room.
- Access to a room is restricted to `(customer, master, support)` — enforced in both REST (`apps/chat/views.py::_get_room_for_user`) and WS (`apps/chat/consumers.py::ChatConsumer.connect` returns code `4403` for non-participants).
- Every message goes through `Message.objects.create` so it is preserved in the database (evidence trail for disputes/incidents).
- WebSocket: `ws://host/ws/orders/{order_id}/chat/?token=<jwt>`. The middleware in `apps/chat/middleware.py` extracts the JWT from the query string and resolves the user via `AccessToken`.

### Notifications

- `apps/notifications/services.py::notify_user` is the single entry point. It:
  1. Creates a persistent `Notification` row.
  2. **Best-effort** broadcasts to a per-user Channels group `notifications.user.{id}`.
  3. Catches **any** exception from broadcast and logs — so a Redis/Channels outage cannot break a domain transaction.
- `notify_support_role` fans out a notification to every active support user.
- WebSocket: `ws://host/ws/notifications/?token=<jwt>`.

This safety property is verified in `tests/test_chat_notifications.py::test_notify_user_does_not_break_when_channels_down`.

---

## 9. Address privacy

A single serializer (`apps/orders/serializers.py::OrderReadSerializer`) is used for all viewers. Privacy is computed per request:

```python
def _can_see_full(obj):
    user = request.user
    return (
        user.id == obj.customer_id          # always
        or user.id == obj.master_id          # only after take_order assigns this master
        or user.is_support                   # support always
    )
```

Behavior matrix:

| Viewer                              | `address_full` | `latitude/longitude`     |
| ----------------------------------- | -------------- | ------------------------ |
| Customer of the order               | full           | exact (6 decimal places) |
| Assigned master                     | full           | exact                    |
| Support                             | full           | exact                    |
| Other master (e.g. browsing list)   | `null`         | rounded to 0.01° (~1 km) |
| Anyone else                         | (not visible at all — `CanViewOrder` denies) |

Implementation notes:
- Privacy is **server-side** — `address_full` is set to `None` in the JSON payload itself, not just CSS-hidden on the frontend.
- The `address_public_area` field (neighborhood) is always returned: it is the safe public form.
- This applies to both `/api/orders/{id}/` and the `/api/orders/available/` list endpoint, because both use the same serializer with `request` in context.

---

## 10. Authentication and request identity

- Phone-based OTP → JWT (Simple JWT). Refresh tokens are rotated and the previous refresh is blacklisted (`BLACKLIST_AFTER_ROTATION = True`).
- The OTP endpoint is rate-limited (`5/min`).
- For every privileged action, the customer / master / support identity comes **only** from `request.user`. Payload fields named `customer_id` / `master_id` / `customer` are ignored. This is verified by `tests/test_orders.py::test_order_customer_is_taken_from_request_user_not_payload`.
- WebSocket JWT auth: `?token=<access>` in the URL; the middleware refuses unauthenticated upgrades with code `4401`.

---

## 11. Celery tasks and beat

Scheduled (defined in `config/celery.py`):

- `publish_pending_reviews` — every 15 minutes.
- `expire_old_otps` — every 5 minutes.
- `auto_escalate_long_open_disputes` — every hour.

Triggered on demand:

- `scheduled_payout(payout_id)` — by `capture_payment_and_schedule_payout` and `pay_master_full`. Idempotent, retries up to 3× on transient provider errors.
- `notify_judges_about_dispute`, `notify_support_about_emergency` — optional, also fired directly from services for immediacy.

---

## 12. Concurrency and consistency

Operations that mutate `Order.status`, `Payment.status`, `Payout.status`, or `DisputeJudge.vote` always run inside `transaction.atomic()` with `select_for_update()` on the row being changed. This rules out double-take, double-vote, double-capture, and double-refund races on a single Postgres instance.

There is no distributed locking — the assumption is a single Postgres primary. For horizontal scaling beyond that, payout-side idempotency keys would need to be carried into the real provider integration; the abstraction in `apps/payments/providers.py` is ready for that.
