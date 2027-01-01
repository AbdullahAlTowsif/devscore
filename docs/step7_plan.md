# Step 7 — Credits & Payments: Review and Implementation Plan

> Status: planned (not implemented).
> Sources: `developer-assessment-platform-requirement.md` (§3.1, §4 permissions, §5.4, §5.5 state machines, §7 Business Rules, §8 Database Design, §9 Transactions/Caching/Jobs, §10.1–10.2, §11 Frontend, §12 Routes, §13 Security, §14 Integrations, §16 Edge Cases, §17 Code Quality), `docs/project_plan.md` (Step 7), and a review of the current `devscore_backend/` and `devscore_frontend/` code.
> Scope: credit packs, Stripe Checkout, signed/idempotent webhook processing, refunds, credit ledger, and the `/pricing`, `/recruiter/billing`, `/payment/success`, `/payment/cancel` pages.

---

## Part 1 — Project Review

### Current state (Steps 1–6)

The implemented code matches the roadmap baseline and the project conventions:

- **Backend:** split settings, custom `accounts.User`, verified-email JWT auth, demo accounts, DRF response/error envelope, pagination, permissions/throttling, audit logging, companies/profiles/uploads, problem bank, and assessments with snapshots and strict state transitions.
- **Frontend:** Next.js App Router, BFF proxy with httpOnly cookies and refresh handling, proxy-based role routing, auth/profile/problem/assessment flows, shared components, URL-synced filters, and loading/empty states.
- **Testing/quality:** each completed step has pytest coverage and was verified with Ruff, mypy, Spectacular schema validation, and Next lint/typecheck/build.
- Existing architecture and services are consistent enough to build Step 7 cleanly without restructuring.

### What is already solid

- **Architecture and conventions:** request flow is `urls → views → serializers → services/selectors → models`; routes are mounted under `/api/v1/` with no trailing slash; the `{ success, message, data }` / `{ success, message, errors }` envelope is handled by `apps/core/renderers.py` and `apps/core/exceptions.py`; `StandardPagination` provides `{ items, meta }`.
- **Permissions and scoping:** `IsRecruiterSelf` (exact role, no staff/admin bypass), `IsNotDemo`, company scoping with `404` for foreign resources, and `ensure_company_active` for suspended companies.
- **Companies:** `Company` already has `credit_balance` (default `3`) with a `CHECK (credit_balance >= 0)` constraint and `get_or_create_company_for_owner` for lazy creation.
- **Audit:** `apps.audit` with `record_audit` already exists and is used by assessments.
- **Integrations pattern:** `apps/core/integrations/cloudinary.py` provides the wrapper/error-mapping pattern to mirror for Stripe.
- **Frontend reusable pieces:** BFF catch-all, `proxy.ts` role routing, `serverFetch`/`apiClient`, `DataTable`, `StatusBadge`, `EmptyState`, `Pagination`, URL-filter helpers, TanStack Query, Sonner toasts, and loading skeleton patterns.
- **Dependency:** `stripe>=13,<14` is already in `requirements.txt`; no new backend package is needed. Hosted Checkout redirects require no frontend Stripe package.
- **Environment placeholders:** `.env.example` already lists `STRIPE_SECRET_KEY` and `STRIPE_WEBHOOK_SECRET`.

### Gaps and debts relevant to Step 7

| Priority | Finding | Impact on Step 7 |
|---|---|---|
| High | Starting credits are not written to a ledger. `Company.credit_balance` defaults to `3` via model/lazy `get_or_create`, and `seed_demo_users` creates a company with 3 credits, but there is no `CreditTransaction`. | Violates “Every change is written to a credit ledger.” Add an opening ledger entry on company creation, update the seed path, and backfill existing companies via a data migration. |
| High | Stripe is not wired. `settings/base.py` does not load `STRIPE_SECRET_KEY` / `STRIPE_WEBHOOK_SECRET`, and no Stripe adapter exists. | Add settings/env and `apps/core/integrations/stripe.py`; missing config must fail clearly (503) without crashing the app. |
| High | No `apps/payments` app exists: no `CreditPack`, `Payment`, `CreditTransaction`, `StripeEvent`, services, selectors, endpoints, or admin. | Core Step 7 functionality must be built. |
| High | The webhook endpoint needs special DRF configuration. Default DRF auth is `VerifiedJWTAuthentication` + `IsAuthenticated` with global throttles. | Webhook must be `AllowAny`, empty `authentication_classes`, empty `throttle_classes`, accept raw body bytes, and verify the Stripe signature. Otherwise Stripe cannot deliver events reliably. |
| High | Public `/credit-packs` caching is missing. Requirement §9 requires credit packs cached for 1 hour and invalidated when an admin changes a pack. | Implement cached active-packs selector + invalidation helper for Step 13 admin use. |
| Medium | No frontend routes for `/pricing`, `/recruiter/billing`, `/payment/success`, `/payment/cancel`. | Build the Step 7 UI slices with loading/empty/error states. |
| Medium | `proxy.ts` does not protect `/payment/success`; `app-shell.tsx` has no Billing nav item; `StatusBadge` has no `refunded` tone; `/recruiter` overview shows a static `—` for credits. | Add recruiter billing navigation, protect the success page, add refunded badge tone, optionally wire the overview credit card to the real balance. |
| Medium | Demo and suspended-company enforcement must cover checkout. | Checkout requires `IsRecruiterSelf` + `IsNotDemo` and `ensure_company_active`; UI disables buy buttons for demo accounts. |
| Low | `apps/core/integrations/__init__.py` is a placeholder mentioning Stripe; there is no unified `seed_demo` command yet. | Add the Stripe adapter; pack seeding happens via idempotent data migration. Unified `seed_demo` remains Step 16. |
| Low | `X-BFF-Secret` is only used to decide whether forwarded client IPs are trusted, not as general endpoint authentication. | Not a Step 7 blocker: Stripe calls Django directly; the webhook relies on Stripe signature verification. |
| Low | `CreditTransaction.invitation` FK cannot be created until the Step 8 `Invitation` model exists. | Defer the `invitation` FK to Step 8; add it via a Step 8 migration. |

---

## Part 2 — Recommended Step 7 Decisions

1. **Credit ledger for all balance changes.** All production balance mutations go through a single transactional helper in `apps/payments/services.py`: lock the `Company` row, update `credit_balance`, reject negative results, and create one `CreditTransaction` with `delta`, `reason`, and `balance_after`. Company creation records an `initial_grant` of 3 credits; existing companies get a backfill migration; Step 8 invitations will reuse the helper.
2. **API standard list shape.** `GET /credit-packs` returns the standard paginated envelope `data: { items, meta }`; the frontend requests `?limit=100` to display all active packs. Active packs are cached for 1 hour and invalidated via `invalidate_credit_packs_cache()`.
3. **Price comes only from the database.** `POST /payments/checkout` accepts only `{ pack_id }`; the payment snapshots `pack_name`, `credits`, `amount`, `currency` from `CreditPack`, and Stripe line items are built from that snapshot. The browser never sends an amount.
4. **Server-side Stripe only.** Create Checkout Sessions via the Python SDK; redirect the browser to the returned hosted Checkout URL. No Stripe.js dependency.
5. **Payment state machine.** `PENDING → PAID | FAILED | EXPIRED | CANCELLED`; `PAID → REFUNDED`. Any other transition is rejected/ignored. Browser visits to `/payment/cancel` do not change payment state (no proof of payment); pending sessions become `EXPIRED` via Stripe's `checkout.session.expired` event.
6. **Webhook is the only proof of payment.** Success page only polls status. Exactly-once crediting is enforced by `StripeEvent.event_id` uniqueness plus a payment row lock and a `PENDING` status guard. Duplicate/out-of-order events never double-credit or move status backwards.
7. **Webhook URL is direct to Django.** Stripe calls `POST /api/v1/payments/webhook` directly, not through the Next.js BFF. Signature verification uses the raw request body and `STRIPE_WEBHOOK_SECRET`. Invalid/missing signature → 400; missing configuration → 503; duplicate/ignored events → 200.
8. **Refund policy.** Handle full `charge.refunded` events (when the charge is fully refunded): mark the payment `REFUNDED` and deduct `min(payment.credits, company.credit_balance)` so the balance never goes below zero. Write a negative `stripe_refund` ledger row only when the deduction is greater than zero. Partial refunds are logged/ignored in Step 7 until an explicit policy is defined.
9. **Default packs via idempotent data migration.** Starter (10 credits / $10), Growth (50 / $40), Scale (200 / $120), USD, active. Only create if missing so later admin edits are preserved.
10. **Demo/suspended rules.** Demo recruiters can view packs, balance, payments and ledger, but checkout POST is blocked by `IsNotDemo` (403) and the UI disables buy buttons with the existing read-only banner. Suspended companies can read but checkout returns 403.
11. **Audit credit changes.** Record `credits.purchased` and `credits.refunded` in `apps.audit` with the payment as target and before/after balance summary (actor is the company owner for purchase or system/`None` for webhook-driven changes). Initial grant ledger entries are recorded through the ledger itself.
12. **Payments remain company-scoped for recruiters.** `/payments`, `/payments/:id`, `/payments/session/:sessionId` require `IsRecruiterSelf` and filter to the recruiter's company; foreign records return `404`. Admin-wide payment views remain Step 13.
13. **No changes to Celery for Step 7.** Webhook and checkout are synchronous request work; no new periodic task is required. Payment receipt email remains Step 12.

---

## Part 3 — Backend Implementation Plan

### 1. App setup and configuration

- Create `devscore_backend/apps/payments/` with `__init__.py`, `apps.py` (`name = "apps.payments"`), `models.py`, `admin.py`, `serializers.py`, `selectors.py`, `services.py`, `views.py`, `urls.py`, `migrations/`, and `tests/`.
- Add `"apps.payments"` to `LOCAL_APPS` in `devscore_backend/devscore_backend/settings/base.py`.
- Include `path("", include("apps.payments.urls"))` in `devscore_backend/devscore_backend/api_urls.py` before the catch-all `ApiNotFoundView`.
- Add to `settings/base.py`:
  - `STRIPE_SECRET_KEY = env("STRIPE_SECRET_KEY", default="")`
  - `STRIPE_WEBHOOK_SECRET = env("STRIPE_WEBHOOK_SECRET", default="")`
  - credit-pack cache TTL setting (default 3600 seconds)
- Update `.env.example` comments for Stripe test keys, webhook secret, and local forward command.
- Add `apps/core/integrations/stripe.py`.

### 2. Models and migrations

#### `CreditPack(TimeStampedModel)`

| Field | Definition |
|---|---|
| `name` | `CharField(max_length=100)` |
| `credits` | `PositiveIntegerField()` |
| `price` | `DecimalField(max_digits=10, decimal_places=2)` |
| `currency` | `CharField(max_length=3, default="usd")` |
| `is_active` | `BooleanField(default=True, db_index=True)` |

- Constraints: `credits > 0`, `price > 0`.
- Ordering: credits ascending (then price).
- Validation for currency format in serializers/admin (lowercase 3-letter code).

#### `Payment(TimeStampedModel)`

| Field | Definition |
|---|---|
| `company` | `ForeignKey("companies.Company", on_delete=PROTECT, related_name="payments")` |
| `pack` | `ForeignKey("payments.CreditPack", on_delete=PROTECT)` |
| `pack_name` | `CharField(max_length=100)` snapshot |
| `credits` | `PositiveIntegerField()` snapshot |
| `amount` | `DecimalField(max_digits=10, decimal_places=2)` snapshot |
| `currency` | `CharField(max_length=3)` snapshot |
| `status` | `CharField` choices `pending`, `paid`, `failed`, `cancelled`, `expired`, `refunded`; default `pending`, `db_index=True` |
| `stripe_session_id` | `CharField(max_length=255, unique=True, null=True, blank=True)` |
| `stripe_payment_intent` | `CharField(max_length=255, unique=True, null=True, blank=True)` |

- Indexes: `(company, status)`, `(company, created_at)`.
- Ordering: `-created_at`.
- Nullable unique Stripe fields avoid empty-string uniqueness collisions while pending.

#### `CreditTransaction(TimeStampedModel)`

| Field | Definition |
|---|---|
| `company` | `ForeignKey("companies.Company", on_delete=PROTECT, related_name="credit_transactions")` |
| `delta` | `IntegerField()` signed change |
| `balance_after` | `PositiveIntegerField()` balance snapshot after applying delta |
| `reason` | `CharField` choices `initial_grant`, `purchase`, `invitation_sent`, `invitation_refund`, `stripe_refund`, `admin_adjustment` |
| `payment` | nullable `ForeignKey("payments.Payment", on_delete=PROTECT, related_name="credit_transactions")` |

- Constraint: `delta != 0`.
- Indexes: `(company, created_at)`, `(company, reason)`.
- Ordering: `-created_at`, `-id`.
- `invitation` FK deferred to Step 8 when `Invitation` exists.

#### `StripeEvent(TimeStampedModel)`

| Field | Definition |
|---|---|
| `event_id` | `CharField(max_length=255, unique=True, db_index=True)` |
| `type` | `CharField(max_length=100, db_index=True)` |
| `processed_at` | `DateTimeField(null=True, blank=True)` |

- Ordering: `-created_at`.

#### Migrations

1. `0001_initial` — create the four models and constraints/indexes.
2. `0002_seed_credit_packs` — idempotent data migration creating missing default packs:
   - Starter: 10 credits, `10.00`, `usd`, active
   - Growth: 50 credits, `40.00`, `usd`, active
   - Scale: 200 credits, `120.00`, `usd`, active
   Do not overwrite existing rows.
3. `0003_backfill_credit_ledger` — for existing companies with no credit transactions, create an opening `initial_grant` ledger entry with `delta = credit_balance`, `balance_after = credit_balance` when balance > 0.

#### Existing code changes for starting credits

- Update company creation (`get_or_create_company_for_owner` / a small service) so newly created companies atomically get the 3-credit opening `CreditTransaction` entry.
- Update `seed_demo_users` to ensure the demo company has an opening ledger entry (without duplicating on reruns).
- Keep `Company.credit_balance` default 3 and existing behavior/tests intact.

### 3. Stripe integration adapter (`apps/core/integrations/stripe.py`)

- Custom exceptions:
  - `StripeConfigurationError` (missing `STRIPE_SECRET_KEY` / `STRIPE_WEBHOOK_SECRET`)
  - `StripeSignatureError` (invalid signature/payload)
  - `StripeServiceError` (Stripe API/network failure)
- `create_checkout_session(*, payment, pack_name, credits, amount, currency, customer_email, success_url, cancel_url)`:
  - Read secret from `settings.STRIPE_SECRET_KEY`; raise configuration error if empty.
  - Convert `amount` Decimal to integer cents safely.
  - Hosted Checkout `mode="payment"` with one line item using `price_data` from the DB snapshot.
  - `client_reference_id=str(payment.id)`.
  - `metadata={"payment_id": ..., "company_id": ..., "pack_id": ...}`.
  - `payment_intent_data={"metadata": {"payment_id": ...}}` so failed/refunded events can be mapped.
  - Use Stripe idempotency key per payment.
  - Wrap SDK/network errors in `StripeServiceError`; verify SDK API method signatures against installed `stripe` v13 during implementation.
- `construct_webhook_event(payload: bytes, signature: str)`:
  - Read `settings.STRIPE_WEBHOOK_SECRET`; raise configuration error if empty.
  - Use Stripe SDK signature verification; map signature errors to `StripeSignatureError`.

### 4. Services and selectors

#### Selectors (`apps/payments/selectors.py`)

- `get_active_credit_packs()` — cached active pack list (serialized data) for 1 hour under a namespaced cache key.
- `invalidate_credit_packs_cache()` — cache deletion helper for future admin changes.
- `list_payments_for_company(company, filters)` — company-scoped queryset with filters/sorting and `select_related`.
- `get_payment_for_company(company, payment_id)` — returns company-owned payment or raises `NotFound`.
- `get_payment_by_session_for_company(company, session_id)` — same, by `stripe_session_id`.
- `list_credit_ledger_for_company(company, filters)` — company-scoped ledger queryset with payment relation.

#### Services (`apps/payments/services.py`)

- `apply_credit_delta(company, delta, reason, payment=None)`:
  - Must run inside `transaction.atomic` with company row locked (`select_for_update`).
  - Compute new balance; raise conflict/validation error if new balance would be negative.
  - Save `credit_balance` and create one `CreditTransaction` with `balance_after`.
- `ensure_opening_credit_ledger(company)` — idempotent helper to create the initial grant ledger entry without changing balance.
- `create_checkout(user, company, pack)`:
  1. Validate company active (`ensure_company_active`) and pack active (else 404/400).
  2. Create `Payment(PENDING)` with pack snapshot.
  3. Call Stripe adapter outside the DB transaction.
  4. On success store `stripe_session_id` and return checkout data.
  5. On definitive Stripe error mark payment `FAILED` and raise a 502/503 API error; avoid holding DB locks during network calls.
- `handle_stripe_webhook(payload, signature)`:
  1. Construct verified event via adapter.
  2. Inside `transaction.atomic`:
     - `get_or_create` `StripeEvent` by event ID; if duplicate, return 200 no-op. Handle unique race with a savepoint/`IntegrityError` fallback.
     - Dispatch by event type.
     - Mark `processed_at` and return.
     - If handler raises, rollback (including event row) so Stripe retries; return 5xx.
  3. Event handlers:
     - `checkout.session.completed` (only when `payment_status == "paid"`) and `checkout.session.async_payment_succeeded`:
       - Resolve payment by metadata `payment_id` or `stripe_session_id`.
       - Lock payment row; require status `PENDING`; verify amount/currency match snapshot.
       - Set `PAID`, store `stripe_payment_intent`.
       - Lock company row; apply `+payment.credits` with reason `purchase` and payment link.
       - Record audit `credits.purchased` with before/after balance.
     - `checkout.session.expired`: lock payment; `PENDING → EXPIRED`; no credits.
     - `checkout.session.async_payment_failed` / `payment_intent.payment_failed`: resolve payment; lock; `PENDING → FAILED`; no credits.
     - `charge.refunded` (full refund):
       - Resolve payment by `stripe_payment_intent`; lock; require `PAID`.
       - Set `REFUNDED`; lock company; `deduct = min(payment.credits, company.credit_balance)`.
       - If `deduct > 0`, apply `-deduct` with reason `stripe_refund` and payment link.
       - Record audit `credits.refunded` with before/after balance.
     - Unknown event types: record and mark processed as no-op.
     - Unmatched payment references: log and acknowledge, never credit.
  4. Never allow backwards transitions; duplicate sessions/events and out-of-order events are no-ops.
- Serialization helpers for payment list/detail/session and ledger entries.

### 5. Serializers, validation and permissions

- Use `StrictInputSerializerMixin` patterns for strict input validation where applicable (checkout rejects unknown fields; only `pack_id` accepted).
- `CheckoutSerializer`: `pack_id` UUID required.
- List query serializers:
  - Payments: `page`, `limit`, `status`, `search`, `sortBy` (`createdAt`, `amount`), `order` (`asc`, `desc`); reject unknown query params consistently with assessments/problems.
  - Credit ledger: `page`, `limit`, `reason`, `sortBy` (`createdAt`), `order`; reject unknown params.
  - Credit packs: accept `page`, `limit` (standard pagination) and reject unknowns or ignore per existing public endpoint conventions (choose strict validation consistent with app patterns).
- Output serializers:
  - `CreditPackSerializer`: `id`, `name`, `credits`, `price` (decimal string), `currency`, `is_active`.
  - `PaymentListItemSerializer`: `id`, `pack_id`, `pack_name`, `credits`, `amount`, `currency`, `status`, `created_at`.
  - `PaymentDetailSerializer`: list fields plus `stripe_session_id`, `stripe_payment_intent`, `updated_at`.
  - `PaymentSessionSerializer`: `session_id`, `payment_id`, `status`, `pack_name`, `credits`, `amount`, `currency`.
  - `CreditTransactionSerializer`: `id`, `delta`, `reason`, `balance_after`, `payment_id`, `created_at` (optionally payment pack name).
- Permission classes:
  - Public credit-packs: `AllowAny`.
  - Webhook: `AllowAny`, `authentication_classes = []`, `throttle_classes = []`.
  - Recruiter endpoints: `IsAuthenticated`, `IsRecruiterSelf`; checkout POST additionally `IsNotDemo`; mutations call `ensure_company_active`.
  - Every company-scoped read filters by the recruiter's company and returns 404 for foreign IDs/sessions.

### 6. Endpoints

| Method | Path | Access | Purpose / contract |
|---|---|---|---|
| GET | `/credit-packs` | Public | Active packs, standard paginated envelope, cached 1h. `Cache-Control` as appropriate for public cacheable data. |
| POST | `/payments/checkout` | Recruiter (`IsRecruiterSelf`, `IsNotDemo`) | Body `{ "pack_id": "<uuid>" }`. Creates pending payment + Checkout Session from DB price. Returns 201 with `payment_id`, `session_id`, `checkout_url`, `status`. Blocked company suspended → 403; unknown/inactive pack → 404/400; missing Stripe config → 503; Stripe failure → 502. |
| POST | `/payments/webhook` | Public, Stripe signature | Raw body + `Stripe-Signature`. 200 processed/duplicate/ignored; 400 invalid signature; 503 missing config; 5xx processing failure so Stripe retries. Never returns sensitive data. |
| GET | `/payments` | Recruiter | Company-scoped paginated history with filters/sort/search. |
| GET | `/payments/:id` | Recruiter | Company-scoped payment detail; foreign/unknown → 404. |
| GET | `/payments/session/:sessionId` | Recruiter | Company-scoped payment status for success page polling; foreign/unknown → 404. |
| GET | `/companies/me/credit-ledger` | Recruiter | Company-scoped paginated ledger with reason filter and createdAt ordering. |

Implementation notes:

- Define `payments/session/<str:session_id>` before `payments/<uuid:payment_id>` for clarity; no conflict because of UUID converter.
- All views use the standard response envelope; private responses use `Cache-Control: no-store`.
- Register `CreditPack`, `Payment`, `CreditTransaction`, `StripeEvent` in Django admin (`apps/payments/admin.py`).

### 7. Caching, transactions and audit summary

- **Cache:** active credit packs, 1 hour TTL; `invalidate_credit_packs_cache()` for Step 13 admin writes.
- **Transactions:** checkout creation is atomic around payment row creation; webhook processing is atomic per event; company balance update uses `select_for_update`; payment row locked before company row to keep lock order consistent.
- **Idempotency:** unique `StripeEvent.event_id`, unique session/intent IDs, `PENDING` guard on crediting, `PAID` guard on refunds.
- **Audit:** `credits.purchased` and `credits.refunded` via `record_audit` with `target_type="payment"`, payment UUID, before/after balance summary, client IP where available.
- **No new Celery tasks or packages** for Step 7.

### 8. Backend tests

Create `apps/payments/tests/`:

- **Models/constraints:** pack constraints, ledger `delta != 0`, unique session/intent/event IDs, non-negative company balance.
- **Seeding/migrations:** default packs created idempotently with expected values; existing company ledger backfill; new company gets initial grant ledger entry; demo seed idempotent.
- **Credit packs API:** public access, only active packs, pagination/envelope, cache hit + invalidation helper.
- **Checkout API:** recruiter allowed; candidate/admin → 403; demo recruiter → 403; suspended company → 403; unknown/inactive pack rejected; unknown body field rejected; amount/price from DB not request; mocked Stripe called with correct line item cents, metadata, URLs; Stripe config missing → 503; Stripe error → 502 and payment marked failed; response shape; no cross-company leakage.
- **Webhook API:** missing/invalid signature → 400; missing secret → 503; unauthenticated and unthrottled; valid `checkout.session.completed` credits once and writes ledger + audit; duplicate same event ID idempotent; duplicate paid event with new event ID does not double-credit; amount/currency mismatch does not credit; expired pending → `EXPIRED`; failed events → `FAILED`; paid then expired does not regress; refund marks `REFUNDED`, deducts unspent credits only, floors at zero, duplicate refund no-op; refund when balance is 0 writes no negative ledger row; unknown events recorded/ignored; handler failure rolls back event record for retry.
- **Payments API:** list scoped/paginated/filtered/sorted; detail scoped with foreign → 404; session lookup status; unknown session → 404; invalid UUIDs/session strings handled.
- **Credit ledger API:** scoped, paginated, reason filter, entries ordered newest first, includes purchase/refund entries and `balance_after`.
- **Permissions:** every private endpoint rejects anonymous, candidate, and (for recruiter endpoints) admin; object-level company isolation.

---

## Part 4 — Frontend Implementation Plan

### 1. Types and query helpers

- `src/types/payment.ts`:
  - `CreditPack`, `PaymentStatus` union, `PaymentListItem`, `PaymentDetail`, `PaymentSessionStatus`, `CreditTransaction`, `CreditTransactionReason`, `CheckoutResponse`.
  - List filter types and constants (`PAYMENT_STATUSES`, `LEDGER_REASONS`, sort fields).
- `src/lib/payment-query.ts`:
  - Parse/build URL search params for billing tabs and list filters.
  - Defaults matching backend (`page=1`, `limit=10`, `sortBy=createdAt`, `order=desc`).
  - Tab parameter (`tab=payments|ledger`) plus filter/pagination params; resetting conflicting params when switching tabs if needed.

### 2. `/pricing` (public)

Files: `src/app/(public)/pricing/page.tsx`, `src/app/(public)/pricing/loading.tsx`.

- Public Server Component; fetch active packs via `serverFetch` (`/credit-packs?limit=100`), plus metadata (title/description).
- Display credit-pack cards with name, credits, formatted USD price, per-credit value, and CTA to login/register (recruiter path).
- Include short FAQ/explainer consistent with requirement §12 “Credit packs and FAQ” (public layout shell is completed in Step 15; route group folder can exist without a custom layout yet).
- Loading skeleton cards; graceful error/empty state with a message if packs are unavailable; responsive grid.

### 3. `/recruiter/billing` (protected)

Files: `src/app/(protected)/recruiter/billing/page.tsx`, `loading.tsx`, and `src/components/modules/billing/*`.

- Server Component fetches:
  - `/users/me` (for `is_demo` / auth redirect behavior),
  - `/companies/me` (credit balance/status),
  - `/credit-packs?limit=100`,
  - initial data for the active tab (`/payments?...` or `/companies/me/credit-ledger?...`) from URL search params.
  - On 401 redirect to `/login?next=/recruiter/billing`, consistent with existing protected pages.
- Client `BillingView`:
  - Summary header with balance (`StatCard`), description that 1 credit = 1 candidate invitation.
  - Demo readonly banner and disabled buy buttons for `is_demo`; suspended company error handling via API toast.
  - Pack cards with price/credits and **Buy credits** button:
    - TanStack Query mutation to `POST /payments/checkout` with `{ pack_id }`.
    - Pending spinner/disabled state; on success `window.location.assign(checkout_url)`.
    - On error show `toast.error(error.message)` and keep user on page (handle 401/403/404/502/503).
  - Tabs (“Payments” and “Credit ledger”) synced to URL (`tab` param).
  - Payments tab:
    - URL-synced status filter, search, sort, order, pagination; `DataTable` columns: date, pack/credits, amount, status (`StatusBadge` with `refunded` mapping), optional view detail action.
    - Loading skeleton, empty state (no payments yet), filtered empty state, error alert with retry, pagination.
  - Credit ledger tab:
    - URL-synced reason filter, sort/pagination; table columns: date, reason label, signed delta (+/- with color), balance after, related payment; empty/error/loading states.
  - TanStack Query keys such as `["billing", "payments", queryPath]`, `["billing", "ledger", queryPath]`, `["billing", "company"]`; invalidate relevant queries after mutations/success return.
- Optional payment detail dialog using `GET /payments/:id` when a row action is clicked (small enhancement; not a separate route).

### 4. `/payment/success`

Files: `src/app/payment/success/page.tsx`, client poller component under `src/components/modules/billing/`.

- Reads `session_id` from query params; missing param shows a clear error state with links.
- Polls `GET /payments/session/:sessionId` via `apiClient`/TanStack Query:
  - Interval ~2 seconds while `pending`.
  - `pending` → “Confirming payment…” spinner and explanation that confirmation comes from Stripe.
  - `paid` → success state with credits added and link/button to `/recruiter/billing`.
  - `failed` / `expired` / `cancelled` → failure state, no credits added, retry link.
  - Stop polling on terminal statuses; after a timeout show a manual “Refresh status” action and billing link.
  - Handle 404/unknown session and network errors with helpful UI and link back to billing.
- Protect route in `proxy.ts` as recruiter-only (see below); ownership still enforced by the API.

### 5. `/payment/cancel`

Files: `src/app/payment/cancel/page.tsx`.

- Static friendly page: payment cancelled, no credits were added, link back to pricing and billing.
- No API mutation from this page; payment remains pending until Stripe expires it.

### 6. Shared frontend changes

- `src/components/shared/app-shell.tsx`: add recruiter navigation item `{ href: "/recruiter/billing", label: "Billing", icon: CreditCard }`.
- `src/components/shared/status-badge.tsx`: add `refunded` tone mapping (e.g. outline/secondary) and verify `pending`, `paid`, `failed`, `expired`, `cancelled` tones exist/are appropriate.
- `src/proxy.ts`: add recruiter protection for `/payment/success` (role rule + matcher), while keeping `/payment/cancel` accessible; verify no conflict with public routes.
- Optional: update `/recruiter` overview credits `StatCard` to show real company balance from `/companies/me` instead of `—` (small improvement; dashboard analytics remains Step 14).
- No new frontend npm packages; hosted Checkout requires no Stripe.js; reuse existing `Form`/Zod conventions if any small form is added.

---

## Part 5 — Business Workflow

```text
Recruiter chooses pack (billing or pricing)
  └─ POST /payments/checkout { pack_id }
       ├─ validate recruiter, not demo, company active, pack active
       ├─ create Payment(PENDING) with pack snapshot
       ├─ create Stripe Checkout Session (price from DB) + metadata payment_id
       └─ return checkout_url

Browser redirects to Stripe hosted Checkout
  ├─ Paid
  │    └─ Stripe → POST /payments/webhook (checkout.session.completed)
  │         ├─ verify signature + record StripeEvent once
  │         ├─ lock Payment, PENDING → PAID, store payment_intent
  │         ├─ lock Company, +credits, write CreditTransaction(purchase)
  │         ├─ audit credits.purchased
  │         └─ browser on /payment/success?session_id=... polls until paid
  ├─ User cancels → /payment/cancel (no credits; session later expires)
  └─ Expired/failed session → webhook marks EXPIRED/FAILED (no credits)

Refund (Stripe refund initiated):
  └─ charge.refunded webhook
       ├─ find Payment by payment_intent, lock, PAID → REFUNDED
       ├─ deduct min(payment.credits, company.credit_balance)
       ├─ write CreditTransaction(stripe_refund) if deduction > 0
       └─ audit credits.refunded; balance never negative
```

Valid payment transitions only:

- `PENDING → PAID` (verified paid event, once)
- `PENDING → EXPIRED` (checkout session expired)
- `PENDING → FAILED` (failed payment event / definitive checkout failure)
- `PENDING → CANCELLED` (reserved; no browser-triggered transition in Step 7)
- `PAID → REFUNDED` (full refund event, once)

---

## Part 6 — Security Checklist

- Price/credits/currency always read from database pack/payment snapshot; never trust client amount.
- Stripe webhook verifies signature over raw body; webhook endpoint is public, unauthenticated, unthrottled, and returns no sensitive data.
- `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, and BFF secret never exposed to the client; `serverFetch`/`apiClient` only.
- Recruiter endpoints require exact recruiter role; admin/candidate blocked; demo blocked from checkout; suspended company blocked from checkout.
- Company scoping on payment list/detail/session and credit ledger; foreign IDs/sessions return 404.
- Webhook duplicate/out-of-order events idempotent; no double credits; no status regression.
- Balance can never go negative (service check + DB constraint); every change has a ledger entry.
- Success page only displays status; it never credits.
- Sensitive financial history survives pack edits via snapshot fields; no hard deletes.
- Audit records created for purchase/refund credit changes.

---

## Part 7 — Failure Handling

| Situation | Expected behaviour |
|---|---|
| Stripe keys missing locally / production misconfig | App boots; pricing still works; checkout/webhook return 503 with clear error; UI shows toast/error. |
| Stripe API unavailable or times out during checkout | Checkout returns 502; payment is not credited; UI shows error and user can retry; no orphaned PAID state. |
| Success page loads before webhook | Polls `/payments/session/:sessionId`, shows “Confirming payment…”, transitions to paid/failed when webhook arrives. |
| Browser closes before returning to success page | Webhook still confirms and credits; payment visible in billing history. |
| Duplicate or out-of-order Stripe webhook | `StripeEvent` prevents reprocessing; payment status/lock guards prevent double credit/regression. |
| Webhook handler throws | Transaction rolls back including event record; non-2xx returned so Stripe retries. |
| Invalid signature | 400; no state changes; event not recorded. |
| Refund after credits spent | Deducts only available balance, floor at zero, payment still marked REFUNDED, audit recorded. |
| Refund when balance is 0 | Payment marked REFUNDED; no zero/negative ledger row; audit shows 0 deducted. |
| Duplicate refund event | Payment already REFUNDED; no further deduction. |
| Two tabs/retries click Buy twice | Each request creates a separate pending payment/session with its own metadata; each paid session credits once; unpaid sessions expire. |
| Unknown/inactive pack or foreign payment ID | 400/404 with standard error envelope; no leakage of another company’s data. |
| Demo recruiter tries to buy | 403 `IsNotDemo`; UI disables button with explanation banner. |
| Suspended company | Reads still work; checkout 403; UI shows toast/alert. |
| Pack edited/deactivated later | Existing Payment snapshot retains name/credits/amount/currency; public packs list reflects active/cached data after invalidation. |

---

## Part 8 — Files to Create or Change

### Backend — new

- `devscore_backend/apps/payments/__init__.py`
- `devscore_backend/apps/payments/apps.py`
- `devscore_backend/apps/payments/models.py`
- `devscore_backend/apps/payments/admin.py`
- `devscore_backend/apps/payments/serializers.py`
- `devscore_backend/apps/payments/selectors.py`
- `devscore_backend/apps/payments/services.py`
- `devscore_backend/apps/payments/views.py`
- `devscore_backend/apps/payments/urls.py`
- `devscore_backend/apps/payments/migrations/__init__.py`
- `devscore_backend/apps/payments/migrations/0001_initial.py`
- `devscore_backend/apps/payments/migrations/0002_seed_credit_packs.py`
- `devscore_backend/apps/payments/migrations/0003_backfill_credit_ledger.py`
- `devscore_backend/apps/payments/tests/__init__.py`
- `devscore_backend/apps/payments/tests/conftest.py`
- `devscore_backend/apps/payments/tests/test_models.py`
- `devscore_backend/apps/payments/tests/test_credit_packs.py`
- `devscore_backend/apps/payments/tests/test_checkout.py`
- `devscore_backend/apps/payments/tests/test_webhooks.py`
- `devscore_backend/apps/payments/tests/test_billing_api.py`
- `devscore_backend/apps/core/integrations/stripe.py`

### Backend — changed

- `devscore_backend/devscore_backend/settings/base.py` — add `apps.payments`, Stripe settings, cache TTL.
- `devscore_backend/devscore_backend/api_urls.py` — include `apps.payments.urls`.
- `devscore_backend/.env.example` — document Stripe test env vars and CLI forwarding.
- `devscore_backend/apps/companies/selectors.py` and/or `services.py` — opening ledger entry on company creation.
- `devscore_backend/apps/accounts/management/commands/seed_demo_users.py` — ensure demo company opening ledger entry.
- Existing company/profile tests updated/added to assert ledger behavior.

### Frontend — new

- `devscore_frontend/src/types/payment.ts`
- `devscore_frontend/src/lib/payment-query.ts`
- `devscore_frontend/src/components/modules/billing/billing-view.tsx`
- `devscore_frontend/src/components/modules/billing/pack-grid.tsx`
- `devscore_frontend/src/components/modules/billing/payment-history.tsx`
- `devscore_frontend/src/components/modules/billing/credit-ledger.tsx`
- `devscore_frontend/src/components/modules/billing/payment-detail-dialog.tsx` (optional)
- `devscore_frontend/src/components/modules/billing/payment-success-poller.tsx`
- `devscore_frontend/src/app/(protected)/recruiter/billing/page.tsx`
- `devscore_frontend/src/app/(protected)/recruiter/billing/loading.tsx`
- `devscore_frontend/src/app/(public)/pricing/page.tsx`
- `devscore_frontend/src/app/(public)/pricing/loading.tsx`
- `devscore_frontend/src/app/payment/success/page.tsx`
- `devscore_frontend/src/app/payment/cancel/page.tsx`

### Frontend — changed

- `devscore_frontend/src/components/shared/app-shell.tsx` — Billing nav item.
- `devscore_frontend/src/components/shared/status-badge.tsx` — `refunded` tone.
- `devscore_frontend/src/proxy.ts` — protect `/payment/success` for recruiters.
- `devscore_frontend/src/app/(protected)/recruiter/page.tsx` — optional real credits balance.

---

## Part 9 — Acceptance Criteria

- [ ] Default packs exist (Starter 10/$10, Growth 50/$40, Scale 200/$120), seeded idempotently and editable later.
- [ ] New and existing companies have an opening `initial_grant` ledger entry; company creation + ledger entry are atomic.
- [ ] `GET /credit-packs` works publicly, returns only active packs in standard paginated envelope, and is cached for 1 hour with an invalidation helper.
- [ ] Recruiter-only checkout uses DB price, blocks demo/suspended/non-recruiter, creates a PENDING payment, and returns a Stripe Checkout URL.
- [ ] Stripe webhook verifies signature, is unauthenticated/unthrottled, records events idempotently, credits exactly once on verified payment, and ignores duplicates/out-of-order events.
- [ ] Expired/failed checkouts add no credits; full refund removes only unused credits and never drives balance below zero.
- [ ] Every credit change writes a ledger row and purchase/refund audit entries are recorded.
- [ ] Payments list/detail/session and credit ledger endpoints are company-scoped, paginated, filterable, and follow the API envelope.
- [ ] `/pricing` displays live packs; `/recruiter/billing` shows balance, packs, checkout redirect, payment history and ledger with loading/empty/error states and URL-synced filters.
- [ ] `/payment/success` polls until paid/failed/expired and shows “Confirming payment…” before webhook confirmation; `/payment/cancel` adds no credits.
- [ ] Demo recruiter sees read-only billing UI; recruiter navigation includes Billing.
- [ ] Stripe test-mode flow verified end-to-end: paid checkout adds credits exactly once via signed webhook; cancel adds none.
- [ ] Backend quality gates pass: `manage.py check`, migration check, Ruff, pytest, mypy, Spectacular schema validation.
- [ ] Frontend quality gates pass: `npm run lint`, `npm run typecheck`, `npm run build`.

---

## Part 10 — Tests and Verification Commands

### Backend verification

```powershell
.\venv\Scripts\python.exe devscore_backend\manage.py check
.\venv\Scripts\python.exe devscore_backend\manage.py makemigrations --check --dry-run
.\venv\Scripts\python.exe devscore_backend\manage.py migrate
.\venv\Scripts\ruff.exe check devscore_backend
.\venv\Scripts\python.exe -m pytest devscore_backend
cd devscore_backend; ..\venv\Scripts\mypy.exe apps devscore_backend --config-file pyproject.toml
.\venv\Scripts\python.exe devscore_backend\manage.py spectacular --validate --file -
```

### Frontend verification

```powershell
cd devscore_frontend
npm run lint
npm run typecheck
npm run build
```

### Manual Stripe test-mode verification

```powershell
stripe listen --forward-to localhost:8000/api/v1/payments/webhook
```

- Set `STRIPE_SECRET_KEY` (test mode) and the `STRIPE_WEBHOOK_SECRET` printed by the CLI in `.env`.
- Buy a pack using test card `4242 4242 4242 4242`; confirm credits added exactly once and ledger + payment history show PAID/purchase.
- Cancel/abandon checkout; confirm no credits and session eventually expires.
- Duplicate webhook event via Stripe CLI; confirm no double credit.
- Refund in Stripe dashboard/test mode; confirm payment `REFUNDED`, unused credits removed, balance non-negative.
- Confirm `/payment/success` shows confirming state before event and success after event; `/payment/cancel` shows no credits added.

---

## Part 11 — Open Questions / Decisions to Confirm

1. **Partial refunds:** recommended handle full `charge.refunded` events only in Step 7; log/ignore partial refunds until a policy is defined. Confirm if partial refunds need proportional credit clawback now.
2. **Credit pack seeding:** recommended idempotent data migration; confirm if a management command is also wanted now (Step 16 adds unified `seed_demo`).
3. **Starting-credit backfill:** recommended ledger backfill migration + centralize company creation through the payments ledger helper; confirm if existing dev/test companies should be treated differently.
4. **`/credit-packs` shape:** recommended standard paginated `{ items, meta }` with frontend requesting `limit=100`; confirm if pricing should instead return an unpaginated list.
5. **Success page protection:** recommended recruiter-only protection in `proxy.ts` while API enforces ownership; confirm if it should be a public page that handles auth errors itself.
6. **`CreditTransaction.balance_after`:** recommended adding this snapshot field for ledger UI; confirm if only the requirement’s listed fields (`delta`, `reason`, etc.) should be stored.
