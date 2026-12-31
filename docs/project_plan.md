# DevScore — Project Implementation Plan

> Full-stack platform where companies create coding assessments, invite candidates, evaluate submissions, and make hiring decisions from clear reports.
>
> **Frontend:** Next.js 16 (App Router, TypeScript) · **Backend:** Django 5.2 + DRF · **Database:** PostgreSQL (SQLite acceptable for local dev)
>
> Authoritative requirements: [`developer-assessment-platform-requirement.md`](../developer-assessment-platform-requirement.md)

---

## Current baseline

- Steps 1–6 are implemented: backend has split settings, a custom `accounts.User`, DRF response/error envelope, pagination/permissions/throttling bases, health endpoint, Celery/Swagger, authentication with demo login, account security (email verification, password reset/change, Google ID-token login with hashed single-use tokens and transactional email), profiles/uploads (`CandidateProfile`, `Company` with 3 starting credits, intent-based signed Cloudinary uploads verified server-side, private signed resumes and profile endpoints), the recruiter problem bank (`Problem`, `Tag`, `MCQOption`, `TestCase` with coding/MCQ/written types, inline options/test cases, dedicated test-case endpoints, problem statement images via a `problem_image` upload purpose, global case-insensitive tags, company scoping, soft delete and seeded demo problems), and assessments (`Assessment`, `AssessmentQuestion` with publish-time problem snapshots, strict linear status machine, publish validations, content locking, duplication, seeded published demo assessment and an append-only `AuditLog` in `apps.audit`); frontend has providers, BFF with same-origin checks on unsafe methods, API wrappers, proxy role protection, auth and account-security flows, `/dashboard/profile` and `/recruiter/profile` pages with demo read-only states, shared `FileUpload`/`TagInput`/`ConfirmDialog`/`SearchInput`/`Pagination` components, Profile/Problems/Assessments navigation, the `/recruiter/problems` list plus `/recruiter/problems/new?id=` create/edit form, and the `/recruiter/assessments` list plus `/recruiter/assessments/new?id=` 5-step builder and `/recruiter/assessments/[id]` detail page.
- Next: Step 7 (credits & payments). Feature apps from later steps (invitations, attempts, payments, notifications, etc.) do not exist yet.
- `venv/` is at the repo root; frontend dependencies use npm and `package-lock.json`.
- The existing 16-step roadmap in `.opencode/commands/create-spec.md` matches the requirement doc well, so the plan below follows it to stay compatible with `/create-spec` and `/implementation_explanation`. Every step is a vertical slice: backend + frontend.

## How each step will be executed

For each step:
1. Backend work: models/migrations → serializers → services/selectors → views/URLs → permissions/tests.
2. Frontend work: routes/components → data layer (Server Components / BFF) → forms/validation → loading/empty/error states.
3. Verify backend (`manage.py check`, migrations, Ruff, tests, mypy, schema validation) and frontend (`npm run lint`, `npm run typecheck`, `npm run build`).
4. Optionally generate spec first with `/create-spec <step> <slug>` and document with `/implementation_explanation <step> <slug>`.

You can tell me **"implement step N"** and I'll do that slice end to end.

---

## Step 1 — Project setup & foundations (`01-project-setup`)

> **Status: implemented.** Backend foundation, frontend providers/BFF, and shared UI are in place; verified with Django tests/checks and Next lint/typecheck/build.

**Backend**
- Add `requirements.txt` / `pyproject.toml` (DRF, psycopg, simplejwt, django-environ, CORS, CSP, django-filter, drf-spectacular, Redis, Celery, pytest, Ruff, mypy).
- Split settings into `base.py`, `development.py`, `production.py`; update `manage.py`/`wsgi.py`/`asgi.py`.
- PostgreSQL via `DATABASE_URL` (SQLite allowed for local dev if configured), Redis, `.env.example`.
- Custom `accounts.User` model (email login, role, verification/demo flags) **before first migration**.
- `apps/core`: base models (UUID, timestamps, soft delete), response renderer + exception handler matching `{ success, message, data/errors }`, pagination, permissions base, throttling, `/api/v1/health`.
- Celery app + Redis wiring, Swagger at `/api/v1/docs/`, Ruff/mypy/pytest config.

**Frontend**
- Install Tailwind v4/shadcn/ui setup, `components.json`, base UI components, root layout with fonts + providers (`QueryClientProvider`, Redux `StoreProvider`, Sonner `<Toaster />`).
- `src/lib/serverFetch.ts` (cookie auth + BFF shared-secret header), `apiClient.ts`, `auth.ts`; Next 16 `proxy.ts` skeleton.
- BFF catch-all route handler `src/app/api/[...path]/route.ts` forwarding to Django `/api/v1`.
- Root error/not-found screens, shared components (`StatCard`, `StatusBadge`, `EmptyState`, `DataTable`, etc.) as needed.

**Done when:** backend health endpoint returns standard envelope; frontend builds and can call it through the BFF.

---

## Step 2 — Authentication & demo login (`02-authentication`)

> **Status: implemented.**

**Backend**
- Register (Candidate/Recruiter), login, logout, refresh-token rotation/blacklist, `/users/me`.
- JWT RS256 signing (`JWT_PRIVATE_KEY`/`JWT_PUBLIC_KEY`), role permission classes, ownership base.
- Seeded demo Admin/Recruiter/Candidate accounts (`is_demo`), `/auth/demo-login` (or equivalent), demo account restrictions (no password/role changes, deletion, suspensions).
- Rate limits for login.

**Frontend**
- `/login`, `/register` with `@tanstack/react-form` + Zod; one-click demo login cards for the three roles.
- Route handlers for auth storing tokens in httpOnly cookies, logout.
- `proxy.ts` role-based route protection + single-flight token refresh.
- Protected layouts for `/dashboard`, `/recruiter`, `/admin`; role-based navigation shell.

**Done when:** each role can register/login/demo-login, land on its dashboard route, and protected routes redirect correctly.

---

## Step 3 — Account security & Google login (`03-account-security`)

> **Status: implemented.** Email verification/resend, forgot/reset/change password, Google ID-token login, hashed single-use action tokens, transactional email templates and the frontend account-security flows are in place. Registration no longer issues JWTs until the email is verified. Google sign-in requires `GOOGLE_CLIENT_ID` (backend) and `NEXT_PUBLIC_GOOGLE_CLIENT_ID` (frontend). Verified with Django checks/tests, Ruff, mypy, Spectacular schema validation and Next.js lint/typecheck/build.

**Backend**
- Email verification + resend, forgot/reset/change password; tokens hashed and expiring.
- Google ID token verification → JWT, with role selection for new users.
- Resend email wrapper via `django-anymail`; email templates.

**Frontend**
- `/verify-email`, `/forgot-password`, `/reset-password`, change-password UI.
- Google sign-in button handling role choice for new users.
- Sonner feedback and validation error mapping.

**Done when:** verification/reset flows work with email backend (console/test backend locally), Google flow verified with configured client ID.

---

## Step 4 — Profiles & uploads (`04-profiles-uploads`)

> **Status: implemented.** Candidate/company profiles, Cloudinary intent-based uploads with server-side verification, private signed resumes, account name updates and both profile pages (with demo read-only states and shared upload/tag/confirm components) are in place. Verified with Django checks/migrations/tests, Ruff, mypy, Spectacular schema validation and Next.js lint/typecheck/build. See `.opencode/implementation-notes/04-profiles-uploads.md`.

**Backend**
- `CandidateProfile`, `Company` (3 free credits, credit balance constraint, ledger-ready), profile selectors/services.
- Cloudinary signed upload endpoint `/uploads/signature`; server verification of uploaded assets; private signed resume URLs.
- Endpoints: `/candidates/me`, `/companies/me`, `/users/me` updates.

**Frontend**
- `/dashboard/profile`: avatar upload (progress + preview), headline/bio/skills/experience/links, resume upload.
- `/recruiter/profile`: company logo, name, website, industry, size, description.
- Shared `FileUpload`, `TagInput`, `ConfirmDialog`.

**Done when:** candidate and recruiter can edit profiles and upload verified assets.

---

## Step 5 — Problem bank (`05-problem-bank`)

> **Status: implemented.** Recruiter-scoped problem bank with coding, MCQ and written problems, inline options/test cases, dedicated test-case endpoints, global tags, soft delete, statement images via the upload-intent flow, seeded demo problems, URL-synced list filters and the create/edit form are in place. Verified with Django checks/migrations/tests, Ruff, mypy, Spectacular schema validation and Next.js lint/typecheck/build. See `.opencode/implementation-notes/05-problem-bank.md`.

**Backend**
- `Problem` (coding/MCQ/written), `Tag`, `MCQOption`, `TestCase` with constraints/indexes, soft delete, recruiter ownership.
- Endpoints: `/problems` CRUD, `/problems/:id/test-cases` CRUD, `/tags`; search/filter/sort/pagination; Company scoping.

**Frontend**
- `/recruiter/problems` list with URL-synced search/status filters and empty/loading states.
- `/recruiter/problems/new?id=` create/edit form switching by type (coding limits/starters/test cases, MCQ options/correct answers, written).
- Hidden vs sample test case handling; Zod mirrors backend rules.

**Done when:** recruiter can manage a scoped problem bank with all three question types.

---

## Step 6 — Assessments (`06-assessments`)

> **Status: implemented.** Recruiter-scoped assessments with draft/question management, publish-time snapshots, strict `DRAFT → PUBLISHED → CLOSED → ARCHIVED` transitions, duplicate/delete, demo seed and `apps.audit` audit logging are in place, along with the URL-synced `/recruiter/assessments` list, the 5-step builder at `/recruiter/assessments/new?id=` and `/recruiter/assessments/[id]` detail actions. Verified with Django checks/migrations/tests, Ruff, mypy, Spectacular schema validation and Next.js lint/typecheck/build. See `.opencode/implementation-notes/06-assessments.md`.

**Backend**
- `Assessment`, `AssessmentQuestion` with question snapshot logic.
- CRUD + `questions`, `publish`, `close`, `archive`, `duplicate`; state machine enforcement (`DRAFT → PUBLISHED → CLOSED → ARCHIVED`).
- Publish validations (≥1 question, duration > 0, pass mark bounds, coding sample + hidden test cases); published content locked; audit logs.

**Frontend**
- `/recruiter/assessments` list, `/recruiter/assessments/new` multi-step wizard (`Details → Questions → Scoring & Rules → Review → Publish`).
- `/recruiter/assessments/[id]` detail with status actions and duplicate; URL filter state.

**Done when:** assessment can be built, published with snapshot, closed, archived, duplicated, and content cannot drift after publish.

---

## Step 7 — Credits & payments (`07-credits-payments`)

**Backend**
- `CreditPack`, `Payment`, `CreditTransaction`, `StripeEvent`; default packs seeded/editable.
- Stripe Checkout session creation (price from DB), signed webhook with idempotency + row locks, refund handling, credit ledger (never negative).
- Endpoints: `/credit-packs`, `/payments/checkout`, `/payments/webhook`, `/payments`, `/payments/:id`, `/payments/session/:sessionId`, `/companies/me/credit-ledger`.

**Frontend**
- `/pricing` display and `/recruiter/billing` (balance, packs, checkout redirect, payment history + ledger).
- `/payment/success` polling until webhook confirms, `/payment/cancel`.

**Done when:** Stripe test checkout adds credits exactly once via verified webhook and cancel adds none.

---

## Step 8 — Invitations (`08-invitations`)

**Backend**
- `Invitation` with hashed token, expiry (7 days default), statuses; single/bulk invite transaction locking company credits + ledger; resend/revoke/decline; refund when before attempt start; hourly expiry task.
- Endpoints: `/assessments/:id/invitations`, `/invitations/:id/resend|revoke|decline|start`, `/invitations/me`, `/invitations/token/:token`.
- Invitation/reminder emails.

**Frontend**
- Recruiter invitation management on `/recruiter/assessments/[id]` (add bulk emails, resend, revoke).
- Candidate `/invite/[token]` preview + accept/decline; candidate dashboard invitation list.

**Done when:** invites deduct credits atomically, respect balance/expiry/email rules, and refund on revoke/decline/expiry.

---

## Step 9 — Timed attempts (`09-attempts`)

**Backend**
- `Attempt`, `Answer`, `ProctorEvent`; start attempt (server timer `expires_at = started_at + duration`, one per invitation), auto-save answers, submit (idempotent), auto-submit expired attempts every minute; 10-second network grace; expiry checked on every attempt request; anti-cheating event recording.
- Endpoints under `/attempts/me`, `/attempts/:id`, `/answers/:questionId`, `/events`, `/submit`.

**Frontend**
- `/attempt/[attemptId]` distraction-free layout: CountdownTimer, QuestionPanel, autosave hook, resume after refresh, mobile tabs.
- `useProctoring` (tab switch, blur, fullscreen, copy/paste), warning disclosure before start, submit confirmation.

**Done when:** candidate can start, answer, resume, submit/auto-submit, and server rejects late/duplicate actions.

---

## Step 10 — Code execution (`10-code-execution`)

**Backend**
- `CodeSubmission`; `CodeRunner` interface wrapping Judge0; Run (sample tests only) and Submit (hidden tests) endpoints; Celery submission/polling with retries → `JUDGE_ERROR`; rerun path for recruiters; limits configured; candidate never sees hidden tests/correct answers.
- Endpoints: `/attempts/:id/run`, `/attempts/:id/submissions`, `/submissions/:id`.

**Frontend**
- Monaco editor (lazy-loaded), language selector, Run/Submit, output/test results panel, polling until terminal verdict; error/queued states.

**Done when:** Python/JS/Java/C++ submissions run via Judge0 (or local/self-hosted/queued fallback) and never expose hidden cases.

---

## Step 11 — Evaluation & results (`11-evaluation-results`)

**Backend**
- Scoring services: MCQ exact match, coding weighted test cases, written manual scoring within bounds; `PENDING_REVIEW` skip rule; review queue, evaluation detail, score/comment, complete, publish from `EVALUATED` only; ranked results + CSV export; notifications hooks.
- Endpoints under `/evaluations/*` and `/assessments/:id/results*`.

**Frontend**
- `/recruiter/evaluations` queue, `/recruiter/evaluations/[attemptId]` (code diffs/results, anti-cheating signals as review-only, scoring form), publish action.
- Candidate `/dashboard/results/[attemptId]`, `/dashboard/history` (results hidden until published); ranked results/CSV download on assessment detail.

**Done when:** full lifecycle submit → evaluate → publish works with correct scoring and visibility rules.

---

## Step 12 — Notifications (`12-notifications`)

**Backend**
- `Notification` model + endpoints (`/notifications`, read one, read-all); emails for invitation/reminder, submission, result published, payment receipt; Celery retries; notification creation on relevant events.

**Frontend**
- Header notification menu for all roles, TanStack Query mutations with optimistic mark-read, unread badge; toast/email preference hooks as needed.

**Done when:** important events create in-app notifications and queued emails, with read state persisting.

---

## Step 13 — Admin panel (`13-admin-panel`)

**Backend**
- Admin-only endpoints: dashboard stats, users CRUD/role/status/restore, companies status, assessments moderation/force close, payments, credit packs CRUD, audit logs, contact messages + public `/contact`; audit logging service applied to sensitive actions; soft-delete restore.
- Swagger/Postman-ready docs.

**Frontend**
- `/admin` analytics placeholder (filled in Step 14), `/admin/manage` users/companies with filters/CRUD, `/admin/assessments` moderation, `/admin/reports` audit logs + contact inbox, `/admin/settings` credit packs/payments; `/contact` public form.

**Done when:** admin can manage users/companies/packs/moderation with permissions enforced object-level and audit entries recorded.

---

## Step 14 — Analytics (`14-analytics`)

**Backend**
- Candidate, recruiter, admin analytics endpoints with Redis caching (dashboard stats 5 min cache, invalidation on pack changes); aggregation queries optimized to avoid N+1.

**Frontend**
- Recharts visuals: candidate score trend; recruiter funnel/score distribution/hardest questions/credits used; admin signups/revenue/roles/judge failures.
- Wire `/dashboard`, `/recruiter`, `/admin` dashboards with loading/empty/error states.

**Done when:** each role dashboard shows real aggregated metrics.

---

## Step 15 — Public pages & SEO (`15-public-pages`)

**Frontend**
- `(public)` layout + `/`, `/about`, `/services`, `/pricing`, `/contact`; metadata/OG on all public pages, accessibility/responsive pass, shared marketing components.
- Polish global error/not-found screens; verify all 33 routes exist and no placeholders remain.

**Backend**
- Ensure public endpoints (`/credit-packs`, `/contact`, `/health`) are unthrottled/appropriately throttled and documented.

**Done when:** public site is complete, SEO metadata present, and all listed routes are functional.

---

## Step 16 — Testing, seed data & deployment (`16-testing-deployment`)

**Backend**
- Full pytest suite (permissions per role, credit transactions, webhook idempotency, timer expiry, scoring), factory_boy fixtures.
- `seed_demo` management command (demo users, company, problems, assessment, sample data).
- `build.sh` (install, collectstatic, migrate), Gunicorn/WhiteNoise production config, `.env.example`, README, Postman collection, Swagger completeness.

**Frontend**
- Vitest logic tests and Playwright E2E for login, invite → attempt → result, payment.
- Production build verification, `.env.local.example`, README, Vercel config notes.

**CI / release**
- GitHub Actions workflow: lint, typecheck, test, build for both projects.
- Deployment checklist for Vercel + Render (web, PostgreSQL, Redis, Celery worker/beat; Render free-tier caveats documented).
- Note: requirement §17 says separate frontend/backend repositories with 20+ commits each, while this workspace is currently a monorepo — handle repo split / commit history manually as you prefer.

**Done when:** all tests/lint/typecheck/build pass, demo seed works locally, and deployment steps are documented and verified.

---

## Suggested checkpoints

- After Steps 1–5: auth, profiles and the recruiter problem bank usable.
- After Steps 5–8: recruiter can build assessments, buy credits, invite candidates.
- After Steps 9–11: candidate attempt → judge → evaluate → result complete.
- After Steps 12–16: full platform polish, admin/analytics/public pages, tests and deployment.
