# Step 02 - Authentication and Demo Login

## Summary

Step 2 implements email/password authentication and role-based one-click demo login across Django and Next.js:

- **Backend (`devscore_backend/`)** — six endpoints under `/api/v1/`: register, login, demo login, refresh-token rotation, logout, and `GET/PATCH /users/me`. Tokens are issued by `djangorestframework-simplejwt` with custom `role`, `email` and `name` claims, signed with RS256 when the RSA key pair is configured (otherwise SimpleJWT's default HS256 in development only; production refuses to start without the key pair). Passwords use Argon2 first. Login is throttled per email + IP (5/min); register, refresh and demo login have their own scopes. A management command seed the three demo accounts, and demo accounts are blocked from profile edits.
- **Frontend (`devscore_frontend/`)** — `/login` and `/register` pages with TanStack Form + Zod, one-click demo login cards, Google placeholder, five Next.js BFF auth route handlers that keep JWTs in `httpOnly` cookies, an updated catch-all BFF proxy that refreshes once on upstream 401, a rewritten `src/proxy.ts` that verifies RS256 access tokens with `jose`, refreshes expired sessions with single-flight dedupe, and redirects by role, plus protected layouts/shells for `/dashboard`, `/recruiter` and `/admin` and a logout control.
- **Verified in this workspace** — backend `pytest` 29 passed, `ruff`, `mypy`, `manage.py check`, no pending migrations; frontend `typecheck`, `lint`, `build` pass. Live browser/HTTP-style checks were run during implementation (not re-run for this note); results are recorded under **Testing**.

There is no `.opencode/specs/02-authentication-demo-login.md` (or `02-authentication.md`) in the repository. The scope was derived from the Step 2 section of `docs/project_plan.md`, the plan in `docs/step2_plan.md`, and the code itself.

## Scope Documented

No spec file existed at `.opencode/specs/02-*.md`, so the scope below was reconstructed from `docs/step2_plan.md`, `docs/project_plan.md` (Step 2), the requirement document (§4, §10.2 Authentication, §11, §12, §13), imports/callers, and the files on disk.

| Area | Files |
|---|---|
| Backend dependencies/env | `devscore_backend/requirements.txt`, `devscore_backend/.env.example`, `devscore_backend/.env` (local, not documented with values) |
| Backend settings | `devscore_backend/devscore_backend/settings/base.py`, `devscore_backend/devscore_backend/settings/production.py`, `devscore_backend/devscore_backend/api_urls.py` |
| Accounts app | `devscore_backend/apps/accounts/serializers.py`, `services.py`, `selectors.py`, `permissions.py`, `views.py`, `urls.py` (all new in this step), existing `models.py`/`admin.py` unchanged, no new migration |
| Accounts management command | `devscore_backend/apps/accounts/management/commands/seed_demo_users.py` |
| Core throttling | `devscore_backend/apps/core/throttling.py` |
| Backend tests | `devscore_backend/apps/accounts/tests/test_auth.py` |
| Frontend dependencies/env | `devscore_frontend/package.json`, `package-lock.json`, `.env.local.example`, `.env.local` (local, values not documented) |
| Frontend auth library | `src/types/auth.ts`, `src/lib/auth-cookies.ts`, `src/lib/auth.ts`, `src/lib/jwt.ts`, `src/lib/refresh.ts`, `src/lib/bff.ts`, `src/lib/errors.ts`, `src/lib/serverFetch.ts`, `src/lib/apiClient.ts`, `src/lib/validations/auth.ts`, `src/types/api.ts` (unchanged), `src/hooks/useAuth.ts` |
| Frontend auth BFF routes | `src/app/api/auth/{login,register,demo-login,refresh,logout}/route.ts`, `src/app/api/[...path]/route.ts` |
| Frontend route protection | `src/proxy.ts` |
| Frontend UI | `src/components/modules/auth/{login-form,register-form,logout-button}.tsx`, `src/components/shared/app-shell.tsx`, `src/app/(auth)/layout.tsx`, `(auth)/login/page.tsx`, `(auth)/register/page.tsx`, `src/app/(protected)/layout.tsx`, `dashboard/{page,loading}.tsx`, `recruiter/{page,loading}.tsx`, `src/app/admin/{layout,page,loading}.tsx`, `src/app/page.tsx` |
| Cross-project docs | `docs/step2_plan.md`, `docs/project_plan.md` (Step 2 status lines), `AGENTS.md` |

## Backend Changes

### Settings and dependencies

- `requirements.txt` adds `cryptography>=44,<47` (installed: `46.0.7`) and `argon2-cffi>=23,<26` (installed: `25.1.0`).
- `settings/base.py`:
  - `PASSWORD_HASHERS` puts `Argon2PasswordHasher` first, followed by `PBKDF2PasswordHasher`, `PBKDF2SHA1PasswordHasher` and `ScryptPasswordHasher`. Existing PBKDF2 hashes remain verifiable.
  - `_format_jwt_key(value)` converts literal `\n` sequences in env values into real newlines and trims whitespace.
  - Reads `JWT_PRIVATE_KEY` and `JWT_PUBLIC_KEY`. If **both** are non-empty, `SIMPLE_JWT` gets `ALGORITHM = "RS256"`, `SIGNING_KEY`, `VERIFYING_KEY`. If either is empty, those keys are not set and SimpleJWT falls back to HS256 with `SECRET_KEY` (development convenience).
  - Existing `SIMPLE_JWT` values remain: access lifetime 15 minutes, refresh lifetime 7 days, `ROTATE_REFRESH_TOKENS = True`, `BLACKLIST_AFTER_ROTATION = True`, `UPDATE_LAST_LOGIN = True`, `AUTH_HEADER_TYPES = ("Bearer",)`. (`UPDATE_LAST_LOGIN` currently has no effect because the views drive `AuthTokenSerializer.get_token()` directly instead of calling the serializer's `validate()` method.)
  - Adds throttle rates: `register: 10/min`, `refresh: 20/min`, `demo_login: 10/min` (alongside existing `anon 60/min`, `user 300/min`, `login 5/min`, etc.).
  - Adds demo settings read from env: `DEMO_ADMIN_EMAIL`, `DEMO_RECRUITER_EMAIL`, `DEMO_CANDIDATE_EMAIL`, `DEMO_PASSWORD`. Defaults exist in `base.py`; the values are not reproduced here.
- `settings/production.py` raises `django.core.exceptions.ImproperlyConfigured("JWT_PRIVATE_KEY and JWT_PUBLIC_KEY are required in production (RS256).")` if either key is missing.
- `devscore_backend/api_urls.py` registers `path("", include("apps.accounts.urls"))` alongside the existing `apps.core` include, schema/docs, and the catch-all `ApiNotFoundView`. All paths are under `/api/v1/` and have **no trailing slashes**.

### URLs

`apps/accounts/urls.py` (`app_name = "accounts"`):

| Method | Path under `/api/v1/` | Name | View |
|---|---|---|---|
| POST | `/auth/register` | `register` | `RegisterView` |
| POST | `/auth/login` | `login` | `LoginView` |
| POST | `/auth/demo-login` | `demo-login` | `DemoLoginView` |
| POST | `/auth/refresh-token` | `refresh-token` | `RefreshTokenView` |
| POST | `/auth/logout` | `logout` | `LogoutView` |
| GET, PATCH | `/users/me` | `me` | `MeView` |

A trailing-slash request (e.g. `/api/v1/auth/login/`) does not match these routes and falls through to `ApiNotFoundView` (404).

### Serializers (`apps/accounts/serializers.py`)

- **`UserSerializer`** — `ModelSerializer` exposing `id`, `email`, `first_name`, `last_name`, `full_name` (read-only property), `role`, `is_verified`, `is_demo`, `date_joined`. Everything except names is read-only.
- **`UserUpdateSerializer`** — `ModelSerializer` with only `first_name` and `last_name`. `validate()` inspects raw `initial_data` and raises field errors `"This field cannot be changed."` for any of `email`, `role`, `password`, `is_demo`, `is_active`, `is_verified`, `is_staff`, `is_superuser`. Unknown/unlisted keys (including `id`, `date_joined`) are silently ignored by DRF.
- **`RegisterSerializer`** — plain `Serializer`:
  - `email`: `EmailField`; `validate_email` strips and lowercases the address and rejects case-insensitive duplicates with `"A user with this email already exists."`.
  - `password`: `CharField(write_only=True, trim_whitespace=False)`; validated with Django's `validate_password` against an unsaved `User` carrying the submitted email/first/last names, so the similarity, minimum-length, common-password and numeric validators all apply. Failures are attached to the `password` field.
  - `password_confirm`: optional `write_only` field; if supplied and different from `password`, raises `{"password_confirm": "Passwords do not match."}`.
  - `first_name`, `last_name`: optional, blank allowed, max 150.
  - `role`: `ChoiceField` limited to `candidate` and `recruiter` (`ALLOWED_REGISTRATION_ROLES`); `admin` is rejected.
- **`LoginSerializer`** — `email` (`EmailField`) and `password`.
- **`DemoLoginSerializer`** — `role` choice limited to `candidate`, `recruiter`, `admin` (`DEMO_ROLES`).
- **`RefreshSerializer` / `LogoutSerializer`** — single required `refresh` string.
- **`AuthTokenSerializer(TokenObtainPairSerializer)`** — overrides `get_token(user)` to add `role` (`user.role`), `email` (`user.email`) and `name` (`user.full_name`) into the refresh token payload. The access token (created from the refresh token) carries the same custom claims plus SimpleJWT defaults (`token_type`, `exp`, `iat`, `jti`, `user_id`).

### Selectors (`apps/accounts/selectors.py`)

- `get_user_by_email(email)` — case-insensitive (`email__iexact`) lookup after trimming.
- `get_demo_user(role)` — first user matching `role`, `is_demo=True`, `is_active=True`, ordered by `date_joined`.

### Services (`apps/accounts/services.py`)

- `issue_tokens_for_user(user)` — calls `AuthTokenSerializer.get_token(user)`, returns `{"access": str(refresh.access_token), "refresh": str(refresh)}`.
- `register_user(...)` — inside `transaction.atomic()`, creates a user with `email.strip().lower()`, hashed password, names, given role, `is_verified=False`, `is_demo=False`; then issues tokens and returns `(user, tokens)`. No email verification is sent or enforced.
- `authenticate_user(...)` — normalizes the email to lowercase; if a matching user exists and `is_active` is false it still runs `check_password` (timing equalisation) and raises `AuthenticationFailed("This account is disabled.")`; otherwise calls Django `authenticate(username=normalized_email, password=password)` and raises `AuthenticationFailed("Invalid email or password.")` when no user is returned. Inactive users are rejected.
  - Django's default `ModelBackend` uses exact-match natural-key lookup, and `UserManager` does not override `get_by_natural_key`; accounts created outside registration/seed with an uppercase local part in the stored email may not authenticate through this flow.
- `refresh_tokens(refresh)` — parses the refresh token with `RefreshToken(refresh)` (signature, expiry and blacklist are verified by SimpleJWT); checks that the `user_id` user exists and is active; runs `TokenRefreshSerializer` with the token, which rotates the refresh token and blacklists the old one. Returns `{access, refresh}` where `refresh` is the new rotated token.
- `logout_user(refresh)` — parses and blacklists the refresh token; `TokenError` or `AttributeError` becomes `NotFound("Refresh token is invalid or already blacklisted.")` (HTTP 404). It does not check that the refresh token belongs to `request.user`.
- `demo_login(role)` — looks up the active seeded demo user for the role with `get_demo_user`; if missing raises `NotFound("Demo account is not configured for this role.")`; otherwise issues tokens and returns `(user, tokens)`.
- `ensure_not_demo(user, action)` — raises DRF `PermissionDenied(f"Demo accounts cannot {action}.")` when `user.is_demo` is true.

### Permissions (`apps/accounts/permissions.py`)

- `IsNotDemo(BasePermission)` — allows only authenticated non-demo users; message `"Demo accounts cannot perform this action."`. Defined for reuse in later steps but **not attached to any view yet**; `MeView.patch` calls `ensure_not_demo` directly.

### Views (`apps/accounts/views.py`)

All responses pass through `ApiJSONRenderer`, so success bodies are `{ "success": true, "message": "Operation successful", "data": ... }` unless noted. Errors go through `api_exception_handler`: `message` comes from the status table (`Validation failed`, `Authentication required`, `You do not have permission to perform this action`, `Not found`, etc.; throttling uses `Too many requests. Try again in {wait} seconds.`), and `errors` is a flattened list of `{field, message}`.

- **`RegisterView`** — `POST`, `authentication_classes=[JWTAuthentication]`, `permission_classes=[AllowAny]`, `throttle_classes=[RegisterRateThrottle]`. Validates `RegisterSerializer`, calls `register_user`, returns `201` with `{user, access, refresh}` in `data`.
- **`LoginView`** — `POST`, `JWTAuthentication`, `AllowAny`, `throttle_classes=[LoginRateThrottle]`. Validates `LoginSerializer`, calls `authenticate_user`, issues tokens, returns `200` with `{user, access, refresh}`.
- **`DemoLoginView`** — `POST`, `JWTAuthentication`, `AllowAny`, `throttle_classes=[DemoLoginRateThrottle]`. Validates `DemoLoginSerializer`, calls `demo_login`, returns `200` with `{user, access, refresh}`.
- **`RefreshTokenView`** — `POST`, `JWTAuthentication`, `AllowAny`, `throttle_classes=[RefreshRateThrottle]`. Validates `RefreshSerializer`, calls `refresh_tokens`, returns `200` with `{access, refresh}`.
- **`LogoutView`** — `POST`, default authentication (`JWTAuthentication` from DRF defaults), default permission `IsAuthenticated`, default throttle classes (`AnonRateThrottle` + `UserRateThrottle`). Validates `LogoutSerializer`, calls `logout_user`, returns `200` with `data: {"detail": "Logged out successfully."}`.
- **`MeView`** — `GET` returns `UserSerializer(request.user).data`; `PATCH` rejects demo users first via `ensure_not_demo` (403), then validates/patches `UserUpdateSerializer` (`partial=True`) and returns the updated user. Default authentication/permission/throttles apply.

Because the views use `authentication_classes=[JWTAuthentication]` with `AllowAny` on the public auth endpoints, an `Authorization` header on those requests will still be processed (useful to know for throttle-key behaviour).

### Throttling (`apps/core/throttling.py`)

- `get_client_ip(request)` — returns the first IP in `X-Forwarded-For` **only** when `settings.BFF_SHARED_SECRET` is non-empty, the request sends a matching `X-BFF-Secret` header, and `X-Forwarded-For` is present; otherwise returns `REMOTE_ADDR` (or `"unknown"`).
- `LoginRateThrottle` — scope `login` (5/min). Key is `<email or "anonymous">:<client IP>`, with email read from `request.data` (lowercased/stripped; parsing failures fall back to `anonymous`).
- `RegisterRateThrottle` — subclasses DRF `AnonRateThrottle`, scope `register` (10/min). Uses DRF's `get_ident()` (an anonymous user bypasses it; an authenticated user has no register throttle of this scope).
- `RefreshRateThrottle` — scope `refresh` (20/min), keyed by `get_client_ip`.
- `DemoLoginRateThrottle` — scope `demo_login` (10/min), keyed by `get_client_ip`.
- Existing `ContactRateThrottle`, `CodeRunRateThrottle`, `CodeSubmitRateThrottle`, `InvitationRateThrottle` remain unchanged.
- Cache backend depends on `REDIS_URL`: Redis when set, otherwise `LocMemCache` (`devscore-local`). In local development the `.env` leaves `REDIS_URL` blank, so throttle counters live in the Django process and reset on restart.

### Management command

`apps/accounts/management/commands/seed_demo_users.py` — `manage.py seed_demo_users`:
- Runs inside `transaction.atomic()`.
- For the Admin, Recruiter and Candidate demo accounts (emails from `settings.DEMO_*_EMAIL`), gets or creates each user by normalized lowercase email, then applies every run: role, first/last name (`Demo`/`Admin` etc.), `is_active=True`, `is_verified=True`, `is_demo=True`, `set_password(settings.DEMO_PASSWORD)`, and `is_staff`/`is_superuser` only for the Admin demo account.
- Idempotent: repeated runs leave three demo users and force the expected fields/password.

### Migrations

No model changes were made in Step 2; `apps/accounts/migrations/` still contains only `0001_initial.py`. Token blacklisting uses the existing `rest_framework_simplejwt.token_blacklist` app already in `INSTALLED_APPS` from Step 1.

## Frontend Changes

### Libraries and types

- `src/types/auth.ts` — `UserRole = "candidate" | "recruiter" | "admin"`; `User` (`id, email, first_name, last_name, full_name, role, is_verified, is_demo, date_joined`); `AuthResponse` (`user, access, refresh`); `SessionResponse` (`user`); `RefreshResponse` (`access, refresh`); `ROLE_HOME` map (`candidate → /dashboard`, `recruiter → /recruiter`, `admin → /admin`). The `User` field names match `UserSerializer` exactly.
- `src/lib/validations/auth.ts` — Zod schemas used by TanStack Form:
  - `loginSchema`: trimmed non-empty valid email; non-empty password.
  - `registerSchema`: `first_name`/`last_name` trimmed strings with max 150 (empty allowed), trimmed valid email, `role` enum `["candidate", "recruiter"]`, `password` min 8 and not entirely numeric, `password_confirm` non-empty, plus object-level refine matching passwords with the error on `password_confirm`.
- `src/lib/errors.ts` — `ApiError(message, status, errors)` extracted from `serverFetch.ts` so browser components can import it without pulling in `next/headers`. `serverFetch.ts` re-exports it; `apiClient.ts` imports it from here.
- `src/lib/auth-cookies.ts` — cookie names `devscore_access_token` / `devscore_refresh_token`, max ages 15 minutes / 7 days, `authCookieOptions(maxAge)` with `httpOnly: true`, `sameSite: "lax"`, `path: "/"`, `secure: process.env.NODE_ENV === "production"`.
- `src/lib/auth.ts` — `getAccessToken`, `getRefreshToken`, `setAuthCookies({access, refresh?})`, `clearAuthCookies` using `cookies()` from `next/headers`. Re-exports the cookie constants. Only callable from route handlers/server actions (Server Components cannot set cookies).
- `src/lib/jwt.ts` — `verifyAccessToken(token)`:
  - Reads `JWT_PUBLIC_KEY` from env, converts literal `\n` to newlines, lazily imports the PEM with `jose.importSPKI(pem, "RS256")` and caches the `Promise<CryptoKey>` in module scope.
  - Returns `null` if the env key is absent, verification throws (wrong algorithm/signature or expired token), or `user_id`/`role`/`email` claims are not strings.
  - Returns the payload typed as `{ user_id, role, email, name?, exp? }`. It does not check the `token_type` claim.
- `src/lib/refresh.ts` — `refreshTokensSingleFlight(refresh)`:
  - Direct server-side `POST ${API_URL}/api/v1/auth/refresh-token` with JSON `{ refresh }`, `Accept`, `Content-Type`, optional `X-BFF-Secret`, `cache: "no-store"`.
  - Returns `envelope.data` (`{access, refresh}`) only on 2xx JSON `success: true`; returns `null` for non-JSON, non-2xx, `success: false`, or network errors.
  - Deduplicates concurrent calls with the same refresh token via a module-level `Map<string, Promise<TokenPair | null>>`, deleted in `.finally()`. This is per Node.js process, not shared across serverless instances.
- `src/lib/bff.ts` — server-side helpers:
  - `errorEnvelope(message, status, errors = [])` returns `{success:false, message, errors}` JSON.
  - `isAllowedOrigin(request)`: allows requests with no `Origin` header; when `Origin` is present it must equal `request.nextUrl.origin` or `NEXT_PUBLIC_APP_URL` (when set). Used only by the dedicated auth route handlers.
  - `bffHeaders(contentType?)`: `Accept: application/json`, optional `Content-Type`, optional `X-BFF-Secret: process.env.BFF_SHARED_SECRET`.
  - `forwardForwardedFor(request, headers)` — copies `X-Forwarded-For` if present; defined but **not called anywhere**.
  - `callDjangoAuth<T>(path, body, token?)`: `POST ${API_URL}/api/v1${path}` with JSON body, optional `Authorization: Bearer <token>`, returns `{ ok, status, envelope }`; non-JSON response → `{ok:false,status:502,envelope:null}`; fetch failure → `{ok:false,status:503,envelope:null}`.
- `src/lib/serverFetch.ts` — still dynamically imports `next/headers`, reads `devscore_access_token`, sends `Authorization: Bearer`, `X-BFF-Secret` when configured, unwraps the envelope and throws `ApiError`. Used by protected layouts.
- `src/lib/apiClient.ts` — browser fetch wrapper against `/api${path}` with `credentials: "include"`; unchanged contract apart from importing `ApiError` from `@/lib/errors`.

### BFF route handlers (`src/app/api/auth/*/route.ts`)

All five validate `isAllowedOrigin` first (403 `"Origin not allowed."` when rejected) and parse JSON where needed (400 `"Invalid JSON body."`). They call `callDjangoAuth` and set/clear cookies with `@/lib/auth`. Tokens are never returned to the browser.

| Route | Request | Django call | Cookie action | Browser response |
|---|---|---|---|---|
| `POST /api/auth/login` | JSON `{email,password}` | `POST /auth/login` | sets access + refresh | 200 `{success:true,message:"Logged in successfully.",data:{user}}` |
| `POST /api/auth/register` | JSON `{email,password,password_confirm?,first_name?,last_name?,role}` | `POST /auth/register` | sets access + refresh | 201 `{success:true,message:"Account created successfully.",data:{user}}` |
| `POST /api/auth/demo-login` | JSON `{role}` | `POST /auth/demo-login` | sets access + refresh | 200 `{success:true,message:"Demo login successful.",data:{user}}` |
| `POST /api/auth/refresh` | No body read | calls `refreshTokensSingleFlight` using refresh cookie | rotates both cookies | 200 `{success:true,message:"Token refreshed.",data:{}}` |
| `POST /api/auth/logout` | No body read | if access **and** refresh cookies exist: `POST /auth/logout` with Bearer access and `{refresh}` | always clears both cookies | 200 `{success:true,message:"Logged out successfully.",data:{}}` |

Error behavior for login/register/demo-login:

- If Django returned an error envelope, it is forwarded verbatim with Django's status (e.g. 400, 401, 429).
- If Django could not be reached (`callDjangoAuth` status 503), returns that status with `message` `"Authentication service is unavailable."`.
- If Django returned non-JSON (mapped to 502), returns 502 with `message` `"Login failed."`, `"Registration failed."`, or `"Demo login failed."`.
- `refresh` returns 401 `"No refresh token."` with `errors: [{field:"refresh",message:"Not authenticated."}]` when the cookie is absent; returns 401 `"Session expired. Please log in again."` with `errors: [{field:"refresh",message:"Invalid or expired refresh token."}]` when `refreshTokensSingleFlight` returns `null` (including backend 429/network failures, which are collapsed to `null`).

The `logout` route ignores the upstream logout result; cookies are cleared regardless, and if either cookie is missing it skips calling Django. The route uses its own origin check; `POST /api/auth/logout` from the browser has no request body and does not send a JSON `Content-Type`.

### Catch-all BFF proxy (`src/app/api/[...path]/route.ts`)

Exports `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS` all mapped to `forward`:

1. Builds target `${API_URL}/api/v1/${path.join("/")}` and copies the incoming query string.
2. Reads the body as `ArrayBuffer` for every method except `GET`/`HEAD`.
3. Sends `Content-Type` if the client sent one, `Accept` from the client or `application/json`, `Authorization: Bearer <access cookie>` when present, `X-BFF-Secret` when configured, and forwards `X-Forwarded-For` if the client sent one.
4. If the fetch throws (Django unreachable), returns 502 with `{success:false, message: "The API service is unavailable. Please try again shortly.", errors: [{field:"non_field_errors", message:"Could not reach the API server."}]}`.
5. If upstream returns **401** and a refresh cookie exists, calls `refreshTokensSingleFlight(refresh)`; on success sets new cookies with `setAuthCookies` and retries the upstream request **once** with the new access token. (A second 401 is streamed back as-is; cookies are not cleared here.)
6. Streams the upstream body back with its status, copying only `content-type`, `content-disposition`, `cache-control`, `etag`.

This route has no origin check; the dedicated `/api/auth/*` handlers are matched before the catch-all by Next.js routing.

### Route protection (`src/proxy.ts`)

- `ROLE_RULES`: exact path or prefix (`pathname === prefix || pathname.startsWith(prefix + "/")`) → `/dashboard` candidate, `/recruiter` recruiter, `/admin` admin, `/attempt` candidate.
- `config.matcher`: `/dashboard/:path*`, `/recruiter/:path*`, `/admin/:path*`, `/attempt/:path*`, `/login`, `/register`. `/` is not matched.
- For matched requests:
  1. Verify `devscore_access_token` with `verifyAccessToken` (RS256 + `JWT_PUBLIC_KEY`).
  2. If no valid payload, and `devscore_refresh_token` exists, call `refreshTokensSingleFlight`, then verify the new access token; only remember the refreshed pair if verification succeeds.
  3. **Auth pages (`/login`, `/register`)**: valid payload → redirect to `ROLE_HOME[role]` (set refreshed cookies if any). Otherwise pass through and clear stale auth cookies if either cookie was present.
  4. **Protected pages with no valid payload**: redirect to `/login?next=<pathname+search>` and clear stale cookies if present.
  5. **Wrong role**: redirect to `ROLE_HOME[payload.role]` (preserving refreshed cookies if any).
  6. **Allowed**: `NextResponse.next()`, passing a rewritten `cookie` request header containing refreshed tokens when a refresh occurred, and setting updated cookies on the response so the same request's Server Components see the new access token.
- Next 16 proxy defaults to the Node.js runtime; `refreshTokensSingleFlight` runs inside it.

### Pages, forms and shell

- **`src/app/(auth)/layout.tsx`** — centered `bg-muted/30` layout with a `DevScore` link to `/`, children in `max-w-lg`.
- **`/login`** (`(auth)/login/page.tsx`, async Server Component) — reads awaited `searchParams.next` when it is a string; renders metadata (`title: "Login"`) and Card with `LoginForm nextPath`.
  - `LoginForm` (`"use client"`): TanStack Form with `loginSchema` as `onChange` validator. Submits `POST /auth/login` through `apiClient`; on success toasts `"Welcome back!"`, pushes `resolveTarget(user.role, nextPath)` and `router.refresh()`. On `ApiError`, maps the first error per field into local `serverErrors`, toasts `error.message`; non-`ApiError` toasts `"Something went wrong. Please try again."`.
  - `resolveTarget` only honours `nextPath` if it starts with `/`, not `//`, and equals the role's home or starts with `${home}/`; otherwise it redirects to `ROLE_HOME[role]`. Consequently `/attempt/...` is not honoured after login (candidate home is `/dashboard`).
  - Field errors show below inputs; `aria-invalid`/`aria-describedby` are set on login inputs. Submit button disabled when `!canSubmit || isSubmitting`, shows spinner/`"Logging in..."`.
  - Disabled outline button `"Continue with Google (coming in Step 3)"`.
  - Quick Demo Login cards (Admin shield / Recruiter building / Candidate user icons, descriptions, `Login` affordance). Clicking one calls `POST /auth/demo-login` with `{role}` through `apiClient`; while pending all cards are disabled and the clicked card shows a spinner/`"Logging in..."`; success toasts `` `Logged in as demo ${role}.` `` and redirects via `resolveTarget`; `ApiError` toasts the server message; other errors toast `"Demo login failed. Please try again."`.
  - Footer link to `/register`.
- **`/register`** (`(auth)/register/page.tsx`) — metadata `title: "Create Account"`; Card with `RegisterForm`.
  - `RegisterForm`: TanStack Form defaults `{first_name:"", last_name:"", email:"", role:"candidate", password:"", password_confirm:""}`; `registerSchema` validator; role selector cards (Candidate/Recruiter with `aria-pressed`); name fields side-by-side; email/password/confirm fields; maps `ApiError.errors` to a `serverErrors` record; on success toasts `"Account created. Welcome to DevScore!"`, pushes `ROLE_HOME[user.role]`, `router.refresh()`. Submit disabled while pending. Server-side field errors replace client errors for that field. Link to `/login`.
- **`LogoutButton`** (`components/modules/auth/logout-button.tsx`) — `apiClient("/auth/logout", { method: "POST" })`; catches errors and always runs `queryClient.clear()`, `router.push("/login")`, `router.refresh()`; disables itself while pending (`"Logging out..."`).
- **`useAuth(initialUser?)`** (`hooks/useAuth.ts`) — TanStack Query key `["auth","me"]`, query `/users/me` via `apiClient`, `initialData: initialUser`, `staleTime: 60_000`, `retry: false`; returns `{user, isLoading, isError, refetch}`.
- **`AppShell`** (`components/shared/app-shell.tsx`, client) — receives the server-fetched `user`; calls `useAuth(initialUser)`; uses Redux `ui.sidebarOpen`, `setSidebarOpen`, `toggleSidebar` with mobile overlay/close/open buttons; brand link to role home; nav items: candidate → Dashboard (`/dashboard`), recruiter → Overview (`/recruiter`), admin → Admin (`/admin`); footer shows role icon, `full_name || email`, role `Badge`, and a `Demo` warning `Badge` when `is_demo`; renders `LogoutButton`; mobile header with menu button; `<main>` for children.
- **`(protected)/layout.tsx`** — async Server Component; `serverFetch<User>("/users/me")`; on `ApiError` with status 401 redirects `/login` (no `next` param here); rethrows other errors; renders `<AppShell user={user}>{children}</AppShell>`. Covers `/dashboard` and `/recruiter`.
- **Placeholder pages**:
  - `(protected)/dashboard/page.tsx` — title `Candidate Dashboard`, heading "Dashboard", StatCards (`Invitations 0`, `Completed attempts 0`, `Average score —`) and EmptyState "No invitations yet".
  - `(protected)/recruiter/page.tsx` — title `Recruiter Overview`, heading "Recruiter Overview", StatCards (`Active assessments 0`, `Problems 0`, `Credits —`) and EmptyState "No assessments yet".
  - `admin/layout.tsx` — literal `/admin` folder has its own layout (does not inherit `(protected)` layout): `serverFetch("/users/me")`, 401 → `/login`, non-admin role → `ROLE_HOME[user.role]`, otherwise `<AppShell>`.
  - `admin/page.tsx` — title `Admin`, heading "Admin", StatCards (`Users —`, `Companies —`, `Activity —`), EmptyState "Admin tools are coming soon".
  - `loading.tsx` skeleton files exist for dashboard, recruiter and admin.
- **Public home** (`src/app/page.tsx`) — replaced the create-next-app starter with a minimal centered DevScore hero and buttons linking to `/login` and `/register`.
- There is no `(public)` route group yet, no `/attempt` page yet, and no `/verify-email`, `/forgot-password`, `/reset-password` pages yet.

### Cross-project consistency checks

- Backend `UserSerializer` fields match frontend `User` interface; roles match; `ROLE_HOME` paths match the actual route folders and proxy role rules.
- Backend `/auth/refresh-token` response `{access, refresh}` matches `RefreshResponse` and `refresh.ts`; the frontend BFF path is `/api/auth/refresh` while the Django path is `/api/v1/auth/refresh-token` (used directly by `refresh.ts`).
- Token claims: backend adds `user_id`, `role`, `email`, `name` (plus standard claims); frontend `verifyAccessToken` requires string `user_id`, `role`, `email`. This aligns with SimpleJWT's `user_id` claim (not `sub`).
- **Validation mismatch**: frontend `registerSchema` enforces only minimum length 8 and not-all-numeric, whereas Django also rejects common passwords and passwords too similar to email/names; those failures surface only after submit via mapped server field errors. Requirement §11 asks Zod rules to match DRF rules.
- **Password confirm**: frontend always sends `password_confirm`; backend treats it as optional. When omitted directly via API, password only is validated.
- **Success messages differ by layer**: Django endpoints return the renderer's default `"Operation successful"` for all success bodies; the Next BFF route handlers return their own custom success messages listed above.
- **Cookie vs direct clients**: Browser JS never sees tokens; direct API clients (Postman) receive tokens in Django response `data` and must send `Authorization: Bearer <access>` for `/users/me` and `/auth/logout`.

## Third-Party Packages Used

### New in this step

| Package | Version (requirements / installed) | Used in | Why it is needed | What it saves writing |
|---|---|---|---|---|
| `cryptography` | `>=44,<47` / `46.0.7` | `devscore_backend/requirements.txt`, `settings/base.py` (`SIMPLE_JWT` RS256 config) | Provides the cryptographic backend PyJWT needs to sign and verify RS256 JWTs in SimpleJWT. Code does not import it directly. | Implementing RSA/PKCS#1 signing and verification by hand |
| `argon2-cffi` | `>=23,<26` / `25.1.0` | `devscore_backend/requirements.txt`, `settings/base.py` (`PASSWORD_HASHERS`) | Argon2 password hashing via Django's `Argon2PasswordHasher`. | Custom password hashing/parameter handling |
| `jose` | `^6.3.1` / `6.3.1` | `devscore_frontend/package.json`, `src/lib/jwt.ts` (`importSPKI`, `jwtVerify`) | Verifies RS256 access tokens in `proxy.ts` using only the public key. | Manual PEM parsing and RS256 JWT verification on top of Node `crypto` |

### Existing packages used in new ways

| Package | Version | New usage in this step |
|---|---|---|
| `djangorestframework-simplejwt` | 5.5.1 (backend) | Custom `AuthTokenSerializer` claims, `RefreshToken` rotation/blacklist flow, `JWTAuthentication`/permission classes on new views, token blacklist app writes |
| `@tanstack/react-form` | 1.33.6 | First actual use: `login-form.tsx`, `register-form.tsx` |
| `zod` | 4.6.7 | First actual use: `src/lib/validations/auth.ts` schemas consumed by the forms |
| `@tanstack/react-query` | 5.108.7 | First query hook: `src/hooks/useAuth.ts` |
| `@reduxjs/toolkit` / `react-redux` | 2.16.0 / 9.3.1 | First UI consumer of `ui` slice state/actions in `app-shell.tsx` |
| `lucide-react` / `sonner` | 1.92.0 / 2.0.8 | Icons and toasts in auth forms, logout, shell and placeholder pages |
| `tailwindcss` utilities / shadcn primitives (`button`, `input`, `card`, `badge`, `skeleton`) | Step 1 versions | First feature pages built with the shared primitives |
| `next` | 16.5.1 | `proxy.ts` now does async Node-runtime work (JWT verify + backend refresh) rather than only cookie presence |

No other dependency changes were made. `PyJWT` (`jwt` Python module, installed 2.15.1 as a transitive dependency of SimpleJWT) is imported directly by `apps/accounts/tests/test_auth.py` to inspect token headers/claims, but it is not pinned directly in `requirements.txt`.

## Request and Data Flow

### A. Register

```text
/register (RegisterForm, "use client")
  -> TanStack Form + registerSchema validation
  -> apiClient("/auth/register", POST, JSON {first_name,last_name,email,role,password,password_confirm})
  -> POST /api/auth/register (Next BFF route handler)
       -> isAllowedOrigin check
       -> callDjangoAuth("/auth/register", payload)
            -> POST http://localhost:8000/api/v1/auth/register
               headers: Content-Type: application/json, Accept: application/json,
                        X-BFF-Secret (if set)
  -> Django RegisterView (AllowAny, RegisterRateThrottle 10/min)
       -> RegisterSerializer:
            email lowercase + duplicate check
            password_confirm match (if supplied)
            Django password validators against candidate user
            role in [candidate, recruiter]
       -> register_user(): transaction.atomic() -> User.objects.create_user(
            email=lowercased, password, names, role, is_verified=False, is_demo=False)
       -> issue_tokens_for_user(): AuthTokenSerializer.get_token(user)
            -> refresh+access with role/email/name claims
       -> ApiJSONRenderer wraps:
            201 { success: true, message: "Operation successful",
                  data: { user: {...}, access: "<jwt>", refresh: "<jwt>" } }
  -> BFF extracts access/refresh/user
       -> setAuthCookies({ access, refresh })  (httpOnly, SameSite=Lax, path=/, secure in prod)
       -> returns 201 { success: true, message: "Account created successfully.",
                        data: { user } }   (tokens never reach browser JS)
  -> RegisterForm toasts, router.push(ROLE_HOME[user.role]), router.refresh()
  -> proxy.ts allows /dashboard or /recruiter because the access cookie is valid RS256
```

### B. Email/password login

```text
/login (LoginForm)
  -> loginSchema validation
  -> apiClient("/auth/login", POST, {email,password})
  -> POST /api/auth/login (Next BFF route handler)
       -> origin check -> callDjangoAuth("/auth/login", payload)
  -> Django LoginView (AllowAny, LoginRateThrottle 5/min per email + client IP)
       -> LoginSerializer validates email/password shape
       -> authenticate_user():
            email lowercase
            inactive existing user -> check_password then AuthenticationFailed("This account is disabled.")  (401)
            Django authenticate(username=lower_email, password)
            failure -> AuthenticationFailed("Invalid email or password.")  (401)
       -> issue_tokens_for_user(user) -> access + refresh
       -> 200 { success: true, message: "Operation successful",
                data: { user, access, refresh } }
  -> BFF sets cookies, returns { success: true, message: "Logged in successfully.", data: { user } }
  -> LoginForm resolves target:
       nextPath allowed only if safe internal path and equals/prefixes role home; else ROLE_HOME[role]
       router.push(target); router.refresh()
```

Unverified users (`is_verified=False`) are allowed to log in in Step 2. There is no email verification step yet.

### C. One-click demo login

```text
/login Quick Demo Login button (Admin / Recruiter / Candidate)
  -> apiClient("/auth/demo-login", POST, {role})
  -> POST /api/auth/demo-login (Next BFF route handler)
       -> origin check -> callDjangoAuth("/auth/demo-login", payload)
  -> Django DemoLoginView (AllowAny, DemoLoginRateThrottle 10/min per client IP)
       -> DemoLoginSerializer: role in [candidate, recruiter, admin]
       -> demo_login(role):
            get_demo_user(role): User(role=role, is_demo=True, is_active=True).order_by(date_joined).first()
            none -> 404 NotFound("Demo account is not configured for this role.")
            issue_tokens_for_user(demo_user)
       -> 200 { success: true, message: "Operation successful",
                data: { user, access, refresh } }
  -> BFF sets cookies, returns { success: true, message: "Demo login successful.", data: { user } }
  -> toast "Logged in as demo <role>."; redirect to role home (/admin, /recruiter or /dashboard)
```

Demo users are created beforehand with `.\venv\Scripts\python.exe devscore_backend\manage.py seed_demo_users` (reads backend `DEMO_*` env vars/settings). The frontend never receives demo credentials; it only sends the role.

### D. Protected route guard / proxy refresh

```text
Browser requests /admin (or /dashboard, /recruiter, /attempt...)
  -> src/proxy.ts (matcher matches)
  -> verify devscore_access_token with jose RS256 + JWT_PUBLIC_KEY
  Cases:
    1) Access token valid:
         - /login or /register -> 307 redirect to ROLE_HOME[role]
         - wrong role for required path -> 307 redirect to ROLE_HOME[role]
         - correct role -> NextResponse.next()
    2) Access missing/invalid/expired, refresh cookie present:
         refreshTokensSingleFlight(refresh)
           -> POST ${API_URL}/api/v1/auth/refresh-token {refresh}
              headers X-BFF-Secret (if set)
           -> Django RefreshTokenView -> refresh_tokens():
                old token verified (signature/exp/blacklist), user exists & active,
                TokenRefreshSerializer rotates: blacklist old, issue new refresh + access
                -> 200 { success: true, message: "Operation successful",
                         data: { access, refresh } }
         -> verify new access token
         - valid:
             /login|/register -> redirect to ROLE_HOME[role] with Set-Cookie
             wrong role -> redirect to ROLE_HOME[role] with Set-Cookie
             allowed -> NextResponse.next({ request: { headers: updated cookie header } })
                         + Set-Cookie with new tokens
         - refresh failed / new token not verifiable:
             redirect (protected) -> /login?next=<encoded path+search>, clear stale cookies
             pass through (auth page) and clear stale cookies if present
    3) No valid access and no refresh:
         - protected -> 307 /login?next=<path+search>
         - /login or /register -> NextResponse.next() (clear cookies if any present)
```

Design note: `refreshTokensSingleFlight` is keyed by the old refresh token in module scope, so simultaneous requests in the same Node process share one rotation; SimpleJWT has already blacklisted the old token, so duplicate rotations would otherwise fail. This map is not shared across separate serverless/Node instances.

### E. Browser API call through catch-all BFF with transparent refresh

```text
Client component
  -> apiClient("/users/me", GET)
  -> fetch("/api/users/me", { credentials: "include" })
  -> src/app/api/[...path]/route.ts (GET forward)
       -> GET ${API_URL}/api/v1/users/me
          Accept: application/json, Authorization: Bearer <access cookie>,
          X-BFF-Secret (if set), X-Forwarded-For (if incoming request had it)
  -> if upstream 200: stream body/status back; apiClient unwraps envelope.data
  -> if upstream 401 and refresh cookie present:
       refreshTokensSingleFlight(refresh)
       -> on success setAuthCookies(new access, new refresh) then retry GET once with new Bearer
       -> if refresh fails/absent: stream original upstream 401 envelope
  -> if Django unreachable: 502 { success: false,
       message: "The API service is unavailable. Please try again shortly.",
       errors: [{field: "non_field_errors", message: "Could not reach the API server."}] }
```

`useAuth` uses this path for `GET /api/users/me`. Protected layout shells use `serverFetch("/users/me")` directly against Django on the server with the same cookie.

### F. Explicit refresh endpoint

```text
POST /api/auth/refresh
  -> origin check
  -> read refresh cookie (next/headers cookies())
  -> no cookie: 401 { success: false, message: "No refresh token.",
                       errors: [{field:"refresh", message:"Not authenticated."}] }
  -> refreshTokensSingleFlight(refresh)
  -> null: 401 { success: false, message: "Session expired. Please log in again.",
                 errors: [{field:"refresh", message:"Invalid or expired refresh token."}] }
  -> success: setAuthCookies(new pair) and
     200 { success: true, message: "Token refreshed.", data: {} }
```

### G. Logout

```text
AppShell "Log out" (LogoutButton)
  -> apiClient("/auth/logout", POST)   (no request body)
  -> POST /api/auth/logout (Next BFF route handler)
       -> origin check
       -> read access + refresh cookies
       -> if both exist: callDjangoAuth("/auth/logout", { refresh }, access)
            -> POST /api/v1/auth/logout
               Authorization: Bearer <access>, Content-Type: application/json
            -> Django LogoutView (IsAuthenticated)
                 -> LogoutSerializer requires refresh
                 -> logout_user(): RefreshToken(refresh) + blacklist()
                 -> 200 { success: true, message: "Operation successful",
                          data: { detail: "Logged out successfully." } }
       -> clearAuthCookies() regardless of Django result
       -> 200 { success: true, message: "Logged out successfully.", data: {} }
  -> LogoutButton finally: queryClient.clear(); router.push("/login"); router.refresh()
```

If the access token is expired, Django's `/auth/logout` returns 401; the BFF still clears cookies but the refresh token is not blacklisted server-side in that case.

### H. Server-side layout auth / role check

```text
GET /dashboard or /recruiter
  -> proxy.ts verifies access cookie and role (candidate / recruiter)
  -> (protected)/layout.tsx (Server Component)
       -> serverFetch<User>("/users/me")
            GET ${API_URL}/api/v1/users/me with Authorization Bearer access cookie
       -> 401 ApiError -> redirect("/login")
       -> renders <AppShell user={user}>
GET /admin
  -> proxy.ts requires admin role
  -> src/app/admin/layout.tsx
       -> serverFetch<User>("/users/me")
       -> 401 -> redirect("/login")
       -> role !== "admin" -> redirect(ROLE_HOME[user.role])
       -> renders <AppShell user={user}>
```

Profile edit (`PATCH /api/v1/users/me`) exists on the backend but no frontend UI calls it yet.

## API Testing (Postman)

Base URL: `http://localhost:8000` (default of `API_URL`; Django settings do not set a separate API base path variable). Start Django from the repository root:

```powershell
.\venv\Scripts\python.exe devscore_backend\manage.py runserver 127.0.0.1:8000
```

Before testing demo login, seed the demo accounts (also required for the 200 success path of `/auth/demo-login`):

```powershell
.\venv\Scripts\python.exe devscore_backend\manage.py seed_demo_users
```

General rules:
- All paths are under `/api/v1/` with **no trailing slash**.
- Direct Django requests use `Content-Type: application/json`; protected endpoints use `Authorization: Bearer <access>`.
- Django success envelope: `{ "success": true, "message": "Operation successful", "data": ... }`.
- Django error envelope: `{ "success": false, "message": "<status-table message>", "errors": [ { "field": "...", "message": "..." } ] }`.
- Copy `data.access` and `data.refresh` from login/register/demo-login into Postman variables. Access tokens last 15 minutes; refresh tokens last 7 days and are rotated (old one blacklisted) after `/auth/refresh-token`.

There is **no Postman collection** in the repository. Swagger schema generation validates, but the auth views declare `responses={200: None}` / `{201: None}`, so the OpenAPI document does not describe their success payloads.

### POST /api/v1/auth/register

Auth: none (public)
Headers: `Content-Type: application/json`
Body:
```json
{
  "email": "new.candidate@example.com",
  "password": "StrongPass123!",
  "password_confirm": "StrongPass123!",
  "first_name": "New",
  "last_name": "Candidate",
  "role": "candidate"
}
```
Success (201):
```json
{
  "success": true,
  "message": "Operation successful",
  "data": {
    "user": {
      "id": "1859c73d-022e-4787-8a0b-62a8747dca5f",
      "email": "new.candidate@example.com",
      "first_name": "New",
      "last_name": "Candidate",
      "full_name": "New Candidate",
      "role": "candidate",
      "is_verified": false,
      "is_demo": false,
      "date_joined": "2026-12-16T11:58:57.106067Z"
    },
    "access": "<jwt-access-token>",
    "refresh": "<jwt-refresh-token>"
  }
}
```
Errors:
- 400 — missing required fields:
```json
{
  "success": false,
  "message": "Validation failed",
  "errors": [
    { "field": "email", "message": "This field is required." },
    { "field": "password", "message": "This field is required." },
    { "field": "role", "message": "This field is required." }
  ]
}
```
- 400 — invalid role (`"role": "admin"`): `errors: [{ "field": "role", "message": "\"admin\" is not a valid choice." }]`
- 400 — duplicate email (case-insensitive): `errors: [{ "field": "email", "message": "A user with this email already exists." }]`
- 400 — weak password: `errors` has one or more entries on `password` from Django validators (e.g. `"This password is too short. It must contain at least 8 characters."`)
- 400 — password mismatch: `errors: [{ "field": "password_confirm", "message": "Passwords do not match." }]`
- 400 — invalid email: `errors: [{ "field": "email", "message": "Enter a valid email address." }]`
- 429 — too many registrations from the same IP (`register` scope, 10/min); body uses the standard throttle envelope (`"Too many requests. Try again in N seconds."`).

### POST /api/v1/auth/login

Auth: none (public)
Headers: `Content-Type: application/json`
Body:
```json
{
  "email": "new.candidate@example.com",
  "password": "StrongPass123!"
}
```
Success (200): same `data` shape as register:
```json
{
  "success": true,
  "message": "Operation successful",
  "data": {
    "user": {
      "id": "1859c73d-022e-4787-8a0b-62a8747dca5f",
      "email": "new.candidate@example.com",
      "first_name": "New",
      "last_name": "Candidate",
      "full_name": "New Candidate",
      "role": "candidate",
      "is_verified": false,
      "is_demo": false,
      "date_joined": "2026-12-16T11:58:57.106067Z"
    },
    "access": "<jwt-access-token>",
    "refresh": "<jwt-refresh-token>"
  }
}
```
Errors:
- 400 — missing fields:
```json
{
  "success": false,
  "message": "Validation failed",
  "errors": [
    { "field": "email", "message": "This field is required." },
    { "field": "password", "message": "This field is required." }
  ]
}
```
- 401 — wrong password or unknown email:
```json
{
  "success": false,
  "message": "Authentication required",
  "errors": [ { "field": "detail", "message": "Invalid email or password." } ]
}
```
- 401 — inactive/disabled account: same envelope; `errors: [{ "field": "detail", "message": "This account is disabled." }]`
- 429 — sixth attempt within a minute for the same email + IP:
```json
{
  "success": false,
  "message": "Too many requests. Try again in 60 seconds.",
  "errors": [
    { "field": "detail", "message": "Request was throttled. Expected available in 60 seconds." }
  ]
}
```
Notes:
- Email matching is case-insensitive in the service (input lowercased before `authenticate`), as long as the stored account email is lowercase (registration and seeding store lowercase).
- Login throttle is keyed by email + resolved client IP. For local Postman tests against Django directly, `REMOTE_ADDR` is used unless both `X-Forwarded-For` and a matching `X-BFF-Secret` header are sent (the `BFF_SHARED_SECRET` value from backend `.env`). Local cache is per-process `LocMemCache` when `REDIS_URL` is empty.

### POST /api/v1/auth/demo-login

Auth: none (public)
Headers: `Content-Type: application/json`
Prerequisite: `manage.py seed_demo_users`
Body:
```json
{ "role": "candidate" }
```
Allowed roles: `candidate`, `recruiter`, `admin`.
Success (200):
```json
{
  "success": true,
  "message": "Operation successful",
  "data": {
    "user": {
      "id": "a55cf254-77fe-42d4-abc0-3679de38aff6",
      "email": "candidate@demo.devscore.test",
      "first_name": "Demo",
      "last_name": "Candidate",
      "full_name": "Demo Candidate",
      "role": "candidate",
      "is_verified": true,
      "is_demo": true,
      "date_joined": "2026-12-16T11:56:34.723676Z"
    },
    "access": "<jwt-access-token>",
    "refresh": "<jwt-refresh-token>"
  }
}
```
The Admin demo response uses the admin demo email/name and `role: "admin"`; Recruiter uses recruiter equivalents.
Errors:
- 400 — invalid role:
```json
{
  "success": false,
  "message": "Validation failed",
  "errors": [ { "field": "role", "message": "\"superuser\" is not a valid choice." } ]
}
```
- 404 — demo accounts not seeded (or missing/inactive for that role):
```json
{
  "success": false,
  "message": "Not found",
  "errors": [
    { "field": "detail", "message": "Demo account is not configured for this role." }
  ]
}
```
- 429 — more than 10 demo logins per minute per client IP (`demo_login` throttle).

### POST /api/v1/auth/refresh-token

Auth: none in header; the refresh token goes in the JSON body.
Headers: `Content-Type: application/json`
Body:
```json
{ "refresh": "<jwt-refresh-token-from-login>" }
```
Success (200):
```json
{
  "success": true,
  "message": "Operation successful",
  "data": {
    "access": "<new-jwt-access-token>",
    "refresh": "<new-jwt-refresh-token>"
  }
}
```
The old refresh token is blacklisted; `data.refresh` differs from the request token.
Errors:
- 400 — missing field:
```json
{
  "success": false,
  "message": "Validation failed",
  "errors": [ { "field": "refresh", "message": "This field is required." } ]
}
```
- 401 — malformed/expired/blacklisted/reused token:
```json
{
  "success": false,
  "message": "Authentication required",
  "errors": [ { "field": "detail", "message": "Invalid or expired refresh token." } ]
}
```
- 429 — more than 20 refresh calls per minute per client IP (`refresh` throttle).

### POST /api/v1/auth/logout

Auth: `Authorization: Bearer <access-token>` (any authenticated role; none of the role-specific permissions apply)
Headers:
```
Content-Type: application/json
Authorization: Bearer <access-token>
```
Body:
```json
{ "refresh": "<jwt-refresh-token-from-login>" }
```
Success (200):
```json
{
  "success": true,
  "message": "Operation successful",
  "data": { "detail": "Logged out successfully." }
}
```
The supplied refresh token is blacklisted and cannot be refreshed afterwards.
Errors:
- 400 — missing refresh:
```json
{
  "success": false,
  "message": "Validation failed",
  "errors": [ { "field": "refresh", "message": "This field is required." } ]
}
```
- 401 — missing/invalid/expired access token:
```json
{
  "success": false,
  "message": "Authentication required",
  "errors": [ { "field": "detail", "message": "Authentication credentials were not provided." } ]
}
```
(With a malformed Bearer token, `errors` are flattened from SimpleJWT's `InvalidToken`: `detail`, `code`, `token_class`, `token_type`, `message`.)
- 404 — invalid, expired or already-blacklisted refresh token:
```json
{
  "success": false,
  "message": "Not found",
  "errors": [ { "field": "detail", "message": "Refresh token is invalid or already blacklisted." } ]
}
```

### GET /api/v1/users/me

Auth: `Authorization: Bearer <access-token>` (any authenticated role)
Headers: `Accept: application/json` (and `Authorization`)
Body: none
Success (200):
```json
{
  "success": true,
  "message": "Operation successful",
  "data": {
    "id": "1859c73d-022e-4787-8a0b-62a8747dca5f",
    "email": "new.candidate@example.com",
    "first_name": "New",
    "last_name": "Candidate",
    "full_name": "New Candidate",
    "role": "candidate",
    "is_verified": false,
    "is_demo": false,
    "date_joined": "2026-12-16T11:58:57.106067Z"
  }
}
```
Errors:
- 401 — no or invalid/expired access token:
```json
{
  "success": false,
  "message": "Authentication required",
  "errors": [
    { "field": "detail", "message": "Authentication credentials were not provided." }
  ]
}
```
With `Bearer not-a-token`, the flattened `errors` come from SimpleJWT: `detail: "Given token not valid for any token type"`, `code: "token_not_valid"`, `token_class: "AccessToken"`, `token_type: "access"`, `message: "Token is invalid"` (expired token says `"Token is invalid or expired"`).

### PATCH /api/v1/users/me

Auth: `Authorization: Bearer <access-token>` (any authenticated **non-demo** role). Demo accounts always receive 403 before validation.
Headers:
```
Content-Type: application/json
Authorization: Bearer <access-token>
```
Body (partial update; only names accepted):
```json
{ "first_name": "Updated", "last_name": "Name" }
```
Success (200): `{ "success": true, "message": "Operation successful", "data": { ...updated user object... } }`
Errors:
- 400 — protected field sent (`email`, `role`, `password`, `is_demo`, `is_active`, `is_verified`, `is_staff`, `is_superuser`):
```json
{
  "success": false,
  "message": "Validation failed",
  "errors": [ { "field": "role", "message": "This field cannot be changed." } ]
}
```
Multiple protected fields produce one error entry each.
- 400 — name longer than 150 characters: field error on `first_name` / `last_name`.
- 401 — missing/invalid/expired access token (same shape as GET).
- 403 — demo account:
```json
{
  "success": false,
  "message": "You do not have permission to perform this action",
  "errors": [ { "field": "detail", "message": "Demo accounts cannot update their profile." } ]
}
```

### Suggested Postman test order

1. `manage.py seed_demo_users` (local command).
2. `POST /api/v1/auth/register` with a unique email → save `data.access` as `access` and `data.refresh` as `refresh`.
3. `GET /api/v1/users/me` with `Bearer {{access}}` → expect 200 and the new user.
4. `PATCH /api/v1/users/me` with `Bearer {{access}}` and `{"first_name":"Updated"}` → expect 200.
5. `POST /api/v1/auth/refresh-token` with `{{refresh}}` → save the returned pair into `access`/`refresh` (old refresh is now dead).
6. Repeat step 5 with the **old** refresh token manually → expect 401.
7. `POST /api/v1/auth/logout` with `Bearer {{access}}` and the new `{{refresh}}` → expect 200.
8. `POST /api/v1/auth/refresh-token` with the new `{{refresh}}` → expect 401 (blacklisted).
9. `POST /api/v1/auth/demo-login` for `candidate`, `recruiter` and `admin` → expect 200 each and matching `user.role`/`is_demo: true`.
10. `POST /api/v1/auth/login` with the registered email/password → expect 200.
11. Negative tests: wrong password → 401; `role: "admin"` register → 400; protected field PATCH → 400; sixth bad login for one email → 429; demo account PATCH → 403 (use the `access` from step 9's candidate demo login).

For repeated runs, use a fresh email each time (or clear the local database / restart Django when using LocMem cache to reset throttle counters).

### Testing through the Next.js BFF (optional)

Start Django on `:8000` and Next.js on `:3000` (`npm run dev`), with frontend `.env.local` configured. Use a cookie jar (Postman cookie management or `curl -c/-b`):

| Call | Result |
|---|---|
| `POST http://localhost:3000/api/auth/demo-login` `{"role":"candidate"}` | 200 `{success:true,message:"Demo login successful.",data:{user}}`, sets httpOnly cookies |
| `POST http://localhost:3000/api/auth/register` | 201 `{success:true,message:"Account created successfully.",data:{user}}`, sets cookies |
| `POST http://localhost:3000/api/auth/login` | 200, sets cookies, tokens not in JSON |
| `GET http://localhost:3000/api/users/me` with cookies | 200 envelope from Django (catch-all adds Bearer) |
| `POST http://localhost:3000/api/auth/refresh` with refresh cookie | 200 `{success:true,message:"Token refreshed.",data:{}}`, rotates cookies |
| `POST http://localhost:3000/api/auth/logout` with cookies | 200 `{success:true,message:"Logged out successfully.",data:{}}`, clears cookies |
| `GET http://localhost:3000/dashboard` without cookies | 307 to `/login?next=%2Fdashboard` |
| `GET http://localhost:3000/admin` as candidate cookie | 307 to `/dashboard` |
| `GET http://localhost:3000/login` with valid authenticated cookie | 307 to role home |

The auth BFF routes reject a present `Origin` header that is not the app origin or `NEXT_PUBLIC_APP_URL` with 403 `{"success":false,"message":"Origin not allowed.","errors":[]}`; requests with no `Origin` (curl/Postman) are allowed. Requests with invalid JSON return 400 `"Invalid JSON body."`.

## Environment Variables Added

**Yes — both backend and frontend need `.env` / `.env.local` updates if you are starting from a Step 1 configuration.** The current workspace `.env` and `.env.local` already contain filled values (values are intentionally not reproduced here). Only variable names and behaviour are documented.

### Backend (`devscore_backend/.env`) and `.env.example`

| Variable | Required? | Read by | Notes |
|---|---|---|---|
| `JWT_PRIVATE_KEY` | Yes for RS256 | `settings/base.py` | Private PEM key as one line with literal `\n` newlines. `_format_jwt_key` converts them. Must be paired with `JWT_PUBLIC_KEY`. Production raises `ImproperlyConfigured` if missing. Generate with `openssl genrsa` / `openssl rsa -pubout` (documented in `.env.example`). |
| `JWT_PUBLIC_KEY` | Yes for RS256 | `settings/base.py` | Public PEM matching `JWT_PRIVATE_KEY`, same one-line literal `\n` format. |
| `BFF_SHARED_SECRET` | Strongly recommended | `settings/base.py`, `apps/core/throttling.py` | Shared secret; must exactly match frontend `BFF_SHARED_SECRET`. When non-empty and the request's `X-BFF-Secret` matches, `get_client_ip` trusts `X-Forwarded-For` for login/refresh/demo throttles. |
| `DEMO_ADMIN_EMAIL` | Optional | `settings/base.py`, `seed_demo_users` | Admin demo account email (default defined in `base.py`). |
| `DEMO_RECRUITER_EMAIL` | Optional | same | Recruiter demo account email. |
| `DEMO_CANDIDATE_EMAIL` | Optional | same | Candidate demo account email. |
| `DEMO_PASSWORD` | Optional | same | Password applied to all three demo accounts by `seed_demo_users`. |
| `REDIS_URL` | Environment-dependent | `settings/base.py` | If blank, cache falls back to `LocMemCache` (good for local dev without Redis; throttle counters are per-process). If set to an unreachable Redis, throttle/cache calls will fail. `.env.example` still shows a local Redis URL; the workspace `.env` blanks it. |
| `CELERY_TASK_ALWAYS_EAGER` | Environment-dependent | `settings/base.py` | Not used by auth directly; workspace `.env` sets it true locally since Redis/Celery is not running. |

`.env.example` was updated with the key-generation comment block, `JWT_PRIVATE_KEY=`, `JWT_PUBLIC_KEY=`, `BFF_SHARED_SECRET=`, and the `DEMO_*` email/password section.

If you change `JWT_PRIVATE_KEY`/`JWT_PUBLIC_KEY`, you must also update frontend `JWT_PUBLIC_KEY` to match the new public key.

### Frontend (`devscore_frontend/.env.local`) and `.env.local.example`

| Variable | Required? | Read by | Notes |
|---|---|---|---|
| `API_URL` | Yes | `lib/serverFetch.ts`, `lib/refresh.ts`, `lib/bff.ts`, `app/api/[...path]/route.ts` | Base URL of Django for server-side calls; defaults to `http://localhost:8000`. |
| `JWT_PUBLIC_KEY` | **Yes for route protection** | `lib/jwt.ts` (used by `proxy.ts`) | Must be the **same public key** as backend `JWT_PUBLIC_KEY`, PEM on one line with literal `\n`. Without it `verifyAccessToken` always returns `null`, so protected routes redirect to `/login` even after a successful login. Only RS256 is accepted; backend HS256 fallback tokens will not verify. |
| `BFF_SHARED_SECRET` | Recommended | `lib/bff.ts`, `lib/refresh.ts`, catch-all route | Sent as `X-BFF-Secret`; must match backend `BFF_SHARED_SECRET`. |
| `NEXT_PUBLIC_APP_URL` | Recommended | `lib/bff.ts` `isAllowedOrigin` | Allowed origin for auth BFF POSTs in addition to `request.nextUrl.origin`. |
| `NEXT_PUBLIC_GOOGLE_CLIENT_ID` | Not used in Step 2 | — | Placeholder for Step 3 Google login; the Google button is disabled. |

Notes for existing Step 1 frontend `.env.local` files:
- The workspace `.env.local` still contains old empty `DEMO_ADMIN_EMAIL`, `DEMO_RECRUITER_EMAIL`, `DEMO_CANDIDATE_EMAIL`, `DEMO_PASSWORD` entries; **none of them are read by the current frontend code**. Demo credentials are configured and seeded on the backend only. `.env.local.example` no longer lists them.
- No `.env` values are committed to documentation or source; `.env` and `.env.local` are local files.

## Acceptance Criteria Status

There is no `.opencode/specs/02-*.md`, so criteria are taken from `docs/step2_plan.md` / `docs/project_plan.md` Step 2 and the requirement document.

| Criterion | Status | Evidence |
|---|---|---|
| Register as Candidate or Recruiter; reject admin; duplicate/weak password/invalid email rejected | Met | `RegisterSerializer`, `register_user`; `TestRegister` 7 tests |
| Email/password login, wrong password and inactive account rejected | Met | `authenticate_user`; `TestLogin` |
| Login throttled at 5/min per email + IP | Met (custom-IP path partially) | `LoginRateThrottle`; `test_login_is_throttled_after_five_attempts`; `X-Forwarded-For` trusted only with matching BFF secret |
| Refresh rotation + blacklist old token; reused token fails; logout blacklists refresh | Met | `refresh_tokens`, `logout_user`, SimpleJWT settings; `TestRefreshAndLogout` |
| RS256 with `JWT_PRIVATE_KEY`/`JWT_PUBLIC_KEY`; HS256 dev fallback; production requires keys | Met | `settings/base.py`, `settings/production.py`; `test_token_contains_role_claims` asserts `RS256` with workspace keys; no test for fallback/production guard |
| JWT claims include role/email/name for proxy use | Met | `AuthTokenSerializer`; tests assert `role` and `email` claim; `name` set in serializer |
| Argon2 password hashing + password validators | Met | `PASSWORD_HASHERS`, `validate_password`; tests exercise weak password and `check_password`; test does not assert Argon2 prefix |
| `/users/me` GET/PATCH for authenticated users; PATCH only names; protected fields rejected | Met | `MeView`, `UserUpdateSerializer`; `TestMe` |
| Demo accounts blocked from profile edit (403) | Partially met | `MeView.patch` + `ensure_not_demo` → 403; other privileged actions (password/role change, deletion, suspension) have no endpoints yet, helper/`IsNotDemo` ready for later steps |
| Seeded demo Admin/Recruiter/Candidate accounts (`is_demo`), idempotent command | Met | `seed_demo_users`; `test_seed_command_is_idempotent` scored by test count; `test_demo_login_each_role` |
| One-click demo login for each role; invalid role rejected; missing seed 404 | Met | `DemoLoginView`; `TestDemoLogin`; UI cards in `LoginForm` |
| Frontend `/login`, `/register` with TanStack Form + Zod, field error mapping, pending disable | Met | `login-form.tsx`, `register-form.tsx`, `validations/auth.ts`; no automated frontend tests |
| Google login button placeholder disabled | Met | Disabled outline button `"Continue with Google (coming in Step 3)"` |
| BFF auth route handlers store tokens in httpOnly cookies; never return tokens | Met | `api/auth/*/route.ts`, `auth-cookies.ts`, `auth.ts`; live checks during implementation |
| `proxy.ts` verifies token and redirects by role; single-flight refresh; auth pages redirect authenticated users | Met | `proxy.ts`, `jwt.ts`, `refresh.ts`; live checks during implementation (candidate → `/admin` redirects to `/dashboard`; admin → `/dashboard` redirects to `/admin`; unauth → `/login?next=...`; authenticated `/login` → `/admin`); no automated frontend tests |
| Protected layouts for `/dashboard`, `/recruiter`, `/admin` with role navigation shell and logout | Met | `(protected)/layout.tsx`, `admin/layout.tsx`, `app-shell.tsx`, placeholder pages + loading skeletons; live 200 checks during implementation |
| Catch-all BFF survives Django outage with envelope; refreshes on 401 | Met by code | `[...path]/route.ts`; no test exercising 401-refresh-retry or outage path |
| "Done when": each role can register/login/demo-login, land on dashboard route, and protected routes redirect correctly | Met | Backend tests + live integration checks during implementation |
| Full Accounts feature set from §6/§10.2 (Google login, verify email, resend verification, forgot/reset/change password) | Not in Step 2 | Only the Step 2 endpoints exist; Google placeholder disabled and unverified login allowed |
| Postman collection / complete Swagger payload docs | Not met | No Postman collection; `@extend_schema` success bodies are `None` |

## Known Gaps and TODOs

### Deviations from the requirement document / plan

1. **No `.opencode/specs/02-*.md`.** The scope was reconstructed from `docs/step2_plan.md` and `docs/project_plan.md`; no user confirmation step for the note scope happened in this pass.
2. **Demo credentials live only on the backend.** Requirement §11 says demo credentials stay in server-only env variables and §18 lists `DEMO_*` on both sides. The implementation keeps `DEMO_*` on the backend (`settings/base.py`, `seed_demo_users`) and exposes a public role-based `POST /auth/demo-login`; frontend `.env.local.example` no longer lists `DEMO_*`, and frontend code never reads them.
3. **Email verification is not enforced.** Registration creates `is_verified=False`, but login/demo/me still work for unverified users. Verify/resend/forgot/reset/change-password endpoints are deferred to a later step. Google login and its button are also deferred (disabled placeholder).
4. **Logout with invalid/already-blacklisted refresh returns 404** (`NotFound`) rather than 400/401. The BFF logout still clears cookies.
5. **Demo restriction coverage is partial.** Only `PATCH /users/me` checks demo status. The requirement's other restrictions (change password/role, delete, suspend) have no endpoints yet; `IsNotDemo` is defined but unused.
6. **Zod password validation is looser than Django's.** `registerSchema` checks min 8 and not entirely numeric; Django additionally applies common-password and user-similarity validators. Server field errors are mapped, so the user still sees the message after submit.
7. **`/attempt` is guarded by proxy as candidate-only but no `/attempt` page exists yet.** Also `LoginForm.resolveTarget` will not honour `next=/attempt/...` because it only accepts paths under the user's role home; the user lands on `/dashboard` instead.
8. **`(public)` route group and the remaining auth pages** (`/verify-email`, `/forgot-password`, `/reset-password`) do not exist yet; `/login` and `/register` are in `(auth)`.
9. **`UPDATE_LAST_LOGIN=True` is ineffective** for these endpoints: `issue_tokens_for_user` calls `AuthTokenSerializer.get_token(user)` directly and never calls the serializer's `validate()`, which is where SimpleJWT updates `last_login`.

### Environment / operational caveats

10. **RS256 keys are mandatory in practice for the full frontend flow even in development.** Backend falls back to HS256 when keys are empty, but `verifyAccessToken` only imports an RS256 public key; missing or mismatched `JWT_PUBLIC_KEY` makes every protected route redirect to `/login`. `.env.example` leaves the keys blank, so a fresh copy must have keys generated and copied to both sides.
11. **Local Redis vs LocMem.** `.env.example` sets `REDIS_URL=redis://localhost:6379/0`; without Redis running, cache-backed throttles would error. The workspace `.env` blanks `REDIS_URL` (base falls back to `LocMemCache`) and sets `CELERY_TASK_ALWAYS_EAGER=True`.
12. **`secure` cookie flag is tied to `NODE_ENV === "production"`.** A local `next start` over plain HTTP is a production build and sets `Secure` cookies, which plain-HTTP clients/browsers may refuse; use `npm run dev` locally or serve over HTTPS.
13. **Cookie lifetime:** access cookie max-age 15 min, refresh cookie 7 days; JWT lifetimes are also 15 min / 7 days. If the browser's access cookie expires before proxy runs, refresh cookie is used; if both expire or refresh is blacklisted, cookies are cleared and the user is sent to `/login?next=...`.

### Security / robustness notes

14. **Inconsistent forwarded-IP trust.** `get_client_ip` used by login/refresh/demo throttles requires a matching `X-BFF-Secret` to trust `X-Forwarded-For`, but `RegisterRateThrottle` (subclass of `AnonRateThrottle`) and DRF's default `AnonRateThrottle`/`UserRateThrottle` use DRF's `get_ident()`, which trusts `X-Forwarded-For` without checking the secret. If Django is reachable directly (as on Render), a direct caller can spoof `X-Forwarded-For` to evade those IP-keyed throttles. The dedicated Next auth BFF routes also do **not** forward `X-Forwarded-For` (`forwardForwardedFor` is unused), so browser traffic via Next appears to Django as the Next server IP for register/demo/refresh throttles; login still separates by email+IP.
15. **Catch-all forwards client-provided `X-Forwarded-For`.** It attaches the BFF shared secret and copies any incoming `X-Forwarded-For`, so a client with access to the catch-all can influence Django's perceived IP for endpoints behind the catch-all. Dedicated `/api/auth/*` routes (where the custom throttles live) do not forward it.
16. **Refresh single-flight is in-process only.** `src/lib/refresh.ts` uses a module-level `Map`; multiple server processes/serverless instances can still race with the same old refresh token, and the loser gets 401 because SimpleJWT blacklisted it after the winner rotated it.
17. **Refresh failures collapse to `null`.** `refreshTokensSingleFlight` treats any non-2xx (including 429 throttle and 5xx) or non-JSON response as `null`. The proxy then clears cookies and redirects to `/login`, and `/api/auth/refresh` returns 401 `"Session expired. Please log in again."` even for transient backend errors. A transient Redis/network hiccup could log users out.
18. **Proxy does not check the JWT `token_type` claim.** `verifyAccessToken` only checks signature, expiry and that `user_id`/`role`/`email` are strings. A refresh token placed in the access cookie would pass `jwtVerify` (it is signed with the same key and carries the same claims), though backend `JWTAuthentication` still rejects it as an access token on API calls. The cookie is httpOnly so this requires a server-side/cookie-injection scenario, but checking `token_type === "access"` would harden the proxy.
19. **BFF catch-all has no origin check.** CSRF/origin defence (`isAllowedOrigin`) exists on the five `/api/auth/*` handlers and relies on missing-Origin being allowed for curl/Postman; the catch-all route forwards any method/body to Django without an origin check and is protected only by the `SameSite=Lax` httpOnly cookies.
20. **Logout with expired access token does not blacklist the refresh token server-side.** The BFF calls Django `/auth/logout` only with the current access cookie; if Django returns 401, the BFF ignores it and clears cookies, leaving the refresh token usable until its 7-day expiry if it was copied elsewhere.
21. **Logout does not verify refresh-token ownership.** `logout_user(refresh)` blacklists any valid refresh token supplied by an authenticated user; it does not compare the token's `user_id` with `request.user.id`.
22. **Email normalization edge case.** Registration and seeding store lowercase emails, but accounts created through Django admin or `User.objects.create_user` with an uppercase local part keep mixed case (Django `normalize_email` lowercases only the domain). `authenticate_user` lowercases the submitted login email and Django's default backend does an exact username lookup, so such accounts may fail to log in. Login lookup in `authenticate_user` could use an `iexact` lookup / custom backend.
23. **Unknown PATCH fields are silently ignored.** `UserUpdateSerializer` rejects the explicit protected list, but fields not in the serializer (e.g. `id`, `date_joined`) are ignored with 200 rather than 400.
24. **Demo login is public and passwordless by design.** It relies on the demo accounts existing and `is_demo=True`; anyone can obtain an Admin demo session, which is why demo accounts must never be given destructive privileges beyond the blocked profile edit. Admin demo user has `is_staff`/`is_superuser=True` in the seed command, so its demo session can call any DRF permission and access Django admin if enabled — future mutation endpoints must enforce demo restrictions (not just `PATCH /users/me`).
25. **`IsNotDemo` is unused.** Future views must attach it or call `ensure_not_demo` consistently.
26. **Auth views' OpenAPI response schemas are empty.** `@extend_schema(request=..., responses={200: None})` / `{201: None}` documents request bodies but not success envelope shapes; `drf-spectacular --validate` passes.

### Test coverage gaps

27. No frontend automated tests exist (no test runner in `package.json`): login/register forms, BFF routes, catch-all refresh retry, proxy role/refresh logic, and shell are unverified by tests. They were checked with manual live requests during implementation.
28. Backend tests cover register/login/refresh/logout/me/demo/seed but do not cover: throttle scopes for register/refresh/demo_login, `get_client_ip` forwarded-IP trust with/without BFF secret, RS256 production guard / HS256 fallback, inactive user refresh, demo account restrictions on future endpoints, or missing demo seed per role (test `test_demo_login_missing_seed` does exist and asserts 404, but does not assert the message).
29. No Postman collection exists; no Newman/API collection tests.

## Testing

All commands below were executed against the current working tree while writing this note. The live integration checks were executed earlier in the implementation session and are reported as such; they were not re-run for this note.

### Backend

| Command | Result |
|---|---|
| `.\venv\Scripts\python.exe -m pytest devscore_backend -o addopts="" -q --disable-warnings` | `29 passed in 5.40s` (2 health, 2 model, 25 auth tests) |
| `.\venv\Scripts\ruff.exe check devscore_backend` | `All checks passed!` |
| `cd devscore_backend; ..\venv\Scripts\mypy.exe apps devscore_backend --config-file pyproject.toml` | `Success: no issues found in 39 source files` |
| `.\venv\Scripts\python.exe devscore_backend\manage.py check` | `System check identified no issues (0 silenced).` |
| `.\venv\Scripts\python.exe devscore_backend\manage.py makemigrations --check --dry-run` | `No changes detected` |

Black-box checks made with DRF `APIClient` in a Python process against the current settings also confirmed the exact error envelopes quoted in the Postman section (login 401, empty 400, invalid role 400, invalid refresh 401, logout no-auth 401/400/404, `/users/me` no-auth and bad-token 401, demo PATCH 403, protected PATCH 400, and sixth login attempt 429 with `"Too many requests. Try again in 60 seconds."`).

Configuration check: current settings resolve `SIMPLE_JWT["ALGORITHM"] = "RS256"`, both JWT keys present in `.env`, `BFF_SHARED_SECRET` set, first password hasher `Argon2PasswordHasher`, cache backend `LocMemCache` (since `REDIS_URL` is blank locally), and demo password resolves to the default value in `base.py` (value not documented).

### Frontend

| Command | Result |
|---|---|
| `npm run typecheck` (`tsc --noEmit`) | Exit code 0, no errors |
| `npm run lint` (`eslint`) | Exit code 0, no output |
| `npm run build` (`next build`) | Compiled successfully; generated routes `/` (static), `/_not-found`, `/admin`, `/api/[...path]`, `/api/auth/demo-login`, `/api/auth/login`, `/api/auth/logout`, `/api/auth/refresh`, `/api/auth/register`, `/dashboard`, `/login`, `/recruiter`; `ƒ Proxy (Middleware)` present; 14 static pages generated |

### Live integration checks (run during implementation, not re-run while writing this note)

Started Django `manage.py runserver 127.0.0.1:8000 --noreload` and Next `next dev -p 3000` together and used `curl` cookie jars against `http://127.0.0.1:3000`:

| Check | Observed |
|---|---|
| `POST /api/auth/demo-login {"role":"candidate"}` | 200 envelope with `candidate@demo.devscore.test`, `is_demo: true`; cookies set |
| `GET /api/users/me` with candidate cookies | 200 envelope matching user |
| `GET /dashboard` with candidate cookies | 200 |
| `GET /admin` with candidate cookies | 307 → `/dashboard` |
| `GET /dashboard` without cookies | 307 → `/login?next=%2Fdashboard` |
| `POST /api/auth/demo-login {"role":"admin"}` + `GET /admin` | 200 |
| `GET /dashboard` with admin cookies | 307 → `/admin` |
| `GET /login` with admin cookies | 307 → `/admin` |
| `POST /api/auth/logout` with admin cookies | 200 `{"success":true,"message":"Logged out successfully.","data":{}}` |
| `GET /admin` after logout | 307 → `/login?next=%2Fadmin` |
| Register new recruiter via `/api/auth/register` | 201 envelope with `user.role: "recruiter"`, cookies set |
| `GET /recruiter` with recruiter cookies; `/api/users/me` | 200; user matches |
| `POST /api/auth/refresh` with cookies | 200 `{"success":true,"message":"Token refreshed.","data":{}}` |
| Login via `/api/auth/login`; wrong password via `/api/auth/login` | 200 user envelope; 401 status |
| `POST /api/auth/login` with `Origin: http://evil.example` | 403 |

Both processes were stopped afterwards.

### Tests that are missing

- Any automated frontend test (forms, BFF route handlers, proxy role/redirect/refresh, logout button, shell).
- Backend tests for non-login throttle scopes, trusted-proxy IP handling, HS256 fallback/production key guard, inactive-user refresh rejection, Argon2 hash format assertion, and future demo-restriction endpoints.
- A Postman collection matching §10.1 / §19.
