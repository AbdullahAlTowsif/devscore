# Step 3 — Account Security & Google Login: Review and Implementation Plan

> Status: proposed, not implemented.
> Sources: `developer-assessment-platform-requirement.md` (§4, §5, §8, §9, §10.2, §11, §12, §13, §14, §16, §18, §19), `docs/project_plan.md` (Step 3), and a static review of the current `devscore_backend/` and `devscore_frontend/` code.
> Scope: email verification and resend, forgot/reset/change password, Google ID-token login, transactional email templates, and the required frontend flows.

---

## Part 1 — Project Review

### What is already solid

- **Backend foundation:** split settings, custom `accounts.User`, standard response/error envelopes, pagination, throttles, health endpoint, Celery/Redis wiring, Swagger and Argon2 password hashing are coherent.
- **Step 2 authentication:** register/login/logout, demo login, refresh rotation/blacklisting, `GET/PATCH /users/me`, RS256 JWTs and role claims are implemented with tests.
- **Frontend foundation:** Next.js BFF routes keep JWTs only in httpOnly cookies, `proxy.ts` verifies tokens and enforces role routes, single-flight refresh exists, and protected layouts/shells cover candidate, recruiter and admin areas.
- **Code organization** follows the requirement’s app/feature structure well enough to extend without restructuring.

### Gaps and defects Step 3 should fix

| Priority | Finding | Impact |
|---|---|---|
| High | `is_verified` exists on `User` but is not enforced by login, refresh, JWT authentication or registration. Registration currently issues tokens immediately. | Email verification would have no security effect. |
| High | No verification/reset token model, no email templates or transactional email service. `django-anymail` is installed, but unused outside the production backend setting. | Required account-security flows cannot work. |
| High | Google login is only a disabled frontend placeholder. `GOOGLE_CLIENT_ID` is not read by Django, and `google-auth` is not a dependency. | Google login is not implemented. |
| High | Client IP propagation is incomplete: `forwardForwardedFor` exists but is unused, and `callDjangoAuth` cannot receive the incoming request. | Per-email-and-IP rate limits may all resolve to the BFF server IP in production. |
| High | Logout only calls Django when both cookies exist. With an expired access token, the BFF clears cookies without blacklisting the refresh token. Django also does not verify that the refresh token belongs to the authenticated user. | A logged-out refresh token can remain usable for up to seven days. |
| Medium | Email normalization happens at registration/seed entry points, not in the user manager/authentication lookup. | Mixed-case or admin-created accounts can fail login or Google account linking. |
| Medium | There is no mechanism to revoke existing refresh sessions after password reset/change. | A stolen session remains valid after the owner changes the password. |
| Medium | Password-change UI has no home yet; Step 4 profile pages do not exist. | Needs a deliberate shared route/component now. |
| Low/deferred | `project_plan.md` still says Step 2 is “next”, frontend README is still boilerplate, Swagger auth success responses use `None`, and `User` lacks the requirement’s eventual soft-delete field. | Documentation/Step 13 concerns, not Step 3 blockers. |

---

## Part 2 — Recommended Step 3 Decisions

1. **Registration no longer logs the user in.** It creates an unverified account, sends a verification email and returns `201` with the user plus `verification_required: true`. No JWTs are issued until verification. This changes Step 2’s auto-login behavior but makes verification meaningful.
2. **Verification succeeds only on an explicit button click**, not automatically when opening the email link. This prevents email scanners from consuming one-time tokens.
3. **Forgot-password and resend-verification always return a generic success response**, including for unknown, already-verified or demo addresses, to prevent account enumeration.
4. **Google-authenticated users are verified immediately** because Google has verified the email. New Google users must choose Candidate or Recruiter; existing users keep their current role.
5. **Use a shared `/account/security` page** for change-password across all roles. In Step 4, the same form can also be embedded in the candidate/recruiter profile pages.
6. **Revoke all refresh sessions after password reset or change.** Password change issues a fresh token pair so the current browser stays logged in.

> **Decision to confirm:** registration will stop auto-logging in users and will require email verification before login. This is the cleanest security model, but it intentionally changes the Step 2 register response.

---

## Part 3 — Backend Implementation Plan

### 1. Dependencies and settings

- Add `google-auth` and its `requests` transport dependency to `requirements.txt`.
- In `settings/base.py`:
  - Read `GOOGLE_CLIENT_ID`.
  - Add token lifetimes, e.g. verification `24h`, password reset `30m` (configurable).
  - Add throttle scopes for password reset, verification/resend and Google login.
  - Switch DRF’s default authentication class to a verified-user JWT class.
  - Keep email backend selection as-is: console in development, Anymail/Resend in production.
- Ensure `production.py` validates `GOOGLE_CLIENT_ID` only when Google login is expected, or fails clearly at request time if unset.
- Document `GOOGLE_CLIENT_ID`, `DEFAULT_FROM_EMAIL`, `RESEND_API_KEY`, `FRONTEND_URL` and token TTL variables in `.env.example`.

### 2. Token model and account helpers

Add `AccountActionToken` in `apps/accounts/models.py` plus migration:

- `user` FK
- `purpose`: `email_verification` or `password_reset`
- `token_hash` unique, indexed
- `expires_at`, indexed
- `used_at`, nullable
- `created_at`

Rules:

- Generate raw tokens with `secrets.token_urlsafe(32)`; store only a SHA-256 digest.
- Verification tokens expire after 24 hours; reset tokens after 30 minutes.
- Creating a new token for the same user/purpose invalidates previous unused tokens.
- Consume tokens inside `transaction.atomic()` with `select_for_update`.
- Verification consumption is safe if two requests arrive together; reset consumption succeeds exactly once.

Also add:

- `apps/accounts/authentication.py`: `VerifiedJWTAuthentication`, rejecting inactive or unverified users.
- Email canonicalization in `UserManager`/lookup: trim and lowercase addresses consistently, with case-insensitive lookup for Google linking.
- A helper to blacklist all outstanding refresh tokens for a user.
- `has_password` as a read-only `UserSerializer` field, so Google-only users can be told to use “forgot password” to set one.

### 3. Email delivery

Create a small reusable email layer, likely under `apps/core`:

- `send_transactional_email(...)` wrapper using Django’s email API so the configured backend can be console, locmem in tests, or Anymail/Resend in production.
- Queue delivery on `transaction.on_commit`, preferably through a Celery task with bounded retries. Development can remain eager; tests can use locmem.
- Add HTML and plain-text templates under `devscore_backend/templates/emails/account/`:
  - `verify_email.html/.txt`
  - `password_reset.html/.txt`
- Links point to:
  - `${FRONTEND_URL}/verify-email?token=...`
  - `${FRONTEND_URL}/reset-password?token=...`
- Never put raw tokens in logs or database fields.

### 4. Endpoints and behavior

Add to `apps/accounts/urls.py`; all under `/api/v1/` with no trailing slash.

| Method | Endpoint | Access | Contract / behavior |
|---|---|---|---|
| POST | `/auth/register` | Public | Create unverified user, send verification email, return `201 { user, verification_required: true }`; no tokens |
| POST | `/auth/login` | Public | Existing behavior, but unverified accounts get `403` with an actionable “verify your email” error |
| POST | `/auth/verify-email` | Public | Body `{ token }`; verify, mark user verified, invalidate other verification tokens, return `{ user }`; no auto-login |
| POST | `/auth/resend-verification` | Public | Body `{ email }`; generic `200`; for an unverified non-demo user, replace token and send email; throttled per email + IP |
| POST | `/auth/forgot-password` | Public | Body `{ email }`; generic `200`; for an active non-demo user, replace reset token and send email; throttled per email + IP |
| POST | `/auth/reset-password` | Public | Body `{ token, password, password_confirm }`; validate password, consume token, set password, mark verified, revoke all refresh tokens; no login |
| POST | `/auth/change-password` | Authenticated | Body `{ current_password, new_password, new_password_confirm }`; reject demo accounts, verify current password, validate new password, revoke all refresh tokens, issue a fresh token pair |
| POST | `/auth/google` | Public | Body `{ id_token, role? }`; verify Google token, resolve/link/create user, issue JWTs; throttled per IP |

Additional details:

- **Login enforcement:** unverified users cannot obtain new access or refresh tokens. `VerifiedJWTAuthentication` also rejects existing unverified access tokens immediately.
- **Refresh enforcement:** refresh rejects inactive or unverified users.
- **Reset/change validation:** run Django password validators against the actual user; reject reuse of the current password; map errors to `password` / `new_password` / `password_confirm`.
- **Forgot/reset privacy:** expired, used or unknown tokens all return the same `400` field error: the link is invalid or expired.
- **Demo accounts:** blocked from change-password and never sent reset/verification emails. Google login refuses demo accounts.
- **Session revocation:** password reset and change blacklist every outstanding refresh token. Password change creates its new pair after blacklisting.
- **Swagger:** define concrete request/response serializers for the new endpoints instead of `responses={200: None}`.

### 5. Google verification and account resolution

Implement a small adapter around `google.oauth2.id_token.verify_oauth2_token` so tests can mock the Google boundary:

1. Verify signature, issuer, expiry and audience against `GOOGLE_CLIENT_ID`.
2. Require a non-empty `sub`, `email` and `email_verified === true`.
3. Resolve accounts in this order:
   - Existing user by `google_id`.
   - Existing user by case-insensitive email:
     - Link `google_id` if empty.
     - Mark verified because Google verified the address.
     - If already linked to a different Google `sub`, return `409`.
     - If inactive, return `403`.
     - Never change the existing role.
   - New user:
     - Require `role` in `candidate | recruiter`; reject `admin`.
     - Return `400` with field `role` when role is missing, so the frontend can prompt.
     - Create verified, active, non-demo user with `google_id`, names from the token and an unusable password.
4. Wrap account resolution in a transaction and handle uniqueness races cleanly.
5. Return invalid/expired/unverified Google credentials as `401`; missing server configuration as `503`.

### 6. Throttling and logout fixes

- Extend `callDjangoAuth` on the frontend to accept the incoming request and forward the client IP via `X-Forwarded-For` with `X-BFF-Secret`.
- Add throttles keyed by submitted email + client IP for login, forgot-password, resend-verification and reset; add an IP throttle for Google login.
- Fix logout:
  - BFF: if a refresh cookie exists but the access token is missing or expired, refresh once, then call Django logout with the new pair.
  - Backend: verify the refresh token belongs to `request.user` before blacklisting.
  - Cookies are still cleared regardless of upstream logout success.

---

## Part 4 — Frontend Implementation Plan

### 1. BFF routes and auth plumbing

Add dedicated Next route handlers, all with origin checks and JSON validation:

- `/api/auth/verify-email`
- `/api/auth/resend-verification`
- `/api/auth/forgot-password`
- `/api/auth/reset-password`
- `/api/auth/change-password`
- `/api/auth/google`

Behavior:

- Forward Django’s success/error envelope and status.
- Google and change-password success set rotated httpOnly cookies; tokens never reach browser JS.
- Change-password uses an authenticated helper that refreshes once on upstream `401` and retries.
- Register no longer sets cookies.
- Extract shared API-error-to-field mapping so forms stop duplicating it.

### 2. Pages and components

- **`/login`**
  - Replace the disabled Google placeholder with the real Google button.
  - Add “Forgot password?” link.
  - On unverified login error, show a resend-verification action.
  - Show banners for `?verified=1` and `?reset=1`.
- **`/register`**
  - On success, redirect to `/verify-email?email=...&sent=1`.
  - Add Google sign-up using the currently selected role.
- **`/verify-email`**
  - Public page with explicit “Verify email” button when `token` is present.
  - Success state links to login.
  - Invalid/expired state offers resend by email.
  - `?sent=1` state confirms an email was sent.
- **`/forgot-password`**
  - Email form, generic success message, link back to login.
- **`/reset-password`**
  - Password/confirm form; success redirects to `/login?reset=1`.
  - Missing/invalid token shows a clear link to request a new one.
- **`/account/security`**
  - Shared authenticated `ChangePasswordForm`.
  - Shows guidance for demo accounts and Google-only accounts without usable passwords.
  - Add a Security link in `AppShell` for every role.
- **Google button**
  - Use Google Identity Services via the official client script; no access token handling in the browser beyond receiving the ID-token credential.
  - Pass the credential to `/api/auth/google`.
  - If the backend responds with a `role` field error, show an accessible inline role chooser (Candidate/Recruiter) and resubmit the same credential.
  - Hide/disable with an explanatory state when `NEXT_PUBLIC_GOOGLE_CLIENT_ID` is absent.

### 3. Route protection and token-page hardening

- Add `/account` as an authenticated-any-role area in `src/proxy.ts` and its matcher.
- Leave `/verify-email`, `/forgot-password` and `/reset-password` public.
- Add `Referrer-Policy: no-referrer` and `Cache-Control: no-store` for verification/reset routes.

### 4. Frontend types and validation

- Extend the frontend `User` type with `has_password` if added to `UserSerializer`.
- Add Zod schemas for forgot password, reset password and change password, matching backend rules as closely as practical.
- Add shared form error mapping helpers instead of duplicating `ApiError.errors` handling.

---

## Part 5 — Tests and Verification

### Backend tests to add

- Verification/reset token hashing, expiry, one-time use, invalidation on resend and atomic double-submit.
- Register no longer returns tokens; verification email queued with the expected link.
- Unverified login blocked; verify then login succeeds; old/expired/reused token fails.
- Forgot/resend generic responses for unknown, verified and demo addresses; throttling.
- Reset success changes password, marks verified, revokes refresh tokens and invalidates sibling tokens; weak/mismatched/reused tokens fail.
- Change password requires authentication, rejects demo, validates current/new password, revokes old sessions and returns usable new tokens.
- Google cases: valid new candidate/recruiter, missing role, admin role rejected, existing by `google_id`, existing by email linking, mismatched Google account conflict, inactive/demo blocked, invalid credential, role never mutated.
- Logout rejects a refresh token belonging to another user.
- Verified JWT authentication rejects legacy unverified access tokens.
- Update existing Step 2 tests for the changed register contract.

### Verification commands and manual flows

- Backend: migrations/check, pytest, Ruff, mypy and Spectacular schema validation.
- Frontend: lint, typecheck and production build.
- Manual flows:
  - register → console email → verify → login;
  - forgot → reset → old session rejected;
  - change password;
  - demo account restrictions;
  - Google new-user role prompt and existing-user login with a configured test client ID.

---

## Part 6 — Suggested Implementation Order

1. Token model, authentication enforcement and email infrastructure.
2. Verification/password endpoints and tests.
3. Google backend verification and tests.
4. BFF routes, proxy/logout/IP fixes and form-error helpers.
5. Frontend pages, Google button and security page.
6. Full verification and documentation updates.

---

## Part 7 — Acceptance Criteria

- [ ] Registering creates an unverified account, sends a verification email and does not issue JWTs.
- [ ] Unverified users cannot log in through password, refresh a session, or use legacy unverified access tokens.
- [ ] Verification and reset tokens are random, hashed at rest, expiring and single-use.
- [ ] Resend verification and forgot password return generic responses and are throttled per email + IP.
- [ ] Password reset changes the password, verifies the email and revokes existing refresh sessions.
- [ ] Change password requires the current password, rejects demo accounts, revokes old sessions and keeps the current browser logged in with a fresh pair.
- [ ] Google ID tokens are verified server-side against `GOOGLE_CLIENT_ID`; new users choose Candidate/Recruiter; existing users are linked safely and never have their role changed.
- [ ] Demo accounts cannot change passwords or reset accounts through email.
- [ ] Logout with an expired access token still blacklists the refresh token when possible, and refresh tokens are bound to the authenticated user.
- [ ] Emails use the console backend locally, locmem in tests and Anymail/Resend in production.
- [ ] Verification/reset pages do not auto-consume tokens on page load and are marked no-referrer/no-store.
- [ ] All backend checks/tests and frontend lint/typecheck/build pass.
- [ ] `docs/project_plan.md` and implementation notes are updated after implementation.
