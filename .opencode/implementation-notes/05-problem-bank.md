# Step 5 — Problem Bank (`05-problem-bank`)

> Status: implemented.
> References: `developer-assessment-platform-requirement.md` (§3.1, §4, §5.1, §6, §7, §8, §10.1–10.2, §11, §12, §13, §14, §16), `docs/project_plan.md`, `docs/step5_plan.md`.

## Summary

Recruiters now have a company-scoped problem bank supporting coding, MCQ (single and multiple answer) and written problems. Each problem carries difficulty, points, normalized global tags and optional statement images. Coding problems store constraints, allowed languages, per-language starter code, time/memory limits and inline test cases (sample vs hidden with weights); MCQ problems store ordered options with correct-answer flags. All list/detail inputs use strict validation, soft delete hides problems by default, suspended companies cannot mutate, demo recruiters are read-only, other companies' resources return `404`, and the demo recruiter is seeded with five sample problems. The frontend adds a URL-synced `/recruiter/problems` list and a type-aware create/edit form at `/recruiter/problems/new?id=`.

## Scope Documented

### Backend (`devscore_backend/`)

- **Models and migrations**
  - `Tag` in `apps/problems/models.py` — global canonical label, `name` max 50, case-insensitive `UniqueConstraint(Lower("name"), name="tag_name_ci_unique")`, ordered by name.
  - `Problem(SoftDeleteModel)` — `company` FK (`related_name="problems"`), `type` (`coding` / `mcq` / `written`), `title`, `statement`, `constraints`, `difficulty` (`easy` / `medium` / `hard`, default `medium`), `points` with positive `CheckConstraint`, coding fields (`allowed_languages`, `starter_code`, `time_limit_ms`, `memory_limit_mb`), MCQ `allow_multiple_answers`, `statement_images` JSON list of Cloudinary public IDs, and M2M `tags`. Indexes on `(company, type)`, `(company, difficulty)`, `(company, deleted_at)`; default ordering newest first.
  - `MCQOption(UUIDModel)` — `problem` FK (`related_name="options"`), `text` (max 1000), `is_correct`, `order`; unique `(problem, order)` and non-negative order constraint; ordered by `order`.
  - `TestCase(TimeStampedModel)` — `problem` FK (`related_name="test_cases"`), `input` (blank allowed), `expected_output`, `is_sample` (indexed), `weight` (positive, default 1); ordered by `created_at, id`. Hidden from candidates by default because only recruiter endpoints exist.
  - Admin registrations for `Problem`, `Tag`, `MCQOption`, `TestCase` in `apps/problems/admin.py`.
  - Migrations: `apps/problems/migrations/0001_initial.py` and `apps/core/migrations/0002_alter_uploadintent_purpose.py` (adds `problem_image` purpose choice).
  - `"apps.problems"` added to `LOCAL_APPS`; `apps.problems.urls` included in `devscore_backend/devscore_backend/api_urls.py` before the API catch-all.
- **Problem statement images**
  - `UploadIntent.Purpose.PROBLEM_IMAGE = "problem_image"` in `apps/core/models.py`.
  - `apps/core/uploads.py` maps `problem_image` to the recruiter role with public `image/upload` delivery, JPG/JPEG/PNG/WebP up to `UPLOAD_MAX_IMAGE_BYTES` (2 MB), reusing the existing intent creation and server-side verification helpers.
  - Problem create/update accepts write-only `image_upload_ids` (max 5 unique UUIDs). Intents are verified against the Cloudinary Admin API outside the transaction, locked/re-checked and consumed inside `transaction.atomic()`. Responses expose only `images: [{ "url": "..." }]` — never public IDs or upload IDs.
  - On PATCH, sending `image_upload_ids` replaces the entire image list (an empty list clears it); old public IDs are scheduled for best-effort deletion via `transaction.on_commit`. Omitting `image_upload_ids` keeps existing images.
  - Serialization happens inside the transaction so a URL/serialization failure rolls back the image replacement and intent consumption.
- **Permissions and scoping**
  - All endpoints require `IsAuthenticated` + `IsRecruiterSelf` (exact `role == "recruiter"`, no staff/admin bypass). Unsafe methods additionally require `IsNotDemo`.
  - Every selector filters by `company` resolved through `get_or_create_company_for_owner(request.user)`; foreign company problems and mismatched problem/test-case IDs return `404`.
  - Mutations on a suspended company (`status != active`) return `403` with `"Your company account is suspended. Contact support to make changes."`; reads remain available.
  - Unknown/protected fields are rejected via `StrictInputSerializerMixin` (`id`, `company`, `deleted_at`, timestamps, `images`, `statement_images`, counts).
  - Problem `type` is immutable on PATCH (`"Problem type cannot be changed after creation."`); type-inappropriate fields are rejected (`"Only allowed for coding problems."` / `"Only allowed for MCQ problems."`).
- **Validation limits and rules**
  - Common: `title` nonblank ≤200, `statement` nonblank ≤10000, `constraints` ≤5000, `difficulty` choices (default medium), `points` integer 1–1000, `tags` ≤20 (each trimmed/collapsed whitespace, ≤50, deduped case-insensitively, reused case-insensitively).
  - Coding: `allowed_languages` nonempty subset of `python|javascript|java|cpp` with no duplicates; `starter_code` map keys must be selected languages and values ≤10000; `time_limit_ms` 100–10000 (default 2000); `memory_limit_mb` 16–512 (default 256); inline `test_cases` ≤50 where `input` ≤5000 (may be blank), `expected_output` nonblank ≤5000, `is_sample` default false, `weight` 1–100 (default 1).
  - MCQ: `options` required on create, 2–10 items (text nonblank ≤1000, boolean `is_correct`); single-answer requires exactly one correct option; multiple-answer requires at least one; inline `options` on PATCH replaces all options atomically and validates against the resulting `allow_multiple_answers`.
  - Written: common fields only; coding/MCQ/test-case fields rejected.
  - List query params are validated explicitly: unknown keys and invalid values return `400` field errors; blank `search` is allowed.
  - Nested option/test-case list failures are flattened under `options` / `test_cases` by `apps/core/exceptions.py` as `{ "option/test_cases": [message] }` with prefixed item messages (e.g. `"Option 1: text: ..."`, `"Test case 1: expected_output: ..."`).
- **Endpoints** (under `/api/v1/`, no trailing slash, standard envelope, `Cache-Control: no-store`)
  - `GET /problems` — paginated company-scoped list (`{ items, meta: { page, limit, total, totalPages } }`). Query: `search` (title/statement/tag name, case-insensitive), `type`, `difficulty`, `tag` (UUID), `sortBy` (`createdAt|updatedAt|title|points`), `order` (`asc|desc`), `page`, `limit` (1–100, default 10). Tags and counts are annotated/prefetched; title sort is case-insensitive.
  - `POST /problems` — create coding/MCQ/written problem (`201`, `"Problem created."`), accepting inline `options`, inline `test_cases`, and `image_upload_ids`.
  - `GET /problems/:id` — owned non-deleted detail (`"Problem retrieved."`): common fields, type-specific settings, tags, options (including `is_correct`, `order`), test cases (including `is_sample`, `weight`), `images`, and counts.
  - `PATCH /problems/:id` — partial update (`"Problem updated."`), validating the resulting problem; inline `options`/`test_cases`/`tags`/`image_upload_ids` replace those collections atomically; `type` changes rejected.
  - `DELETE /problems/:id` — soft delete (`"Problem deleted."`, data `{}`), hidden from list, detail and test-case access.
  - `POST /problems/:id/test-cases` — add test case to a coding problem (`201`, `"Test case created."`); rejected on non-coding problems; enforces the 50-case maximum.
  - `PATCH /problems/:id/test-cases/:caseId` — partial update of `input`, `expected_output`, `is_sample`, `weight` (`"Test case updated."`).
  - `DELETE /problems/:id/test-cases/:caseId` — hard delete (`"Test case deleted."`, data `{}`).
  - `GET /tags` — global tags sorted case-insensitively and bounded to 500, returned as an array (not paginated).
- **Demo seed**
  - `seed_demo_users` now idempotently seeds five problems for the demo recruiter's company using `Problem.all_objects.get_or_create(company, title)` (and only creates tags/options/test cases when the problem is newly created): two coding problems (`Two Sum`, `Balanced Brackets`) with sample and hidden weighted test cases, two MCQ problems (single-answer `HTTP Status Codes`, multiple-answer `SQL JOIN Types`), and one written problem (`Design a Rate Limiter`), all tagged.
- **Tests**
  - `apps/problems/tests/test_models.py` — defaults, positive points/weight constraints, soft-delete manager behavior, tag case-insensitive uniqueness and ordering, option order uniqueness/non-negative constraint, cascade behavior.
  - `apps/problems/tests/test_problems_api.py` — permissions/demo/suspended/company isolation, CRUD for all types, type validation and immutability, protected/unknown fields, tag normalization/reuse, list contract/filter/sort/pagination/invalid query params, soft delete, detail visibility, demo seed idempotency.
  - `apps/problems/tests/test_problem_images.py` — signature policy by role, declaration validation, verified attach, foreign/wrong-purpose/expired/consumed/duplicate/unknown/too-many intents, verification/metadata failures and rollback, upstream `502`/unconfigured `503`, non-coding images, replace/clear/keep/cleanup behavior.
  - `apps/problems/tests/test_test_cases_api.py` — add/patch/delete, defaults, sample/hidden, validation, non-coding rejection, 50-case cap, foreign company `404`.

### Frontend (`devscore_frontend/`)

- **Shared infrastructure**
  - `src/components/shared/search-input.tsx` — accessible search input with clear button.
  - `src/components/shared/pagination.tsx` — previous/next plus page summary using `PaginationMeta`.
  - `src/hooks/useDebounce.ts` — debounced value hook (300 ms search).
  - `src/hooks/useUrlFilters.ts` — reads/writes URL query params via `useSearchParams` + `router.replace(..., { scroll: false })`, preserving unrelated params; `setParams(updates, { resetPage })` and `clearParams(keys)`.
  - `TagInput` extended with clickable `suggestions?: string[]` (deduped/filtered case-insensitively against current tags).
  - `src/types/api.ts` extracts `PaginationMeta`; `src/types/profile.ts` adds `"problem_image"` to `UploadPurpose`.
- **Types, validation and query helpers**
  - `src/types/problem.ts` — problem/tag/option/test-case types, constants/limits, filter types, payload types.
  - `src/lib/validations/problem.ts` — Zod form schema (`problemFormSchema`) mirroring backend rules via `superRefine`, with numeric fields held as strings and validated as whole numbers; container issues attached at `options` / `test_cases` matching backend flattened errors; `dedupeProblemTags`, `normalizeProblemTag`, `buildProblemPayload` (type-specific payload with trimmed title/option text, deduped tags, numeric conversions, starter map restricted to selected languages, and inline `test_cases` for coding).
  - `src/lib/problem-query.ts` — default filters, sanitizing parser (`parseProblemListFilters`), serializer (`buildProblemListPath`), search-param builder and `hasActiveProblemFilters`.
- **Problem list — `/recruiter/problems`**
  - Server page (`src/app/(protected)/recruiter/problems/page.tsx`, `metadata`, sibling `loading.tsx`) awaits Next 16 async `searchParams`, sanitizes filters, fetches `/problems?...`, `/tags` and `/users/me` in parallel via `serverFetch`, redirects to `/login?next=/recruiter/problems` on `401`, shows header plus “New problem” action (disabled for demo) and the demo read-only banner, and passes initial data/filters/tags into `ProblemsList`.
  - `ProblemsList` (`use client`) keeps filters in the URL with debounced search synced back to the URL, uses TanStack Query with key `["problems", queryPath]`, `initialData` only for the initial path and `keepPreviousData` for page/filter changes. Filter bar: search, type, difficulty, tag, sort by, order, clear filters.
  - Table columns: title (edit link), type badge, difficulty badge, points, tags, cases/options summary, updated date (UTC), and Edit/Delete actions (Delete disabled for demo). Delete uses `ConfirmDialog`, `DELETE /problems/:id`, success/error toasts, step-back on deleting the last item of a later page and invalidation of `["problems"]`.
  - Distinct states: loading skeleton, error banner with retry, empty bank, no-matches for active filters, out-of-range page with go-to-first-page, and in-flight updating indicator; `Pagination` wired to `meta`.
- **Create/edit problem — `/recruiter/problems/new?id=`**
  - Server page (`src/app/(protected)/recruiter/problems/new/page.tsx`, `metadata`, sibling `loading.tsx`) reads `id` from async `searchParams`, validates it as a UUID (`notFound()` otherwise), fetches `/problems/:id` + `/tags` + `/users/me` in edit mode or `/tags` + `/users/me` in create mode, handles `401` with an encoded `next` redirect and `404` with `notFound()`, and renders the demo read-only banner.
  - `ProblemForm` (`use client`) uses `@tanstack/react-form` + `problemFormSchema`:
    - Common fields: type (editable on create, disabled on edit with “Problem type cannot be changed after creation.”), title, statement (with character counters), difficulty, points, tags with suggestions from `/tags`, and statement images.
    - Coding section: constraints, time/memory limits, allowed-language checkboxes (toggling a language adds/removes its starter-code entry), per-language monospace starter-code textareas, and `TestCasesEditor` (add/remove, visibility select “Sample (visible in Run)” / “Hidden (judge only)”, weight, input/expected output, sample/hidden counts).
    - MCQ section: `allow_multiple_answers` switch (switching to single-answer keeps only the first correct option selected), and `McqOptionsEditor` (add/remove/reorder options, radio controls for single-answer or checkboxes for multiple-answer, required/max text, validation error display).
    - Written section: common fields only.
    - Statement images: `StatementImagesEditor` renders saved images with a remove-current-images action (with Undo), per-slot `FileUpload` with `purpose="problem_image"` and image mode, and blocks submit while any slot has no completed upload ID. On save, completed upload IDs are sent as `image_upload_ids` (replacing the full image set) or `[]` when clearing; otherwise the field is omitted to keep existing images. After an edit save, current images and form values reset from the server response.
    - Submit: `POST /problems` (create) shows `"Problem created."`, invalidates `["problems"]`, and navigates to `/recruiter/problems`; `PATCH /problems/:id` (edit) shows `"Problem updated."`, resets the form from the response, shows an inline saved status and invalidates `["problems"]`. `type` is omitted on PATCH.
    - Error handling: `ApiError` fields mapped with `mapApiErrors`; server errors displayed inline (including flattened `options`/`test_cases`/`image_upload_ids`), `non_field_errors` shown above actions, and toast feedback uses a friendly message for generic `"Validation failed"`; submit is disabled while pending or invalid; demo accounts see disabled fields and a back link instead of save actions.
- **Navigation**
  - `AppShell` recruiter navigation adds `Problems` (`/recruiter/problems`, `BookOpen` icon) between Overview and Profile.

## Third-Party Packages Used

- **New in this step (backend):** none.
- **New in this step (frontend):** none. Reuses existing `@tanstack/react-form`, `@tanstack/react-query`, `zod`, `sonner`, `lucide-react`, `next/image`, and Next.js App Router.

## Request and Data Flow

```text
/recruiter/problems (Server Component)
    -> await searchParams -> parseProblemListFilters (drops/sanitizes unknown values)
    -> parallel serverFetch: /problems?... , /tags , /users/me (cookie auth via BFF)
    -> 401 -> redirect /login?next=/recruiter/problems
    -> ProblemsList (client):
         URL params -> filters -> debounced search -> router.replace
         TanStack Query ["problems", queryPath] -> apiClient -> BFF -> GET /api/v1/problems
         Delete -> ConfirmDialog -> apiClient DELETE /problems/:id -> toast -> invalidate ["problems"]

/recruiter/problems/new?id= (Server Component)
    -> await searchParams.id -> UUID check (else notFound)
    -> edit: parallel serverFetch /problems/:id , /tags , /users/me (404 -> notFound)
    -> create: parallel serverFetch /tags , /users/me
    -> ProblemForm (client):
         submit -> Zod validation -> buildProblemPayload
         pending image uploads checked; FileUpload already signed + uploaded directly to Cloudinary
         completed image_upload_ids included only when replacing/clearing images
         create: POST /problems -> toast -> invalidate ["problems"] -> router.push(/recruiter/problems)
         edit:   PATCH /problems/:id (type omitted) -> update images + form.reset(server data)
                 -> inline saved banner + toast -> invalidate ["problems"]
         ApiError -> mapApiErrors -> inline field/section errors + toast
```

## API Testing (Postman)

Base URL: `http://localhost:8000` (or `API_URL`). All endpoints are under `/api/v1` with **no trailing slash**. Obtain a recruiter token with `POST /api/v1/auth/login` or `POST /api/v1/auth/demo-login` (demo reads only). Send `Authorization: Bearer <access>` and `Content-Type: application/json` where a body is used. No Postman collection exists in the repository.

### GET /api/v1/problems
Auth: recruiter (demo allowed).
Query: `search`, `type`, `difficulty`, `tag` (UUID), `sortBy=createdAt|updatedAt|title|points`, `order=asc|desc`, `page`, `limit` (1–100).
Success (200):
```json
{
  "success": true,
  "message": "Operation successful",
  "data": {
    "items": [
      {
        "id": "uuid",
        "title": "Two Sum",
        "type": "coding",
        "difficulty": "easy",
        "points": 100,
        "tags": [{ "id": "uuid", "name": "arrays" }],
        "option_count": 0,
        "test_case_count": 4,
        "sample_test_case_count": 2,
        "hidden_test_case_count": 2,
        "created_at": "2026-12-25T10:00:00Z",
        "updated_at": "2026-12-25T10:00:00Z"
      }
    ],
    "meta": { "page": 1, "limit": 10, "total": 1, "totalPages": 1 }
  }
}
```
Errors: `400` invalid/unknown query params, `401` unauthenticated, `403` non-recruiter (demo recruiters are allowed to read).

### POST /api/v1/problems
Auth: recruiter, non-demo, active company.
Coding body example:
```json
{
  "type": "coding",
  "title": "Two Sum",
  "statement": "Return the indices of the two numbers that add up to target.",
  "constraints": "2 <= nums.length <= 10^4",
  "difficulty": "easy",
  "points": 100,
  "tags": ["arrays", "hash-table"],
  "allowed_languages": ["python", "javascript"],
  "starter_code": { "python": "def two_sum(nums, target):\n    pass\n" },
  "time_limit_ms": 2000,
  "memory_limit_mb": 256,
  "test_cases": [
    { "input": "[2,7,11,15]\n9", "expected_output": "[0,1]", "is_sample": true, "weight": 1 },
    { "input": "[3,3]\n6", "expected_output": "[0,1]", "is_sample": false, "weight": 2 }
  ],
  "image_upload_ids": ["uuid-from-signature"]
}
```
MCQ body example:
```json
{
  "type": "mcq",
  "title": "HTTP Status Codes",
  "statement": "Which status code means Not Found?",
  "difficulty": "easy",
  "points": 50,
  "tags": ["web", "http"],
  "allow_multiple_answers": false,
  "options": [
    { "text": "200 OK", "is_correct": false },
    { "text": "404 Not Found", "is_correct": true }
  ]
}
```
Written body uses only common fields (`type: "written"`, `title`, `statement`, `difficulty`, `points`, `tags`, optional `image_upload_ids`).
Success (201): full detail envelope with `message: "Problem created."` (including `images: [{ "url": "..." }]`).
Errors: `400` field/nested validation, protected/unknown fields, type mismatch, intent errors (`image_upload_ids`), `401`, `403` wrong role/demo/suspended, `502`/`503` Cloudinary failures.

### GET /api/v1/problems/:id
Auth: recruiter (demo allowed). Success (200): detail with `statement`, `constraints`, `allowed_languages`, `starter_code`, time/memory limits, `allow_multiple_answers`, `tags`, `options` (`id`, `text`, `is_correct`, `order`), `test_cases` (`id`, `input`, `expected_output`, `is_sample`, `weight`), `images`, counts and timestamps; `message: "Problem retrieved."`.
Errors: `401`, `403`, `404` missing/deleted/other company.

### PATCH /api/v1/problems/:id
Auth: recruiter, non-demo, active company.
Body: any subset of create fields except changing `type`; inline `options`/`test_cases`/`tags` replace those collections atomically; `image_upload_ids` replaces the full image set (`[]` clears, omit to keep).
Success (200): updated detail, `message: "Problem updated."`.
Errors: `400` (`"Problem type cannot be changed after creation."`, validation/protected fields), `401`, `403` wrong role/demo/suspended, `404`, `502`/`503`.

### DELETE /api/v1/problems/:id
Auth: recruiter, non-demo, active company.
Success (200): `{ "success": true, "message": "Problem deleted.", "data": {} }`; sets `deleted_at` (soft delete), problem hidden from default queries.
Errors: `401`, `403`, `404`.

### POST /api/v1/problems/:id/test-cases
Auth: recruiter, non-demo, active company. Coding problems only.
Body example: `{ "input": "1 2\n", "expected_output": "3\n", "is_sample": true, "weight": 1 }` (all optional except `expected_output`).
Success (201): test case object, `message: "Test case created."`.
Errors: `400` validation / non-coding problem / 50-case limit, `401`, `403`, `404`.

### PATCH /api/v1/problems/:id/test-cases/:caseId
Auth: recruiter, non-demo, active company.
Body: any subset of `input`, `expected_output`, `is_sample`, `weight`.
Success (200): updated test case, `message: "Test case updated."`.
Errors: `400`, `401`, `403`, `404` (foreign company/problem-case mismatch).

### DELETE /api/v1/problems/:id/test-cases/:caseId
Auth: recruiter, non-demo, active company.
Success (200): `{ "success": true, "message": "Test case deleted.", "data": {} }` (hard delete).
Errors: `401`, `403`, `404`.

### GET /api/v1/tags
Auth: recruiter (demo allowed).
Success (200): `data` is an array `[{ "id": "uuid", "name": "arrays" }]` sorted case-insensitively (max 500), `message: "Tags retrieved."`.
Errors: `401`, `403`.

### POST /api/v1/uploads/signature (problem images)
Auth: recruiter, non-demo. Body:
```json
{
  "purpose": "problem_image",
  "filename": "diagram.png",
  "content_type": "image/png",
  "size_bytes": 512000
}
```
Success (201): `upload_id`, `upload_url`, `fields`, `expires_at` (same flow as Step 4). Upload the file directly to Cloudinary, then pass `upload_id` in `image_upload_ids` when creating/updating a problem.
Errors: `400` invalid declaration, `401`, `403` wrong role/demo, `429` throttle, `502`/`503` Cloudinary failures.

Test order: login as verified non-demo recruiter → `GET /problems` → `POST /problems` (coding with inline test cases, MCQ, written) → `GET /problems/:id` → `PATCH` (tags/options/test cases/type rejection) → test-case endpoints → `GET /tags` → signature + Cloudinary upload + attach image → `DELETE /problems/:id` → verify `404` afterward. Demo recruiter: GET list/detail/tags succeed; POST/PATCH/DELETE and signature return `403`.

## Environment Variables Added

- None. Problem images reuse the existing `CLOUDINARY_URL` and upload tuning variables (`UPLOAD_MAX_IMAGE_BYTES`, `UPLOAD_INTENT_TTL_MINUTES`, etc.). No new frontend environment variables.

## Acceptance Criteria Status

- [x] Recruiters can create, list, view, edit and soft-delete problems scoped to their own company.
- [x] Coding, MCQ (single and multiple answer) and Written problems are supported with type-specific fields and validation.
- [x] Coding problems support constraints, allowed languages, per-language starter code, time/memory limits, and sample/hidden test cases with weights.
- [x] MCQ problems support ordered options with correct-answer flags; options are saved inline and replaced atomically.
- [x] Tags are normalized, case-insensitively reused, attached to problems and listed via `/tags`.
- [x] Test cases can be added, edited and removed through `/problems/:id/test-cases` endpoints; hidden vs sample is explicit; inline `test_cases` on problem create/update replaces all cases atomically.
- [x] List supports search, type/difficulty/tag filters, sorting and pagination with standard meta and validation.
- [x] Candidates, admins and unauthenticated users cannot access recruiter problem endpoints; demo recruiters are read-only; other companies' resources return `404`.
- [x] Soft-deleted problems are hidden by default and retain `deleted_at` for later admin restore.
- [x] Suspended companies can read but receive `403` on problem mutations.
- [x] Problem statement images work end to end through the existing upload-intent flow; responses expose URLs only.
- [x] Demo recruiter has five seeded sample problems with tags, options and test cases, seeded idempotently.
- [x] `/recruiter/problems` has URL-synced filters, loading/empty/no-match/out-of-range/error states and pagination.
- [x] `/recruiter/problems/new?id=` creates and edits all three problem types with Zod rules matching backend validation and field/nested error mapping.
- [x] Navigation includes Problems for recruiters; `/recruiter/*` route protection and BFF origin checks remain effective.
- [x] All backend checks/tests (Ruff, pytest, mypy, migrations, schema) and frontend lint/typecheck/build pass.
- [x] Implementation notes and `docs/project_plan.md` are updated after implementation.

## Known Gaps and TODOs

- **Statement image edit semantics are replacement-only on the frontend.** Problem responses intentionally omit image IDs/public IDs, so the UI cannot combine retained existing images with newly uploaded slots; uploading new images replaces the entire set, and removing existing images clears it (both can be done, with existing removal + new uploads simply replacing the set). If partial image management is needed later, add an opaque per-image identifier to responses or a dedicated image endpoint.
- **No live Cloudinary verification was run manually in this environment.** Problem image tests mock the Admin API and adapter; verify real signing/upload/attach/deletion with a configured `CLOUDINARY_URL` in a running environment.
- **Frontend uses inline problem writes** (`options`, `test_cases`, `image_upload_ids`) rather than the dedicated test-case endpoints for form saves; the dedicated endpoints exist and are tested for future granular flows (e.g. Step 6/10 tooling). Partial-failure reconciliation through those endpoints is therefore not needed in the form.
- **No publish-time validation yet.** Drafts may have zero test cases or zero sample/hidden cases; Step 6 assessment publishing will enforce coding sample + hidden requirements and snapshot problems.
- **Suspended-company enforcement was added only to problem mutations.** Existing profile mutation endpoints still do not check `Company.status`; that is prior-step debt noted in the Step 5 review.
- **No admin problem access.** Exact-recruiter permissions deny staff/admin; admin viewing/moderation/restore belongs to Step 13.
- **No frontend unit/E2E tests yet** (Step 16); verification here is lint, typecheck, production build and backend API tests.

## Testing

- `.\venv\Scripts\python.exe devscore_backend\manage.py check` — passed (no issues).
- `.\venv\Scripts\python.exe devscore_backend\manage.py makemigrations --check --dry-run` — no changes detected.
- `.\venv\Scripts\python.exe -m pytest devscore_backend` — 418 passed (includes 188 new problem-bank tests: 12 model, 122 problems API, 20 problem images, 34 test cases).
- `.\venv\Scripts\ruff.exe check devscore_backend` — all checks passed.
- `cd devscore_backend; ..\venv\Scripts\mypy.exe apps devscore_backend --config-file pyproject.toml` — success, no issues in 82 source files.
- `.\venv\Scripts\python.exe devscore_backend\manage.py spectacular --file NUL --validate` — 0 errors (1 pre-existing `role` enum naming warning).
- Frontend (`devscore_frontend/`): `npm run lint`, `npm run typecheck`, `npm run build` — all passed; build includes `/recruiter/problems` and `/recruiter/problems/new` (28 static/dynamic routes generated).
- Manual live smoke testing of the new problem UI against `runserver`/`next start` was not performed in this session beyond the automated checks above.
