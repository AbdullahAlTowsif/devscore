# Step 4 — Profiles & Uploads: Review and Implementation Plan

> Status: implemented.
> Sources: `developer-assessment-platform-requirement.md` (§3.1, §6 Profiles, §7 Business Rules, §8 Database Design, §10.1–10.2, §11, §13, §14 Cloudinary, §16, §17, §18, §19), `docs/project_plan.md` (Step 4), `docs/step3_plan.md`, and a static review of the current `devscore_backend/` and `devscore_frontend/` code.
> Scope: candidate and company profiles, account name updates, signed Cloudinary uploads with server-side verification, private signed resume delivery, profile UI, and the shared upload/tag/confirm components.

---

## Part 1 — Project Review

### What is already solid

- **Roadmap alignment:** Steps 1–3 are implemented — split settings, custom `accounts.User`, DRF success/error envelopes, pagination, throttles, health endpoint, Celery/Redis wiring, Swagger and Argon2 hashing.
- **Authentication and security:** JWT login/refresh rotation, Google ID-token login, email verification, forgot/reset/change password, hashed single-use account action tokens, demo-account restrictions and transactional email templates are in place with tests.
- **Frontend foundation:** Next.js App Router + BFF keep JWTs only in httpOnly cookies; `proxy.ts` verifies access tokens and enforces role routes; single-flight refresh, protected layouts, `AppShell`, TanStack Form/Zod validation and shared UI primitives exist.
- **Server/API conventions:** request flow is `urls → views → serializers → services/selectors → models`; routes are mounted under `/api/v1/` with no trailing slash; `core` owns renderers, exceptions, permissions, pagination and throttling.
- **Cloudinary dependency and credentials:** `cloudinary>=1.44,<2` is already listed in `requirements.txt`, and the backend `.env` now contains `GOOGLE_CLIENT_ID`, `RESEND_API_KEY`, `DEFAULT_FROM_EMAIL` and `CLOUDINARY_URL`.

### Gaps and issues to address in Step 4

| Priority | Finding | Impact |
|---|---|---|
| High | Step 4 is unimplemented: there are no `CandidateProfile`, `Company` or upload-intent models, no `/candidates/me`, `/companies/me` or `/uploads/signature` endpoints, and no profile pages or upload components. | Core Step 4 functionality is missing. |
| High | `CLOUDINARY_URL` is not read in settings and there is no Cloudinary adapter. `cloudinary` is installed but unused. | Uploads cannot be signed or verified. |
| High | The catch-all BFF route (`src/app/api/[...path]/route.ts`) forwards `PATCH`/`POST` without calling `isAllowedOrigin`, unlike the explicit auth route handlers. | Profile mutations would lack the origin/CSRF check required by §13. Fix before adding PATCH endpoints. |
| High | `HasRole` passes for `is_staff`/`is_superuser`, so admins bypass role checks. Reusing `IsCandidate`/`IsRecruiter` for self-service "me" routes would let an admin access or auto-provision candidate/company records. | Self-service profile endpoints need strict candidate/recruiter checks without the admin bypass. |
| High | Registration and Google signup do not create candidate profiles or companies; the seeded demo recruiter has no company. | `/candidates/me` and `/companies/me` would have no record unless lazily created; existing accounts need a safe fallback. |
| High | Signing an upload alone does not satisfy the requirement to verify the returned asset server-side or keep resumes private behind signed URLs. | A pending-upload intent plus Admin API verification and signed delivery is required. |
| Medium | Demo accounts are read-only (`/users/me` PATCH rejects demos), but profile PATCH and upload signing do not exist yet. | Demo restrictions must extend to profiles and uploads, with read-only UI states. |
| Medium | Frontend lacks `FileUpload`, `TagInput`, `ConfirmDialog`, `Textarea`, `Label` and a styled `Select`; `AppShell` has no Profile navigation; `next.config.ts` has no `res.cloudinary.com` image configuration. | Profile pages and `next/image` assets cannot be built cleanly without these. |
| Medium | `useAuth` caches `/users/me` with `initialData` and a 60-second stale time; no profile form updates it yet. | Updating a name via `/users/me` would leave the sidebar name stale unless `authKeys.me` is updated/invalidated. |
| Low | Development settings hardcode the console email backend, so `RESEND_API_KEY`/`DEFAULT_FROM_EMAIL` in development have no effect unless `EMAIL_BACKEND` can be overridden. | Local Resend testing is less obvious; production already uses Anymail/Resend. |
| Low | Backend `.env.example` contains placeholder strings that look like real values (e.g. `collected_and__pasted_from_...`), and `.env` contains a duplicate `DEMO_PASSWORD` entry. | Copying `.env.example` can appear configured when it is not; clean up as housekeeping. |

---

## Part 2 — Recommended Step 4 Decisions

1. **Strict self-service permissions.** `/candidates/me` and `/companies/me` use exact-role permissions (candidate / recruiter) with no staff/admin bypass. `/users/me` remains available to every authenticated role. Demo accounts can read profiles but cannot PATCH profiles or request upload signatures.
2. **Profiles and companies are created deterministically.** New candidates get an empty `CandidateProfile` and new recruiters get an empty `Company` (3 free credits) in the same transaction as registration/Google account creation. Legacy users missing rows are handled with a race-safe `get_or_create` fallback on the "me" endpoints. Initial credits are granted exactly once by unique owner + model default.
3. **Structured JSON for flexible profile data.** Candidate `skills` is a list of strings; `experience` and `links` are lists of structured objects rather than free text, with server-side and Zod validation enforcing shape, lengths and URL schemes.
4. **Uploads are intent-based.** `POST /uploads/signature` creates an `UploadIntent` with a server-generated Cloudinary `public_id`, purpose and expiry. The browser uploads directly to Cloudinary, then attaches the asset by sending the intent `upload_id` in the profile PATCH. The backend verifies the asset via Cloudinary's Admin API and consumes the intent atomically.
5. **Avatars/logos are public CDN images; resumes are private.** Resume delivery uses short-lived signed Cloudinary URLs returned only to the owner; profile responses containing signed URLs are `no-store`. Cloudinary public IDs are never accepted from the client and are not exposed in profile responses.
6. **No new frontend env variables.** The signature response supplies `cloud_name`/`api_key`/signature params; the API secret stays only in the backend `.env`. Browser code never sends the DevScore JWT to Cloudinary.
7. **Shared components live in `shared/`.** `FileUpload`, `TagInput` and `ConfirmDialog` are reusable shared components used by `components/modules/profile/*`.

---

## Part 3 — Backend Implementation Plan

### 1. Dependencies, settings and configuration

- `cloudinary` is already in `requirements.txt`; no new Python dependency is needed unless implementation discovers a missing SDK capability.
- In `settings/base.py`:
  - Read `CLOUDINARY_URL = env("CLOUDINARY_URL", default="")`; never log or expose the API secret.
  - Add upload configuration: upload intent TTL (e.g. 10 minutes), signed resume URL TTL (e.g. 5 minutes), image max bytes (2 MB), PDF max bytes (5 MB), and allowed image/PDF formats.
  - Add an `uploads` throttle scope (e.g. `20/min` or `30/min`, user-scoped) to `DEFAULT_THROTTLE_RATES`.
  - Return a clear `503` when Cloudinary is not configured or `CLOUDINARY_URL` is invalid, similar to unconfigured Google login; do not crash unrelated endpoints/startup.
- In `settings/development.py`, honor an explicit `EMAIL_BACKEND` env var (default remains the console backend) so the existing Resend keys can be tested locally when requested. Keep `production.py` on Anymail/Resend.
- Clean backend `.env.example` placeholders and document `CLOUDINARY_URL` with an empty value/comment. Remove the duplicate `DEMO_PASSWORD` entry in `.env`.

### 2. Models and migrations

#### `apps/accounts/models.py` — `CandidateProfile`

- One-to-one `user` → `settings.AUTH_USER_MODEL` (`on_delete=CASCADE`, `related_name="candidate_profile"`).
- `headline`: `CharField(max_length=160, blank=True)`.
- `bio`: `TextField(max_length=2000, blank=True)`.
- `skills`: `JSONField(default=list, blank=True)`.
- `experience`: `JSONField(default=list, blank=True)`:
  - each entry `{ company, title, start_date, end_date, current, description }`;
  - dates in `YYYY-MM`; `end_date` nullable; `current=true` means no end date.
- `links`: `JSONField(default=list, blank=True)`:
  - each entry `{ label, url }`.
- Avatar: `avatar_public_id` (`CharField(max_length=255, blank=True)`).
- Resume: `resume_public_id`, `resume_filename`, `resume_bytes`, `resume_uploaded_at` (nullable timestamp).
- Inherit UUID + timestamp base (`TimeStampedModel`); no soft delete required for profiles.
- Add migration `accounts/0003_candidateprofile.py`.

#### New `apps/companies` app — `Company`

- `apps.py` with `name = "apps.companies"`, plus migrations/tests/admin/urls as needed; add to `LOCAL_APPS` and include URLs from `devscore_backend/api_urls.py`.
- `SoftDeleteModel` (requirement lists soft delete for companies).
- `owner`: one-to-one `User` (`on_delete=CASCADE`, `related_name="company"`).
- `name`: `CharField(max_length=200, blank=True)` — may be empty until the recruiter completes onboarding, but PATCH must reject clearing it once set.
- `logo_public_id`: `CharField(max_length=255, blank=True)`.
- `website`: `URLField(max_length=255, blank=True)` — validate HTTP(S) only.
- `industry`: `CharField(max_length=100, blank=True)`.
- `size`: choices for employee ranges (e.g. `1-10`, `11-50`, `51-200`, `201-500`, `501-1000`, `1000+`), blank allowed.
- `description`: `TextField(max_length=2000, blank=True)`.
- `credit_balance`: `PositiveIntegerField(default=3)` plus explicit `CheckConstraint(condition=Q(credit_balance__gte=0), name="company_credit_balance_nonnegative")`.
- `status`: choices `active` / `suspended`, default `active`, indexed.
- Indexes: unique owner (one-to-one), status index via `db_index`; add other composite indexes only when queries need them.
- No credit ledger in this step; Step 7 owns `CreditTransaction`/payments. Creation must be single-grant so the initial 3 credits are not duplicated later.
- Add migration `companies/0001_initial.py`.

#### `apps/core` — `UploadIntent`

- Concrete model in `apps/core/models.py` (with `core/migrations/0001_initial.py`) because uploads belong to core:
  - `user` FK to `AUTH_USER_MODEL` (`CASCADE`, related name `upload_intents`).
  - `purpose`: `candidate_avatar` | `candidate_resume` | `company_logo` (future purposes such as problem images can be added later).
  - `public_id`: unique, server-generated (`devscore/<purpose>/<user-uuid>/<random-nonce>`).
  - `resource_type` (`image` / `raw`), `delivery_type` (`upload` / `authenticated`), allowed formats, max bytes.
  - `original_filename` (sanitized basename, for display only).
  - `expires_at` (indexed), `consumed_at` (nullable), timestamps.
  - Index on `(user, purpose, consumed_at)` and `expires_at`.
- Add Django admin registration for `UploadIntent`, `CandidateProfile` and `Company`.

### 3. Account/profile creation lifecycle

- In `apps/accounts/services.py`:
  - When `register_user` creates a candidate, create `CandidateProfile` in the same transaction.
  - When it creates a recruiter, create `Company(owner=user)` in the same transaction; default `credit_balance=3`.
  - `_resolve_google_user` does the same for newly created Google users.
- Selectors/services in profiles handle legacy users missing records: `get_or_create` with the unique one-to-one/owner constraint, inside a transaction where appropriate. Recruiters calling `/companies/me` always get a company (creating one with 3 credits if absent); candidates calling `/candidates/me` always get a profile.
- Update `seed_demo_users`:
  - Ensure the demo candidate has a read-only sample `CandidateProfile` (headline, skills, etc.) when missing.
  - Ensure the demo recruiter has a sample `Company` with 3 credits when missing, without duplicating it on repeated runs.
- Ensure existing non-demo accounts are handled by lazy creation without double-granting credits.

### 4. Permissions

- Add strict self-service role permission classes in `apps/core/permissions.py` (or extend `HasRole` with an opt-out for admin bypass):
  - Candidate profile endpoints require `user.role == "candidate"`; no staff/admin bypass.
  - Company profile endpoints require `user.role == "recruiter"`; no staff/admin bypass.
  - `/users/me` remains authenticated-any-role.
  - All profile mutations and `/uploads/signature` reject demo accounts (`403`).
- Return `401` for unauthenticated requests and `403` for wrong role/demo, using the standard error envelope.

### 5. Upload signing and verification

#### Cloudinary adapter

Create `apps/core/integrations/cloudinary.py` (plus `integrations/__init__.py`) as the only module touching the SDK:

- Parse `CLOUDINARY_URL` (`cloudinary://api_key:api_secret@cloud_name`) explicitly; keep credentials server-side. Raise a domain `CloudinaryNotConfigured` mapped to `503` when missing/invalid.
- `sign_upload(...)`:
  - Build signed params: `public_id`, `timestamp`, `type`, `allowed_formats`; compute signature with the API secret.
  - Generate `upload_url` for the resource type and return public upload fields (`api_key`, `timestamp`, `signature`, `public_id`, `type`, `allowed_formats`) — never return the API secret.
- `verify_asset(intent)`:
  - Call Cloudinary Admin API for the exact `public_id`, resource type and delivery type.
  - Return normalized metadata: public ID, format, bytes, resource type, delivery type, created timestamp.
  - Map not-found/API failures to a domain verification error (`400` at the profile-attach boundary) or upstream service error (`502`/`503`) without leaking internals.
- `build_image_url(public_id, transformation)` for public avatars/logos.
- `build_signed_resume_url(public_id, ttl)` for authenticated delivery with expiry metadata.
- `destroy_asset(public_id, ...)` for best-effort cleanup of replaced/removed assets.

#### `POST /uploads/signature`

- Authenticated, non-demo, throttled.
- Request: `{ purpose, filename, content_type, size_bytes }`.
- Validate:
  - purpose is allowed for the caller's role: candidate → `candidate_avatar` / `candidate_resume`; recruiter → `company_logo`; reject others with field error/`403`.
  - images: JPG/JPEG/PNG/WebP only, max 2 MB, public `image` upload.
  - resumes: PDF only, max 5 MB, private/authenticated delivery.
  - declared filename/content type/size are consistent; reject SVG and unsupported types before signing.
- Create an `UploadIntent` with server-generated `public_id`, purpose, limits, expected formats and expiry; compute signed params; return `201` envelope:
  - `upload_id` (UUID intent identifier), `upload_url`, `fields` (the signed public params), `expires_at`.
- Frontend posts `multipart/form-data` directly to `upload_url` with all `fields` plus `file`; it never sends the DevScore JWT to Cloudinary.
- Rate-limit scope `uploads`, user-keyed, in `DEFAULT_THROTTLE_RATES`.

#### Attaching/verifying assets during profile PATCH

- PATCH payloads accept write-only `avatar_upload_id`, `resume_upload_id` or `logo_upload_id`:
  - omitted → leave unchanged;
  - explicit `null` → remove the current asset;
  - UUID → verify and attach.
- Verification sequence:
  1. Load the intent by UUID and confirm it belongs to the requesting user, matches the endpoint's purpose, and is unconsumed/unexpired.
  2. Call Cloudinary Admin API outside the DB transaction; verify exact `public_id`, resource type, delivery type, allowed format, actual `bytes <= max`, and creation timestamp is consistent with the intent.
  3. Open `transaction.atomic()`, lock the profile/company row and the intent with `select_for_update()`, re-check unconsumed/unexpired, update the asset fields and mark the intent consumed.
  4. Schedule deletion of the previous/replaced asset via `transaction.on_commit(...)`; cleanup is best-effort and must not fail the save.
- Inputs validated before the network call; failed verification rolls back profile changes or returns a field error on the upload ID.
- Store sanitized original filename and actual bytes for resumes; never accept client-provided URLs or public IDs.
- Return a freshly generated signed resume URL with `expires_at` on read/update; mark private responses `Cache-Control: no-store`.

### 6. Profile endpoints and validation

All endpoints follow the existing `{ success, message, data }` / `{ success, message, errors }` envelope and no trailing slash.

| Method | Endpoint | Access | Behavior |
|---|---|---|---|
| `GET` | `/users/me` | Any authenticated role | Existing user payload; demo allowed. |
| `PATCH` | `/users/me` | Any authenticated role except demo | Update `first_name`/`last_name` only; email/role/password/verification fields remain protected. Move update into a service if touched. |
| `GET` | `/candidates/me` | Candidate only | Return profile, derived avatar URL and signed resume object; auto-create missing profile for legacy users. |
| `PATCH` | `/candidates/me` | Candidate only, non-demo | Update profile text/structured fields and optionally attach/remove avatar or resume via upload IDs. |
| `GET` | `/companies/me` | Recruiter only | Return company profile with read-only `credit_balance` and `status`; auto-create missing company with 3 credits. |
| `PATCH` | `/companies/me` | Recruiter only, non-demo | Update name/website/industry/size/description and optionally attach/remove logo via upload ID. |
| `POST` | `/uploads/signature` | Authenticated, non-demo | Create `UploadIntent` and return signed Cloudinary upload params. |

#### Response shapes

`CandidateProfile` data:

```json
{
  "headline": "Backend developer",
  "bio": "…",
  "skills": ["Python", "Django"],
  "experience": [
    {
      "company": "Acme",
      "title": "Backend Developer",
      "start_date": "2023-01",
      "end_date": null,
      "current": true,
      "description": "…"
    }
  ],
  "links": [{ "label": "GitHub", "url": "https://github.com/example" }],
  "avatar": { "url": "https://res.cloudinary.com/..." },
  "resume": {
    "url": "https://res.cloudinary.com/...signed...",
    "filename": "resume.pdf",
    "bytes": 123456,
    "uploaded_at": "2026-...",
    "expires_at": "2026-..."
  },
  "updated_at": "2026-..."
}
```

- `avatar`/`logo`/`resume` are `null` when absent.
- Upload IDs and Cloudinary public IDs are never returned.
- `Company` data includes `id`, `name`, `logo`, `website`, `industry`, `size`, `description`, `credit_balance`, `status`, `updated_at`; `credit_balance`, `status` and `owner` are read-only and protected fields in PATCH.

#### Validation rules

- **Candidate**
  - `headline`: max 160 chars; `bio`: max 2000 chars.
  - `skills`: max 30 items; each 1–50 chars after trimming; reject empty; case-insensitive de-duplication preserving first casing.
  - `experience`: max 20 entries; `company`/`title` ≤ 120 chars; `description` ≤ 1000 chars; dates `YYYY-MM`; `end_date >= start_date`; `current=true` requires `end_date` absent; `current=false` requires an end date.
  - `links`: max 10 entries; `label` ≤ 50 chars; URL ≤ 500 chars; only `http://`/`https://`.
  - Reject unknown fields and protected fields with field-specific `400` errors.
- **Company**
  - `name`: ≤ 200 chars, non-blank when supplied; cannot be cleared once set.
  - `website`: ≤ 255 chars, HTTP(S) only, optional.
  - `industry`: ≤ 100 chars.
  - `size`: one of the defined choices or blank.
  - `description`: ≤ 2000 chars.
  - Reject attempts to modify `credit_balance`, `status`, `owner` or `deleted_at`.
- **Uploads**
  - Images: JPG/JPEG/PNG/WebP, 2 MB; PDF resume: 5 MB.
  - Both browser and server validate declared values, and the server verifies actual Cloudinary metadata before attaching.
- **Serializer rules match frontend Zod rules** as closely as practical; field errors map back to inputs.

### 7. Cloudinary configuration notes

- Use explicit config parsed from `CLOUDINARY_URL` (or the SDK's documented env handling) isolated in the adapter so tests can mock the Cloudinary boundary without network calls.
- Ensure `CLOUDINARY_URL` is never returned by the signature endpoint, logged, or included in error messages.
- Cloudinary delivery/URL generation and Admin API request shapes should be checked against the installed `cloudinary` SDK version during implementation.
- Live Cloudinary verification is a manual verification step; unit tests mock the adapter and Admin API.

---

## Part 4 — Frontend Implementation Plan

### 1. Shared infrastructure fixes and configuration

- **BFF origin check:** in `src/app/api/[...path]/route.ts`, call `isAllowedOrigin(request)` before forwarding unsafe methods (`POST`, `PUT`, `PATCH`, `DELETE`); return the standard error envelope with `403` when rejected. Keep current JSON/body/content-type forwarding so profile PATCHes work through the catch-all.
- **Next images:** add `images.remotePatterns` for `https://res.cloudinary.com/**` in `next.config.ts`; use `next/image` for server-hosted avatars/logos. Local blob previews may use `unoptimized` previews or a plain preview element; server URLs remain authoritative after save.
- **No frontend env changes required** for Cloudinary; upload URL/fields come from `/uploads/signature`.

### 2. Shared UI components

Add under `components/ui/` and `components/shared/`:

- `Textarea`, `Label`, and a styled native `Select` (avoid adding a new Radix dependency unless necessary).
- **`FileUpload`** (`use client`):
  - Props for `purpose`, `accept`, `maxBytes`, `disabled`, current asset, upload handlers and image/file display mode.
  - Client-side validation of type/size before requesting a signature.
  - Calls `POST /uploads/signature` via `apiClient`; uploads the file directly to Cloudinary using `XMLHttpRequest` to expose real upload progress; supports cancel/retry and cleans up on unmount.
  - Shows progress bar, selected image preview (local object URL, revoked on change/unmount), or a filename card for PDFs.
  - Sends resulting `upload_id` to the parent form; exposes upload/remove callbacks and error state.
  - Never attaches the DevScore JWT to the Cloudinary request.
  - Handles demo/disabled, Cloudinary-unavailable (`503`) and verification-failure states with accessible messages/toasts.
- **`TagInput`**:
  - Accessible add/remove tag input (Enter/comma to add, Backspace/remove button, max count/length), controlled `value: string[]` + `onChange`.
- **`ConfirmDialog`**:
  - Accessible confirmation dialog using native `<dialog>` or equivalent focus-trapped modal with `role="dialog"`, keyboard/Escape handling, confirm/cancel buttons and destructive variant.
  - Used for removing an avatar/logo/resume or discarding/replacing an upload where appropriate.

### 3. Types and validation

- Add `src/types/profile.ts`:
  - `CandidateExperience`, `CandidateLink`, `CandidateProfile`, `ResumeAsset`, `CompanyProfile`, `CompanySize`, `UploadPurpose`, `UploadSignature`.
- Add `src/lib/validations/profile.ts` with Zod schemas mirroring backend limits:
  - candidate profile fields + structured arrays;
  - company profile fields;
  - URL scheme validation (`http`/`https`) and date format validation.
- Reuse existing `ApiError`/`mapApiErrors`/`firstValidationError` helpers.

### 4. Candidate profile page — `/dashboard/profile`

- Server Component page with `metadata` and a sibling `loading.tsx` skeleton.
- Fetch `/users/me` and `/candidates/me` via `serverFetch` in parallel; handle `401` consistently with the protected layout.
- Render a demo read-only banner when `user.is_demo`, matching the Security page's styling; disable inputs/save/upload/remove actions.
- Sections/cards:
  1. **Personal details** — first name / last name form using TanStack Form + Zod; PATCH `/users/me`; on success update/invalidate `authKeys.me` (`useQueryClient().setQueryData` or `invalidateQueries`) so `AppShell` shows the new name immediately.
  2. **Candidate profile** — avatar (`FileUpload` image mode), headline, bio, skills (`TagInput`), repeatable experience editor (add/remove entries, current checkbox, month inputs), links editor (label + URL, add/remove); PATCH `/candidates/me` with text fields and any pending `avatar_upload_id`/`resume_upload_id`.
  3. **Resume** — PDF `FileUpload` with progress, current filename/size, signed download link and remove action (confirm dialog); attachment/removal persists through the profile PATCH; after save, use the server-returned signed URL and metadata.
  4. **Security** — card/link to `/account/security`.
- Disable submit while pending, show field-level server errors and success toast/inline status, preserve unsaved upload IDs after a failed save so retry does not require re-uploading.

### 5. Recruiter profile page — `/recruiter/profile`

- Server Component page with `metadata` and sibling `loading.tsx`.
- Fetch `/users/me` and `/companies/me` via `serverFetch`.
- Demo read-only state and disabled actions.
- **Company profile form:** logo (`FileUpload` image mode), name, website, industry, employee-size `Select`, description; PATCH `/companies/me` with optional `logo_upload_id`/removal.
- Display read-only `credit_balance` (starting at 3) and `status`; do not expose editing controls for them.
- Link/card to `/account/security`.

### 6. Navigation and shell

- Update `AppShell` navigation:
  - Candidate: Dashboard, **Profile** (`/dashboard/profile`), Security.
  - Recruiter: Overview, **Profile** (`/recruiter/profile`), Security.
  - Admin: unchanged (no self-profile route in the requirements).
- No extra route-protection change needed: `/dashboard` is candidate-only and `/recruiter` recruiter-only in `proxy.ts`; add `loading.tsx` in both profile route folders.
- Use the updated `useAuth` cache after name changes; optionally show avatar/logo in the shell later if cheap, but not required for this step.

---

## Part 5 — Tests and Verification

### Backend tests to add

- **Models/constraints**
  - New candidate profile defaults and JSON field behavior.
  - New company gets `credit_balance=3`; inserting/updating negative balance raises `IntegrityError`; status default.
  - Upload intent defaults/validation.
- **Account lifecycle**
  - Candidate registration creates profile; recruiter registration creates company with 3 credits exactly once.
  - Google signup creates matching profile/company; existing users are not recreated.
  - `/candidates/me` and `/companies/me` lazily create missing legacy records idempotently.
  - Demo seed is idempotent and includes demo profile/company data.
- **Permissions**
  - Unauthenticated requests → `401`.
  - Recruiter on `/candidates/me` and candidate on `/companies/me` → `403`.
  - Admin is denied the candidate/company self-service endpoints.
  - Demo accounts can GET profile but cannot PATCH or request upload signatures (`403`).
  - Protected fields (`credit_balance`, `status`, `owner`, role, owner) cannot be modified.
- **Profile validation**
  - Headline/bio limits; skills trimming, de-duplication, count/length limits.
  - Experience date/current/end-date validation and entry limits.
  - Links HTTP(S)-only validation and limits.
  - Company name cannot be cleared; website/size/description validation.
- **Uploads**
  - Purpose/role mapping for candidate avatar/resume and recruiter logo.
  - Declared type/size rejection (oversize, PDF as avatar, image as resume, SVG, unsupported formats).
  - Cloudinary unconfigured/invalid config → `503` envelope.
  - Signature throttling.
  - Successful signature returns signed params without secret and creates an `UploadIntent`.
  - Mocked verification success attaches asset, consumes intent, clears/replaces old asset with post-commit delete.
  - Rejected verification: wrong owner, wrong purpose, expired/used intent, missing Cloudinary asset, wrong format, actual bytes over limit, mismatched public ID.
  - Concurrent/reused intent cannot attach twice.
  - Resume response contains a signed URL with expiry; profile response does not expose public IDs/upload IDs.
- **Regression**
  - Existing auth/profile tests continue to pass after permission/serializer changes.

### Verification commands and manual flows

- Backend:
  - `.\venv\Scripts\python.exe devscore_backend\manage.py check`
  - migrations check/`makemigrations --check`
  - `.\venv\Scripts\ruff.exe check devscore_backend`
  - `.\venv\Scripts\python.exe -m pytest devscore_backend`
  - `cd devscore_backend; ..\venv\Scripts\mypy.exe apps devscore_backend --config-file pyproject.toml`
  - Spectacular schema validation.
- Frontend:
  - `npm run lint`
  - `npm run typecheck`
  - `npm run build`
- Manual flows:
  - Candidate profile load, edit fields/skills/experience/links, name refresh in sidebar, avatar upload with progress/preview, resume upload/download/remove.
  - Recruiter profile load, edit company, logo upload/replace/remove, read-only credits/status.
  - Upload failure/retry (bad type/size, cancelled upload, Cloudinary unavailable).
  - Demo candidate/recruiter pages show read-only state and cannot mutate.
  - Verify `/dashboard/profile` candidate-only and `/recruiter/profile` recruiter-only redirects.
  - Live Cloudinary check using the configured `CLOUDINARY_URL` (verify image assets, private signed resume access, deletion of replaced asset).

---

## Part 6 — Suggested Implementation Order

1. Fix the catch-all BFF origin check and add backend settings/Cloudinary adapter.
2. Add `CandidateProfile`, `Company`, `UploadIntent` models/migrations, permissions and account-creation lifecycle.
3. Implement profile selectors/services, upload signing/verification, `/candidates/me`, `/companies/me`, `/uploads/signature`, and backend tests.
4. Update demo seeding, `.env.example`/email development config, and run backend checks.
5. Add frontend types, Zod validation, `FileUpload`, `TagInput`, `ConfirmDialog`, UI primitives and Next image config.
6. Build candidate/recruiter profile pages, forms, navigation and auth-cache updates.
7. Run full backend/frontend verification and live Cloudinary manual checks; update `docs/project_plan.md` and add the Step 4 implementation note after completion.

---

## Part 7 — Acceptance Criteria

- [x] New and legacy candidates always have a `CandidateProfile`; new and legacy recruiters always have a `Company` with a one-time initial balance of 3 credits.
- [x] Company `credit_balance` can never be negative (DB constraint), and profile endpoints cannot change credits, status or owner.
- [x] `/candidates/me` is candidate-only, `/companies/me` is recruiter-only, and admins cannot use self-service profile endpoints; demo accounts are read-only.
- [x] Candidate profile supports avatar, headline, bio, skills, experience, links and resume; company profile supports logo, name, website, industry, size and description.
- [x] Profile fields and arrays are validated server-side and in the frontend with matching rules.
- [x] `POST /uploads/signature` creates an owned, purpose-limited, expiring upload intent and returns only public signed upload parameters; the API secret never leaves the backend.
- [x] Browser uploads go directly to Cloudinary with progress and preview; the JWT is never sent to Cloudinary.
- [x] Uploaded assets are verified via Cloudinary before attach; wrong owner/purpose, expired/reused intents, invalid type/format, oversize files and mismatched assets are rejected.
- [x] Avatars/logos are delivered as public images; resumes are private and delivered only through short-lived signed URLs; profile responses expose no Cloudinary public IDs or upload IDs.
- [x] Replaced/removed assets are cleaned up best-effort after the database commit.
- [x] Profile mutations through the catch-all BFF route enforce the same-origin check.
- [x] `/dashboard/profile` and `/recruiter/profile` have loading states, responsive accessible forms, demo read-only states and working navigation in `AppShell`.
- [x] Name updates refresh the shell/session cache immediately.
- [x] All backend checks/tests (Ruff, pytest, mypy, migrations, schema) and frontend lint/typecheck/build pass.
- [x] `docs/project_plan.md` and implementation notes are updated after implementation.

---

## Deferred / Out of Scope

- Credit ledger, Stripe payments and credit mutations (Step 7).
- Problem statement image uploads and test case management (Step 5; can reuse the upload-intent/adapter).
- Notifications and email triggers from later steps (Step 12).
- Admin company/user moderation and restore flows (Step 13).
- Vitest/Playwright test infrastructure and full E2E suites (Step 16).
