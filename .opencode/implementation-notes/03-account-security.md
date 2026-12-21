# Step 3 — Account Security & Google Login (`03-account-security`)

> Status: implemented.
> References: `developer-assessment-platform-requirement.md` (§6, §7, §10.2, §12, §13), `docs/project_plan.md`, `docs/step3_plan.md`.

## What changed

### Backend (`devscore_backend/`)

- **Account action tokens**
  - Added `AccountActionToken` (`user`, `purpose` = `email_verification` | `password_reset`, unique indexed SHA-256 `token_hash`, indexed `expires_at`, nullable `used_at`, `created_at`).
  - Raw tokens are generated with `secrets.token_urlsafe(32)`, returned only for email delivery and never stored or logged.
  - Issuing a token invalidates earlier unused tokens for the same user/purpose.
  - Consumption runs inside `transaction.atomic()` with `select_for_update()` and locks/consumes the token once.
  - Settings: `EMAIL_VERIFICATION_TTL` (24h default, `EMAIL_VERIFICATION_TTL_HOURS`) and `PASSWORD_RESET_TTL` (30m default, `PASSWORD_RESET_TTL_MINUTES`).
  - Added migration `accounts/0002_accountactiontoken.py` and Django admin registration.
- **Email normalization and lookup**
  - Added `normalize_email_address()` and canonicalization in `UserManager`; `get_by_natural_key()` and account lookup are case-insensitive.
- **Authentication enforcement**
  - Added `VerifiedJWTAuthentication` and made it DRF's default authentication class; legacy access tokens for unverified accounts are rejected.
  - Login blocks inactive and unverified accounts; refresh rejects inactive/unverified users.
  - Added helper to blacklist all outstanding refresh tokens for a user.
  - Logout verifies the refresh token belongs to the authenticated user before blacklisting.
- **Transactional email**
  - Added `apps/core/emails.py` (`send_transactional_email`, `schedule_transactional_email`) and `apps/core/tasks.py` Celery task with bounded retries.
  - Delivery is scheduled via `transaction.on_commit()`.
  - Added HTML + plain-text templates under `templates/emails/account/`: `verify_email` and `password_reset`, linking to `${FRONTEND_URL}/verify-email?token=...` and `${FRONTEND_URL}/reset-password?token=...`.
  - Development defaults to the console email backend and honors an explicit `EMAIL_BACKEND` override; `ANYMAIL` uses the Resend API key from shared settings so local Resend delivery works when selected. Production uses Anymail/Resend and requires `RESEND_API_KEY`.
- **Endpoints** (all under `/api/v1/`, no trailing slash):
  - `POST /auth/register` — creates an unverified account, sends a verification email, returns `201 { user, verification_required: true }` without JWTs.
  - `POST /auth/verify-email` — `{ token }`, verifies and returns `{ user }`; no auto-login.
  - `POST /auth/resend-verification` — generic `200` for unknown/verified/demo/inactive addresses; sends a fresh link for eligible unverified non-demo accounts.
  - `POST /auth/forgot-password` — generic `200`; sends a reset link for active non-demo accounts, including Google-only accounts.
  - `POST /auth/reset-password` — `{ token, password, password_confirm }`; validates password, consumes token, updates password, marks verified, revokes all refresh tokens.
  - `POST /auth/change-password` — authenticated; rejects demo accounts, validates current/new password, revokes all refresh tokens and returns a fresh token pair.
  - `POST /auth/google` — verifies the Google ID token server-side against `GOOGLE_CLIENT_ID`.
- **Google account resolution**
  - Adapter in `apps/accounts/google.py` wraps `google.oauth2.id_token.verify_oauth2_token` (checks signature, issuer, expiry, audience, `sub`, `email`, `email_verified`).
  - Resolves by `google_id`, then case-insensitive email (links `google_id`, marks verified, never changes role, conflicts with a different Google account return `409`), then creates a verified user.
  - New users require `role` in `candidate | recruiter`; missing role returns `400` field `role`; admin role is rejected. Demo accounts are blocked; inactive accounts return `403`.
  - Invalid credentials return `401`; unconfigured `GOOGLE_CLIENT_ID` returns `503`.
- **Throttling**
  - Added throttles for forgot-password and resend-verification (email + client IP), password reset/verify-email/Google login (IP), and change-password (authenticated user or IP).
  - `X-Forwarded-For` is trusted only when `X-BFF-Secret` matches.
- **Exception envelope**
  - Error handler now prefers an explicit `detail` message over the generic status message, so unverified-login and permission errors stay actionable.
- **Dependencies**
  - Added `google-auth>=2.40,<3` and `requests>=2.32,<3`.
  - Documented Google/email/TTL variables in `.env.example`.

### Frontend (`devscore_frontend/`)

- **Types and validation**
  - `User` includes `has_password`; added `RegisterResponse` and `RefreshResponse` types.
  - Added Zod schemas for email-only, forgot-password, reset-password and change-password flows.
- **Shared helpers**
  - `src/lib/errors.ts`: `ApiError`, `mapApiErrors`, `firstValidationError`, `isEmailUnverifiedError`.
  - `src/lib/auth-route.ts`: role-safe post-auth path resolution.
  - `callDjangoAuth` now accepts the incoming `NextRequest` and forwards `X-Forwarded-For` with `X-BFF-Secret`.
- **BFF route handlers** (origin checks + JSON validation, forwarding Django envelopes):
  - `/api/auth/verify-email`, `/api/auth/resend-verification`, `/api/auth/forgot-password`, `/api/auth/reset-password`, `/api/auth/change-password`, `/api/auth/google`.
  - Google login and change-password set rotated httpOnly cookies; tokens never reach browser JS.
  - Change-password refreshes once on upstream `401` and retries.
  - Reset-password clears auth cookies on success.
  - Register no longer sets cookies.
  - Logout handles expired/missing access tokens by refreshing once before blacklisting the refresh token; cookies are always cleared.
- **Pages and components**
  - `/verify-email` — explicit “Verify email” button (no auto-consume), success state links to `/login?verified=1`, invalid/missing state offers resend by email, `?sent=1` confirmation state.
  - `/forgot-password` — email form with a generic success state.
  - `/reset-password` — password/confirm form; success redirects to `/login?reset=1`; invalid/expired link offers requesting a new one.
  - `/account/security` — shared authenticated change-password form with guidance for demo accounts and Google-only accounts without a usable password.
  - `/login` — Google button, Forgot password link, unverified-account resend action, verified/reset banners.
  - `/register` — redirects to `/verify-email?email=...&sent=1`; Google sign-up uses the currently selected Candidate/Recruiter role.
  - Google Identity Services button: loads the official client script; on a `role` field error for a new Google account, shows an accessible inline Candidate/Recruiter chooser and resubmits the same credential. Shows a disabled explanatory state when `NEXT_PUBLIC_GOOGLE_CLIENT_ID` is absent.
  - `AppShell` now includes a Security link for every role.
- **Route protection**
  - `proxy.ts` protects `/account` for any authenticated role and adds `Referrer-Policy: no-referrer` and `Cache-Control: no-store` headers to `/verify-email` and `/reset-password`.
  - Pages use noindex metadata where appropriate.

## Verification

- `.\venv\Scripts\python.exe devscore_backend\manage.py check` — passed.
- `.\venv\Scripts\ruff.exe check devscore_backend` — passed.
- `.\venv\Scripts\python.exe -m pytest devscore_backend` — 67 passed.
- `cd devscore_backend; ..\venv\Scripts\mypy.exe apps devscore_backend --config-file pyproject.toml` — passed.
- `.\venv\Scripts\python.exe devscore_backend\manage.py spectacular --file schema.yml --validate` — 0 errors (one enum naming warning for `role`, same as existing schema).
- `npm run lint` — passed.
- `npm run typecheck` — passed.
- `npm run build` — passed (routes include `/account/security`, `/forgot-password`, `/reset-password`, `/verify-email` and the new auth BFF handlers).

## Notes / follow-ups

- Manual email flows require a local backend with the console email backend (development default) or Resend configured via `EMAIL_BACKEND=anymail.backends.resend.EmailBackend`, `RESEND_API_KEY` / `DEFAULT_FROM_EMAIL`.
- Live Google sign-in requires matching `GOOGLE_CLIENT_ID` in the backend and `NEXT_PUBLIC_GOOGLE_CLIENT_ID` in the frontend plus authorized JavaScript origins in Google Cloud Console.
- `DJANGO_SETTINGS_MODULE` default remains development; production continues to use Anymail/Resend.
