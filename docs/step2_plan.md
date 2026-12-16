# Step 2 — Authentication & Demo Login: Review & Implementation Plan

> Status: implemented (backend + frontend). Verified with pytest, ruff, mypy, spectacular, Next lint/typecheck/build, and live end-to-end checks against running Django + Next dev servers.
> Sources: `developer-assessment-platform-requirement.md` (§4, §8, §10, §11, §12, §13, §19), `docs/project_plan.md` (Step 2), current codebase.

---

## Part 1 — Project Review (Step 1 baseline)

### What's solid

- **Backend structure** matches the spec:
  - Split settings (`base` / `development` / `production`), custom `accounts.User` with UUID PK / email login / role / `is_demo`, `apps/core` envelope renderer + exception handler + pagination + permissions + throttles + health endpoint, Celery wiring, Swagger/schema, Ruff/mypy/pytest configured.
- **Frontend foundation**:
  - Next.js 16.5.1, Tailwind v4, shadcn-style primitives, TanStack Query + Redux store providers, Sonner.
  - BFF catch-all at `src/app/api/[...path]/route.ts`.
  - `serverFetch` / `apiClient` envelope unwrapping with `ApiError`.
  - Cookie helpers in `src/lib/auth.ts`, `proxy.ts` skeleton, root error/not-found.
- **Env layout** for Step 2 is already declared: `JWT_PRIVATE_KEY` / `JWT_PUBLIC_KEY`, `BFF_SHARED_SECRET`, `DEMO_*` variables.

### Gaps and conflicts to resolve in Step 2 (or flag)

1. **RS256 not active**: `SIMPLE_JWT` has no `ALGORITHM` / `SIGNING_KEY` / `VERIFYING_KEY`; tokens are HS256 with `SECRET_KEY`. `cryptography` is **not installed**, which PyJWT needs for RS256. Must add `PyJWT[crypto]` / `cryptography` to `requirements.txt`.
2. **Argon2 missing**: requirement §13 says Argon2, but Django defaults to PBKDF2 and `argon2-cffi` isn't installed. Add `argon2-cffi` + `PASSWORD_HASHERS` (Argon2 first, PBKDF2 fallback).
3. **`proxy.ts` only checks cookie presence** — no token verification, role redirects, or refresh. This is Step 2 work.
4. **Demo env vars mismatch**: backend `.env.example` has only `DEMO_PASSWORD`; frontend has `DEMO_*_EMAIL` + `DEMO_PASSWORD`. Proposed: role-based `POST /auth/demo-login` (`{ role }`) backed by seeded `is_demo=True` accounts; the seed command reads the `DEMO_*` envs on the backend. Frontend credential envs become unnecessary (or stay as fallback if credential-based login is preferred).
5. **Login throttle is IP-only** (`AnonRateThrottle`); requirement says 5/min **per email and IP**. Needs a custom throttle keying on both.
6. **BFF security gaps**: `BFF_SHARED_SECRET` is sent but never validated by Django; no origin check on BFF routes; catch-all doesn't catch Django being down. Tighten origin checks on auth route handlers and optionally validate `X-BFF-Secret` server-side.
7. **Swagger UI is blocked by CSP** (existing, not Step 2 — note only).
8. **`HasRole` lets any staff/superuser pass**, and `IsOwner` defaults to denying public reads. Fine for now; keep in mind for ownership endpoints.
9. No `(auth)`, `(protected)`, or `/admin` route groups exist yet; `/` is still the Next starter page.
10. SimpleJWT tokens don't include `role`; `proxy.ts` needs it to route by role, so add custom claims (`role`, `email`) via a token serializer.

---

## Part 2 — Step 2 Implementation Plan

### Done when

Each role can register / login / demo-login, land on its dashboard route, and protected routes redirect correctly.

---

## Backend

### 1. Settings & dependencies

- `requirements.txt`: add `cryptography` (for RS256). Add `argon2-cffi` for Argon2 (recommended; requirement §13).
- `settings/base.py`:
  - Parse `JWT_PRIVATE_KEY` / `JWT_PUBLIC_KEY` from env (support literal `\n` escapes), set `SIMPLE_JWT["ALGORITHM"] = "RS256"`, `SIGNING_KEY`, `VERIFYING_KEY`. Keep HS256 fallback in development only if keys are absent, with a clear warning; production should require keys.
  - Add `PASSWORD_HASHERS` (Argon2 first, PBKDF2 fallback).
  - Add throttle scopes `refresh` (e.g. 20/min) and `demo_login` if needed.
  - Read `DEMO_ADMIN_EMAIL`, `DEMO_RECRUITER_EMAIL`, `DEMO_CANDIDATE_EMAIL`, `DEMO_PASSWORD` in settings for the seed command.
- `.env.example` backend: add the three demo emails alongside `DEMO_PASSWORD`; document RS256 key generation.

### 2. Accounts app structure (new files)

#### `serializers.py`

- `RegisterSerializer` — email, password (plus confirm if chosen), `first_name`, `last_name`, `role` limited to `candidate` / `recruiter` (reject `admin`), Django password validators, lowercase/normalize email, unique email validation.
- `LoginSerializer` — email, password.
- `DemoLoginSerializer` — `role` in candidate / recruiter / admin.
- `RefreshSerializer` — refresh token.
- `LogoutSerializer` — refresh token.
- `UserSerializer` — `id, email, first_name, last_name, full_name, role, is_verified, is_demo, date_joined`; PATCH only allows `first_name`, `last_name` (role/email/password/is_demo not writable).
- Custom `TokenObtainPairSerializer` subclass adding `role`, `email`, `name` claims and returning `{ user, access, refresh }`.

#### `services.py`

- `register_user(...)` — creates user (atomic, role guard, `is_verified=False`, `is_demo=False`).
- `authenticate_user(email, password)` — checks active/suspended, returns user; clear error on invalid credentials.
- `issue_tokens_for_user(user)` — builds refresh/access via custom serializer.
- `refresh_tokens(raw_refresh)` — SimpleJWT rotation + blacklist (already configured `ROTATE_REFRESH_TOKENS` / `BLACKLIST_AFTER_ROTATION`), validate active user.
- `logout_user(raw_refresh)` — blacklist refresh token; idempotent/400 on invalid token.
- `demo_login(role)` — find active `is_demo=True` user with that role and issue tokens; 404/503 clear error if seed missing.
- Demo guard helper `ensure_not_demo(user, action)` — raise `PermissionDenied` (403) so demo accounts cannot change password/role, delete, or suspend (reused in later steps).

#### `selectors.py`

- `get_user_by_email`, `get_demo_user(role)`.

#### `permissions.py`

- `IsNotDemo` (and/or helper) on mutation endpoints; reuse `IsAdmin` / `IsRecruiter` / `IsCandidate` where needed.

#### `views.py` (thin)

- `RegisterView` — POST `/auth/register`, AllowAny, LoginRateThrottle (or dedicated register throttle), 201 envelope with tokens + user (auto-login after register) or user only — **decision: returning tokens matches "register/login/demo-login land on dashboard"**.
- `LoginView` — POST `/auth/login`, AllowAny, `LoginRateThrottle` (email+IP), 200 `{ user, access, refresh }`; 401/403 on bad/suspended credentials.
- `DemoLoginView` — POST `/auth/demo-login`, AllowAny, throttled, `{ user, access, refresh }`.
- `RefreshTokenView` — POST `/auth/refresh-token`, AllowAny, `{ access, refresh }`; 401 if invalid/blacklisted; rotates.
- `LogoutView` — POST `/auth/logout`, `IsAuthenticated`, blacklists refresh; 200.
- `MeView` — GET/PATCH `/users/me`, `IsAuthenticated`; PATCH blocks `is_demo` with 403 and forbids role/email changes.

#### URLs

- `urls.py` with no trailing slashes; include in `api_urls.py` via `path("", include("apps.accounts.urls"))`.

#### Admin

- `admin.py` already exposes `is_demo`.

#### Seed command

- `management/commands/seed_demo_users.py`: idempotent `get_or_create` for the three demo accounts from env (default emails if unset), sets `is_demo=True`, `is_verified=True`, hashes `DEMO_PASSWORD`, ensures roles. (Precursor to Step 16's full `seed_demo`; keep as its own command now or add users-only `seed_demo`.)

#### Throttling

- `throttling.py`: custom `LoginEmailIPThrottle` keying on `email.lower() + client IP` (reads forwarded IP only when `BFF_SHARED_SECRET` matches, or via `X-Forwarded-For` per requirement; implement small helper in core).

#### Tests (`apps/accounts/tests/`)

- Register candidate/recruiter; reject admin role; duplicate email; weak password; invalid email.
- Login success/failure, inactive/suspended user, throttling.
- Refresh rotation + reuse rejection (old refresh blacklisted), logout blacklists refresh.
- `/users/me` GET/PATCH, role not writable, demo user PATCH rejected 403.
- Demo-login for each role, returns correct role/tokens, rejects invalid role, missing demo user.
- Unauthenticated 401 envelope; wrong role permission (sample protected endpoint if not yet present, test `/users/me` auth).
- JWT token claims include role; RS256 when keys configured.
- Seed command idempotency.

### API endpoints summary (all under `/api/v1/`)

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| POST | `/auth/register` | public | Register candidate/recruiter |
| POST | `/auth/login` | public | Email/password login |
| POST | `/auth/demo-login` | public | One-click role demo login |
| POST | `/auth/refresh-token` | public (refresh token) | Rotate tokens |
| POST | `/auth/logout` | authenticated | Blacklist refresh token |
| GET, PATCH | `/users/me` | authenticated | Own account |

---

## Frontend

### 1. Dependencies & config

- Add `jose` (JWT verification in `proxy.ts` / route handlers; Next 16 proxy runs in Node runtime but `jose` is runtime-agnostic). Verify Next 16 proxy runtime doc before coding.
- `.env.local.example`: add `JWT_PUBLIC_KEY` (public key for verification), keep demo vars if needed (or remove if role-only; document).
- `src/types/auth.ts`: `User`, `AuthTokens`, `DemoRole`, auth response types.
- `src/lib/validations/auth.ts`: Zod schemas mirroring backend (`loginSchema`, `registerSchema` with role enum candidate/recruiter, password rules matching Django validators: min 8, not numeric, not common, not similar — match precisely what backend enforces).
- `src/lib/auth.ts`: extend with server-side JWT verify/decode helper (`verifyAccessToken` using `jose` + `JWT_PUBLIC_KEY`), cookie options unchanged; `getRefreshToken`, cookie setting on NextResponse desired for proxy.

### 2. Auth BFF route handlers (specific routes win over `[...path]`)

- `src/app/api/auth/login/route.ts` — POST: forward to Django `/auth/login`, set tokens via `setAuthCookies`, return `{ user }` (never return tokens to browser).
- `src/app/api/auth/register/route.ts` — same pattern.
- `src/app/api/auth/demo-login/route.ts` — role payload, set cookies, return user; creds never leave server.
- `src/app/api/auth/refresh/route.ts` — POST: read refresh cookie, call Django `/auth/refresh-token`, rotate cookies, return new user/token status; single-flight in-process dedupe by refresh token to prevent parallel reuse.
- `src/app/api/auth/logout/route.ts` — POST: call Django `/auth/logout` with refresh cookie, clear cookies regardless.
- Add origin check helper in `src/lib/bff.ts` for these POST routes.
- Update catch-all `[...path]/route.ts`: if upstream returns 401 due to expired access token, attempt one refresh through the shared refresh helper and retry once; handle Django unreachable with a proper `{ success: false }` envelope instead of raw 500.
- `serverFetch.ts` / `apiClient.ts`: keep working; add typed auth helpers if useful.

### 3. `proxy.ts`

- Verify access token with `jose` (`JWT_PUBLIC_KEY`, RS256) and read `role`.
- Route → role rules:
  - `/dashboard` → candidate
  - `/recruiter` → recruiter
  - `/admin` → admin
  - `/attempt` → candidate (any authenticated, check in layout)
- Missing/invalid/expired access token:
  - If valid refresh cookie exists → perform refresh once (single-flight promise keyed by refresh token in module scope), set new cookies on response, continue; if refresh fails → clear cookies and redirect `/login?next=...`.
  - No refresh → redirect to `/login?next=`.
- Authenticated user on wrong role route → redirect to their home (`/dashboard`, `/recruiter`, `/admin`) instead of showing 403.
- Authenticated user visiting `/login` or `/register` → redirect to role home.
- Keep `/attempt` allowed for candidate (and later candidate-only ownership in page).
- Note single-flight limitation across serverless instances; route handler dedupe covers most parallel browser calls.

### 4. Auth pages & components

- `src/app/(auth)/layout.tsx` — centered auth shell.
- `src/app/(auth)/login/page.tsx` + `components/modules/auth/login-form.tsx`:
  - TanStack Form + Zod email/password, pending disable, Sonner error toast, map backend field errors to inputs, redirect to `next` param (validated safe internal path) or role home.
  - Google button placeholder (disabled / "Coming soon" until Step 3) per UI spec.
  - Demo login cards (Admin / Recruiter / Candidate) — one click calls `/api/auth/demo-login`, pending state per card, redirects to `/admin`, `/recruiter`, `/dashboard`.
- `src/app/(auth)/register/page.tsx` + `register-form.tsx`: first/last name, email, password, role choice candidate/recruiter (cards/radio), link to login, redirect after success.
- `useAuth` hook (query `/users/me` or context from server-provided user) for shell; logout button calls `/api/auth/logout`, invalidates query cache, redirects `/login`.
- `components/shared/auth-shell` / role navigation shell.

### 5. Protected layouts & placeholder pages

- `src/app/(protected)/layout.tsx` — server component: fetch `/users/me` with `serverFetch`; on 401 redirect `/login`; render AppShell with role nav (candidate/recruiter links; admin link only for admin) + sidebar (Redux `ui.sidebarOpen` / `toggleSidebar`) + logout.
- `(protected)/dashboard/page.tsx` and `(protected)/recruiter/page.tsx` with real landing placeholder (title, welcome user, role-appropriate cards / empty states; full dashboard in Steps 8–14).
- `src/app/admin/layout.tsx` (literal folder per spec) — admin check via `serverFetch` `/users/me`, redirect non-admins; reuse shell; `src/app/admin/page.tsx` placeholder.
- Ensure `loading.tsx` for these pages (skeletons) as required.
- Optionally minimal touch to `src/app/page.tsx` adding links to login/register (public landing is Step 15).

---

## Verification

- Backend:
  - `manage.py check`
  - `makemigrations --check` (no unexpected changes)
  - `migrate`
  - `pytest`
  - `ruff check`
  - `mypy apps devscore_backend --config-file pyproject.toml` (from backend dir)
  - `spectacular --file <tmp> --validate`
- Frontend:
  - `npm run lint`
  - `npm run typecheck`
  - `npm run build`
- Manual / E2E-like check:
  - Seed demo users, run backend + frontend.
  - Login / register / demo for each role lands on correct route.
  - Protected routes redirect unauthenticated and wrong-role users.
  - Refresh rotation works; logout clears cookies and blacklists.

---

## Decisions confirmed during implementation

1. **Demo login contract**: role-based `POST /auth/demo-login` with seeded backend accounts. Implemented.
2. **Register response**: auto-issue tokens on register so the user lands on their role dashboard. Implemented.
3. **Email verification**: Step 2 login allowed for `is_verified=False` (verification enforcement added in Step 3). Implemented.
4. **RS256 keys in local dev**: dev keypair generated in `.env`; HS256 fallback allowed only when keys are absent in dev, RS256 mandatory in `production.py`. Implemented.
5. **Argon2**: enabled (`argon2-cffi` added, Argon2 first in `PASSWORD_HASHERS`). Implemented.
6. **Google button** on `/login`: disabled "Continue with Google (coming in Step 3)" placeholder shown. Implemented.
7. **Logout with invalid/already-blacklisted refresh token**: returns 404 envelope via `NotFound` in `logout_user`; the BFF logout route still clears cookies. Implemented.
