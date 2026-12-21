# Step 4 — Profiles & Uploads (`04-profiles-uploads`)

> Status: implemented.
> References: `developer-assessment-platform-requirement.md` (§6, §7, §8, §10.2, §13, §14), `docs/project_plan.md`, `docs/step4_plan.md`.

## Summary

Candidate and company profiles, intent-based Cloudinary uploads with server-side verification, private signed resume delivery, account name updates and the matching Next.js profile pages are implemented end to end. Demo accounts remain read-only, unsafe requests through the catch-all BFF route are origin-checked, and profile mutations cannot change protected fields (roles, credits, company status/owner, public IDs).

## Scope Documented

### Backend (`devscore_backend/`)

- **Models and migrations**
  - `CandidateProfile` in `apps/accounts/models.py` — one-to-one `user`, `headline` (160), `bio` (2000), `skills` / `experience` / `links` JSON fields, `avatar_public_id`, `resume_public_id`, `resume_filename`, `resume_bytes`, `resume_uploaded_at`. Migration: `accounts/0003_candidateprofile.py`.
  - `Company` in new `apps/companies/models.py` — one-to-one `owner`, profile fields, `logo_public_id`, `credit_balance` default `3` with non-negative `CheckConstraint`, `status` (`active` / `suspended`), inherited soft delete. Migration: `companies/0001_initial.py`.
  - `UploadIntent` in `apps/core/models.py` — `user`, `purpose` (`candidate_avatar`, `candidate_resume`, `company_logo`), unique `public_id`, `resource_type` (`image` / `raw`), `delivery_type` (`upload` / `authenticated`), allowed formats, max bytes, original filename, `expires_at`, `consumed_at`, index on `(user, purpose, consumed_at)`. Migration: `core/migrations/0001_initial.py`.
  - Admin registration for `CandidateProfile`, `Company` and `UploadIntent`; `apps.companies` added to `LOCAL_APPS` and URL include.
- **Cloudinary adapter and upload helpers**
  - `apps/core/integrations/cloudinary.py` is the only module using the Cloudinary SDK: parses `CLOUDINARY_URL` into explicit credentials (URL-decoded), raises `CloudinaryNotConfigured` (`503`) or `CloudinaryServiceError` (`502`), signs upload params without exposing the API secret, verifies assets through the Admin API, builds public CDN image URLs, builds short-lived private signed resume URLs and performs best-effort asset destruction.
  - `apps/core/uploads.py` holds policies and workflow helpers: image types JPG/JPEG/PNG/WebP up to 2 MB as public `image/upload`; resume PDF up to 5 MB as `raw`/`authenticated`; declaration validation (extension, declared MIME, size, filename sanitization), server-generated `devscore/<purpose>/<user>/<nonce>` IDs, intent creation, pre-verification owner/purpose/expiry checks, metadata checks (public ID, resource/delivery type, format, actual bytes, creation timestamp), transactional lock/consume and post-commit cleanup.
  - `apps/core/services.py` creates the signature payload; `POST /uploads/signature` returns `upload_id`, `upload_url`, public `fields` and `expires_at` with `Cache-Control: no-store`.
- **Account/profile lifecycle**
  - Registration and new Google signups create the matching `CandidateProfile` or `Company` (3 credits) inside the same transaction (`apps/accounts/services.py`).
  - `get_or_create` fallbacks handle legacy accounts missing rows without regranting credits.
  - `seed_demo_users` idempotently creates sample candidate profile and recruiter company data.
- **Permissions and validation**
  - `HasExactRole` / `IsCandidateSelf` / `IsRecruiterSelf` in `apps/core/permissions.py` enforce exact self-service roles with no staff/admin bypass; `IsNotDemo` blocks demo PATCHes and upload signatures.
  - `CandidateProfileUpdateSerializer` / `CompanyProfileUpdateSerializer` reject unknown and protected fields, trim/normalize values, enforce string lengths, skill deduplication/count/length, experience date/current/end-date rules, HTTP(S)-only links/website, company size choices and "name cannot be cleared once set".
  - Responses never expose upload IDs or Cloudinary public IDs; profile responses are `Cache-Control: no-store`, and resume objects contain a freshly generated signed URL with `expires_at`.
- **Endpoints** (under `/api/v1/`, no trailing slash, standard envelope)
  - `GET, PATCH /users/me` — account payload and first/last name update; demo PATCH rejected with `403`; protected fields rejected with `400`.
  - `GET, PATCH /candidates/me` — candidate only; PATCH accepts `avatar_upload_id` / `resume_upload_id` (omit = unchanged, `null` = remove, UUID = verify and attach).
  - `GET, PATCH /companies/me` — recruiter only; PATCH accepts `logo_upload_id`; `credit_balance` and `status` are read-only.
  - `POST /uploads/signature` — authenticated non-demo only, throttled `uploads` scope (`20/min`).
- **Settings and housekeeping**
  - `CLOUDINARY_URL`, `UPLOAD_INTENT_TTL` (`UPLOAD_INTENT_TTL_MINUTES`, default 10), `RESUME_SIGNED_URL_TTL` (`RESUME_SIGNED_URL_TTL_MINUTES`, default 5), image/PDF max sizes and `uploads` throttle rate.
  - Development defaults to the console email backend but honors an explicit `EMAIL_BACKEND` env var; `ANYMAIL = {"RESEND_API_KEY": RESEND_API_KEY}` is shared from base settings so setting `EMAIL_BACKEND=anymail.backends.resend.EmailBackend` sends real emails through Resend locally (`RESEND_API_KEY` is required in that mode, and production still requires it).
  - `.env.example` placeholders cleaned and `CLOUDINARY_URL` documented; duplicate `DEMO_PASSWORD` removed from `.env`.

### Frontend (`devscore_frontend/`)

- **Infrastructure**
  - Catch-all BFF route `src/app/api/[...path]/route.ts` calls `isAllowedOrigin(request)` for `POST`/`PUT`/`PATCH`/`DELETE` and returns the standard `403` error envelope for rejected origins.
  - `next.config.ts` allows `https://res.cloudinary.com/**` in `images.remotePatterns`.
- **Shared components and primitives**
  - `components/ui/`: `Label`, `Textarea`, styled native `Select`.
  - `components/shared/file-upload.tsx`: signs via `POST /uploads/signature` through `apiClient`, uploads directly to the returned Cloudinary URL with `XMLHttpRequest` for real progress, supports cancel/retry/clear, client-side type/size validation, local image preview object URLs revoked on change/unmount, PDF filename card, accessible progress/status/error regions, demo/disabled state and cleanup on unmount; the DevScore JWT is never attached to Cloudinary requests (`withCredentials = false`).
  - `components/shared/tag-input.tsx`: controlled `string[]` tag editor with Enter/comma add, Backspace/remove buttons, case-insensitive duplicate skipping, max item/length limits.
  - `components/shared/confirm-dialog.tsx`: accessible native `<dialog>` modal with title/description wiring, Escape/backdrop handling, pending state and destructive variant.
- **Types and validation**
  - `src/types/profile.ts`: profile, asset, resume, company, upload purpose/signature types and shared limits/options.
  - `src/lib/validations/profile.ts`: Zod schemas mirroring backend rules for personal details, candidate profile (including per-experience date/current rules) and company profile (URL scheme, size choices, lengths).
- **Pages and modules**
  - `/dashboard/profile` — protected Server Component page (`metadata`, `loading.tsx`) fetches `/users/me` and `/candidates/me` in parallel; redirects to login on `401`. Shows demo read-only banner when applicable; renders personal-details form, candidate profile form (avatar, headline, bio, skills, repeatable experience editor, links, resume card) and account-security link.
  - `/recruiter/profile` — protected Server Component page (`metadata`, `loading.tsx`) fetches `/users/me` and `/companies/me`; shows demo read-only banner, company profile form (logo, name, website, industry, size select, description), read-only credit balance/status card and account-security link.
  - `PersonalDetailsForm` PATCHes `/users/me` and updates the React Query `authKeys.me` cache with `setQueryData` plus `router.refresh()` so the shell name updates immediately.
  - `CandidateProfileForm` PATCHes `/candidates/me`; preserves pending upload IDs after failed saves; clears upload/removal actions only after success; removal uses `ConfirmDialog`; signed resume link is refreshed from the server response after save.
  - `CompanyProfileForm` PATCHes `/companies/me` with optional `logo_upload_id`/explicit `null`; credits/status are displayed separately with no edit controls.
  - Demo accounts render disabled inputs/upload controls and no save/remove actions.
- **Navigation**
  - `AppShell` adds Profile for candidates (`/dashboard/profile`) and recruiters (`/recruiter/profile`); admin navigation is unchanged; Security remains available to every role.

## Third-Party Packages Used

- **New in this step (backend):** `cloudinary>=1.44,<2` (`devscore_backend/requirements.txt`), imported only in `apps/core/integrations/cloudinary.py` to sign uploads, call the Admin API for asset verification, build CDN/signed URLs and destroy replaced assets.
- **New in this step (frontend):** none. The pages reuse existing `@tanstack/react-form`, `@tanstack/react-query`, `zod`, `sonner`, `lucide-react`, and Next.js `next/image`/App Router.
- **Existing packages used in new ways:** none requiring new configuration; `requests`/Cloudinary SDK are used inside the backend adapter only.

## Request and Data Flow

```text
Candidate selects an avatar/resume on /dashboard/profile
    -> FileUpload validates type/size locally
    -> POST /api/uploads/signature (Next.js catch-all BFF -> origin check)
    -> POST /api/v1/uploads/signature (Django)
    -> IsAuthenticated + IsNotDemo + uploads throttle
    -> role/purpose policy validation, server-generated public_id
    -> UploadIntent created, signed public params returned (no API secret)
    -> XMLHttpRequest POST multipart/form-data directly to Cloudinary upload_url
    -> parent form stores returned upload_id (JWT never sent to Cloudinary)
    -> PATCH /api/candidates/me (or /api/companies/me) with upload_id or null
    -> pre-verify intent + Cloudinary Admin API metadata outside transaction
    -> transaction.atomic(): lock profile/company + intent, re-check,
       update asset fields/text, consume intent; schedule old asset deletion on commit
    -> response envelope with fresh avatar URL or signed resume URL (no-store)
    -> form updates profile state and resets pending upload actions
```

Name update flow: `PersonalDetailsForm` → `PATCH /api/users/me` → `PATCH /api/v1/users/me` (demo/protected-field checks) → updated user envelope → `queryClient.setQueryData(authKeys.me, updated)` + `router.refresh()` so the sidebar name updates immediately.

## API Testing (Postman)

Base URL: `http://localhost:8000` (or `API_URL`). All endpoints are under `/api/v1` with **no trailing slash**. Obtain a token with `POST /api/v1/auth/login` (verified account) or `POST /api/v1/auth/demo-login` for demo reads only. Send `Authorization: Bearer <access>` and `Content-Type: application/json` where a body is used. No Postman collection exists in the repository.

### GET /api/v1/users/me
Auth: any authenticated role (demo allowed).
Success (200):
```json
{
  "success": true,
  "message": "Operation successful",
  "data": {
    "id": "uuid",
    "email": "candidate@example.com",
    "first_name": "Ada",
    "last_name": "Lovelace",
    "full_name": "Ada Lovelace",
    "role": "candidate",
    "is_verified": true,
    "is_demo": false,
    "has_password": true,
    "date_joined": "2026-12-20T12:00:00Z"
  }
}
```
Errors: `401` unauthenticated.

### PATCH /api/v1/users/me
Auth: any authenticated role except demo.
Body:
```json
{ "first_name": "Ada", "last_name": "Byron" }
```
Success (200): same user envelope with updated names.
Errors: `400` validation/protected field (`role`, `email`, etc.), `403` demo account, `401` unauthenticated.

### GET /api/v1/candidates/me
Auth: candidate only (no staff/admin bypass; demo allowed).
Success (200): profile envelope `data` with `headline`, `bio`, `skills`, `experience`, `links`, `avatar` (`{ "url": "..." }` or `null`), `resume` (`{ "url": "<signed>", "filename", "bytes", "uploaded_at", "expires_at" }` or `null`), `updated_at`. Response has `Cache-Control: no-store`. Legacy candidates get an empty profile created lazily.
Errors: `401` unauthenticated; `403` recruiter/admin.

### PATCH /api/v1/candidates/me
Auth: candidate only, non-demo.
Body example:
```json
{
  "headline": "Backend developer",
  "bio": "Python and Django engineer.",
  "skills": ["Python", "Django"],
  "experience": [
    {
      "company": "Acme",
      "title": "Backend Developer",
      "start_date": "2023-01",
      "end_date": null,
      "current": true,
      "description": "Built APIs."
    }
  ],
  "links": [{ "label": "GitHub", "url": "https://github.com/example" }],
  "avatar_upload_id": "uuid-from-signature",
  "resume_upload_id": "uuid-from-signature"
}
```
All fields are optional on PATCH (partial). Omit `avatar_upload_id`/`resume_upload_id` to leave unchanged; send `null` to remove; send the `upload_id` returned by `POST /uploads/signature` to verify and attach. Success (200): updated candidate profile envelope with fresh signed resume URL and `Cache-Control: no-store`.
Errors: `400` field validation/unknown or protected field/invalid-expired-reused upload intent, `401` unauthenticated, `403` wrong role or demo account, `502`/`503` Cloudinary outage/unconfigured.

### GET /api/v1/companies/me
Auth: recruiter only (no staff/admin bypass; demo allowed).
Success (200): envelope `data` with `id`, `name`, `logo` (`{ "url" }` or `null`), `website`, `industry`, `size`, `description`, `credit_balance`, `status`, `updated_at`; `Cache-Control: no-store`. Legacy recruiters get a company with `credit_balance: 3` created lazily.
Errors: `401` unauthenticated; `403` candidate/admin.

### PATCH /api/v1/companies/me
Auth: recruiter only, non-demo.
Body example:
```json
{
  "name": "Acme Inc.",
  "website": "https://acme.example",
  "industry": "Software",
  "size": "11-50",
  "description": "We build developer tools.",
  "logo_upload_id": "uuid-from-signature"
}
```
Partial update; `logo_upload_id` omitted/null/UUID behaves as above. Success (200): updated company envelope. Errors: `400` validation/protected field (`credit_balance`, `status`, `owner`, etc.), `401`, `403` wrong role/demo, `502`/`503` Cloudinary errors.

### POST /api/v1/uploads/signature
Auth: authenticated non-demo account; role must match purpose (`candidate_avatar`/`candidate_resume` for candidates, `company_logo` for recruiters).
Headers: `Content-Type: application/json`, `Authorization: Bearer <access>`.
Body examples:
```json
{
  "purpose": "candidate_avatar",
  "filename": "photo.png",
  "content_type": "image/png",
  "size_bytes": 512000
}
```
```json
{
  "purpose": "candidate_resume",
  "filename": "resume.pdf",
  "content_type": "application/pdf",
  "size_bytes": 1048576
}
```
Success (201): `data` = `{ "upload_id": "uuid", "upload_url": "https://api.cloudinary.com/v1_1/<cloud>/...", "fields": { "api_key": "...", "timestamp": "...", "signature": "...", "public_id": "...", "type": "upload|authenticated", "allowed_formats": "..." }, "expires_at": "..." }`; `Cache-Control: no-store`. Browser then posts multipart/form-data to `upload_url` with all `fields` plus `file`, without the DevScore JWT.
Errors: `400` invalid purpose/type/size/filename declaration, `401` unauthenticated, `403` demo account or purpose not allowed for role, `429` upload signature throttle (`20/min`), `502`/`503` Cloudinary service/config errors.

Test order: login as a verified non-demo candidate → `GET /candidates/me` → `POST /uploads/signature` for avatar → upload file to Cloudinary using returned fields → `PATCH /candidates/me` with `avatar_upload_id` → repeat for resume and verify signed URL; login as a verified non-demo recruiter for `/companies/me` and `company_logo`. Demo accounts: login via `/auth/demo-login`, verify GET succeeds and PATCH/signature return `403`.

## Environment Variables Added

- `CLOUDINARY_URL` — server-only Cloudinary URL (`cloudinary://<api_key>:<api_secret>@<cloud_name>`); empty disables uploads with `503`.
- Optional upload tuning variables read by settings (defaults in parentheses): `UPLOAD_INTENT_TTL_MINUTES` (10), `RESUME_SIGNED_URL_TTL_MINUTES` (5), `UPLOAD_MAX_IMAGE_BYTES` (2 MB), `UPLOAD_MAX_PDF_BYTES` (5 MB).
- `EMAIL_BACKEND` — optional development override (defaults to console email backend); set to `anymail.backends.resend.EmailBackend` to send real email locally through Resend. `ANYMAIL["RESEND_API_KEY"]` is populated from `RESEND_API_KEY` in shared settings; production continues to use Anymail/Resend.
- No frontend environment variables were added for Cloudinary; upload URL and fields come from `/uploads/signature`.

## Acceptance Criteria Status

- [x] New and legacy candidates always have a `CandidateProfile`; new and legacy recruiters always have a `Company` with one-time 3-credit default.
- [x] `Company.credit_balance` has a non-negative DB constraint; profile endpoints reject protected fields.
- [x] `/candidates/me` candidate-only, `/companies/me` recruiter-only, admins denied; demo accounts read-only.
- [x] Candidate profile supports avatar, headline, bio, skills, experience, links and resume; company supports logo, name, website, industry, size and description.
- [x] Server-side and frontend Zod validation mirror the documented rules and limits.
- [x] `POST /uploads/signature` creates owned purpose-limited expiring intents and exposes only public signed params.
- [x] Browser uploads go directly to Cloudinary with progress/preview and never send the DevScore JWT to Cloudinary.
- [x] Attach flow verifies the asset via Cloudinary Admin API and rejects wrong owner/purpose, expired/reused intents, invalid format/type, oversize or mismatched assets.
- [x] Avatars/logos use public CDN URLs; resumes are private signed URLs with expiry; public IDs/upload IDs are not exposed in responses.
- [x] Replaced/removed assets are deleted best-effort via `transaction.on_commit`.
- [x] Catch-all BFF route enforces same-origin checks on unsafe methods.
- [x] `/dashboard/profile` and `/recruiter/profile` have loading states, accessible responsive forms, demo read-only states and `AppShell` navigation.
- [x] Name updates refresh the session cache immediately.
- [x] Backend checks/migrations/tests/Ruff/mypy/schema and frontend lint/typecheck/build pass.
- [x] `docs/project_plan.md` updated and this implementation note added.

## Known Gaps and TODOs

- **Live Cloudinary verification was not run manually in this environment.** Backend unit tests mock the Cloudinary Admin API and adapter; verify against a real `CLOUDINARY_URL` in a running environment (public avatar/logo delivery, private signed resume access and deletion of replaced assets).
- Credit ledger, credit consumption/purchase, Stripe and company suspension enforcement are intentionally out of scope for Step 4 (Step 7/later steps).
- Frontend automated unit/E2E tests are not set up yet (Step 16); verification here is lint, typecheck, production build and backend API tests.
- `PATCH /users/me` still updates through `UserUpdateSerializer` in the view rather than a dedicated service function; the `/users/me` contract and protected-field validation are covered by tests, and moving it into a service remains a small follow-up cleanup.
- `AppShell` does not display the uploaded avatar/logo yet; the plan marked this optional for Step 4.

## Testing

- `.\venv\Scripts\python.exe devscore_backend\manage.py check` — passed (no issues).
- `.\venv\Scripts\python.exe devscore_backend\manage.py makemigrations --check --dry-run` — no changes detected.
- `.\venv\Scripts\python.exe -m pytest devscore_backend` — 230 passed.
- `.\venv\Scripts\ruff.exe check devscore_backend` — all checks passed.
- `cd devscore_backend; ..\venv\Scripts\mypy.exe apps devscore_backend --config-file pyproject.toml` — success, no issues in 67 source files.
- `.\venv\Scripts\python.exe devscore_backend\manage.py spectacular --file NUL --validate` — 0 errors (1 existing `role` enum naming warning).
- Frontend (`devscore_frontend/`): `npm run lint`, `npm run typecheck`, `npm run build` — all passed; build includes `/dashboard/profile` and `/recruiter/profile`.
- Local smoke test (Django `runserver` + `next start` with migrations applied): demo candidate and recruiter login; both profile pages render with the demo read-only banner; `GET /candidates/me` and `GET /companies/me` return seeded data; cross-origin `PATCH /candidates/me` returns `403 Origin not allowed.`; demo `PATCH /candidates/me` returns `403 Demo accounts cannot perform this action.`.
