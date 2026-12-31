# Step 6 — Assessments (`06-assessments`)

> Status: implemented.
> References: `developer-assessment-platform-requirement.md` (§3.1, §4, §5.1, §5.5, §6, §7, §8, §10.1–10.2, §11, §12, §13, §16), `docs/project_plan.md`, `docs/step6_plan.md`.

## Summary

Recruiters can now build timed assessments from their company's problem bank, set a pass mark and shuffle rules, review publish checks, and publish an assessment. Publishing validates the assessment (at least one question, positive duration, `1 <= pass_mark <= total_points`, live owned non-deleted source problems, coding problems with both sample and hidden test cases, valid MCQ options), captures a full snapshot of every problem's recruiter-facing content, locks the assessment and writes an audit entry. The strict linear lifecycle is `DRAFT → PUBLISHED → CLOSED → ARCHIVED`; only drafts can be edited, have questions replaced, or be soft-deleted, and any duplicate creates a new draft copying details, questions, points, order and snapshots. Any status can be duplicated; republishing a duplicated draft refreshes its snapshots from the current live problem bank.

A minimal append-only `apps.audit` app (`AuditLog`, `record_audit`, read-only Django admin) records create, delete, publish, close, archive and duplicate actions with actor, target, compact before/after summaries and IP. The demo recruiter is idempotently seeded with a published `"Full-Stack Screening"` assessment built from four demo problems through the real services.

The frontend adds a URL-synced `/recruiter/assessments` list, a 5-step builder at `/recruiter/assessments/new` (and `?id=` for draft editing) with progressive draft persistence, and `/recruiter/assessments/[id]` detail with full question content and status-dependent actions. Demo accounts are read-only throughout.

## Scope Documented

### Backend (`devscore_backend/`)

- **Shared foundations**
  - `apps/core/exceptions.py` — promoted `Conflict` (HTTP 409) into the core shared exception module; `apps/accounts/services.py` imports it from there so existing imports keep working. The core exception handler formats `409` with message `"Conflict"` unless the exception carries a detail string.
  - `apps/companies/services.py` — added `ensure_company_active(company)` (`PermissionDenied` with `"Your company account is suspended. Contact support to make changes."` when `status != active`) and reused it in `apps/problems/services.py` and the new assessment services.
  - `apps/problems/services.py` — `update_problem` checks removed statement-image public IDs against `statement_image_ids_referenced_in_snapshots(...)` before scheduling Cloudinary deletion; referenced images are skipped, unreferenced ones are still deleted best-effort.
  - `devscore_backend/devscore_backend/settings/base.py` — added `"apps.audit"` and `"apps.assessments"` to `LOCAL_APPS`.
  - `devscore_backend/devscore_backend/api_urls.py` — included `apps.assessments.urls` under `/api/v1/` before the catch-all.
- **`apps.audit`**
  - `AuditLog(TimeStampedModel)` in `apps/audit/models.py` — `actor` (nullable `SET_NULL` FK to `AUTH_USER_MODEL`), `action` (max 100, indexed), `target_type` (max 50, indexed), `target_id` (UUID, indexed), `before` / `after` JSON dicts, `ip` (max 45, blank allowed); ordered `-created_at, -id`; index on `(target_type, target_id)`.
  - `record_audit(...)` in `apps/audit/services.py` — normalizes unauthenticated actors to `None`, copies summaries, truncates IP to 45 characters and creates the row.
  - `apps/audit/admin.py` — read-only `AuditLogAdmin` (`has_add/change/delete_permission` return `False`).
  - Migration `apps/audit/migrations/0001_initial.py`.
- **Assessments models** (`apps/assessments/models.py`, migration `0001_initial.py`)
  - `Assessment(SoftDeleteModel)` — UUID PK plus timestamps from `core`; `company` FK (`related_name="assessments"`), `title` (max 200), `instructions` (max 10000, blank), `duration_minutes` (default 60), `pass_mark` (default 0), `shuffle_questions` / `shuffle_options` (default `False`), `status` (`draft` / `published` / `closed` / `archived`, default `draft`, indexed), `published_at`, `closed_at`, `archived_at`. Indexes on `(company, status)` and `(company, deleted_at)`; check constraints `duration_minutes > 0` and `pass_mark >= 0`; default ordering `-created_at`.
  - `AssessmentQuestion(TimeStampedModel)` — UUID PK plus timestamps; `assessment` FK (`related_name="questions"`, cascade), `problem` FK (`on_delete=PROTECT`, `related_name="assessment_questions"`), `order`, `points`, `snapshot` JSON dict (default `{}`). Unique `(assessment, order)`; `order >= 0` and `points > 0` check constraints; ordered by `order, id`.
  - Admin registrations for both models in `apps/assessments/admin.py`.
- **Validation and bounds** (`apps/assessments/serializers.py`)
  - Strict create/update question serializers use `StrictInputSerializerMixin`: protected assessment fields (`id`, `company`, `status`, timestamps, `deleted_at`, `question_count`, `total_points`, `questions`) return `"This field cannot be changed."`; unknown fields return `"Unknown field."`.
  - Assessment create fields: `title` nonblank ≤200 (trimmed), `instructions` ≤10000 preserving whitespace/newlines (default `""`), `duration_minutes` 1–1440 (default 60), `pass_mark` 0–1,000,000 (default 0), `shuffle_questions` / `shuffle_options` booleans (default `False`). Update is partial with the same bounds.
  - `PUT questions`: body must contain `questions` as a JSON list (max 100 items). Each item accepts only `problem_id` (UUID, required) and optional `points` (1–1000; defaults to the source problem's `points` when omitted). Duplicate problem IDs, non-object items, unknown/protected item fields and invalid values produce flattened `questions` field errors prefixed `Question N: ...`.
  - List query is validated against an allowlist; unknown query params return `400` with `{ "field": "param", "message": "Unknown query parameter." }`. `search` ≤200 (trimmed, blank allowed), `status` choices, `sortBy` in `createdAt|updatedAt|title|durationMinutes|passMark` (default `createdAt`), `order` in `asc|desc` (default `desc`), `page` ≥1 (default 1), `limit` 1–100 (default 10).
  - Mutation-only endpoints (`publish`, `close`, `archive`, `duplicate`) reject unknown body keys on the request (`"Unknown field."`) and base64/other non-object payloads (`"This endpoint does not accept a request body."`); an empty `{}` body (or no body) is accepted.
- **Selectors** (`apps/assessments/selectors.py`)
  - All reads filter by company and use `Assessment.objects` (soft-deleted rows hidden); invalid/missing/foreign IDs raise `NotFound("Assessment not found.")`.
  - List annotations provide `question_count` and `total_points`; search is case-insensitive on `title` or `instructions`; `status` filter; title sort is case-insensitive; other sorts use stable tie-breakers.
  - Live problem content (`build_problem_content_from_live`) and frozen snapshots (`build_problem_content_from_snapshot`) both produce the same recruiter-facing content shape: `id, title, type, statement, constraints, difficulty, points, allowed_languages, starter_code, time_limit_ms, memory_limit_mb, allow_multiple_answers, tags, options, test_cases, images, option_count, test_case_count, sample_test_case_count, hidden_test_case_count`. Output test cases expose `{input, expected_output, is_sample, weight}` (no IDs); snapshots expose image `{url}` only (no public ID or `captured_at`); MCQ options include `id`, `text`, `is_correct`, `order`.
  - `build_question_output` serves live content (`source: "live"`) for draft questions with empty snapshots and snapshot content (`source: "snapshot"`) whenever a question carries a snapshot (published/closed/archived assessments and duplicated drafts). `statement_image_ids_referenced_in_snapshots` backs the image-deletion guard.
- **Services and state machine** (`apps/assessments/services.py`)
  - All mutations run inside `transaction.atomic()`, lock the company row (`ensure_company_active` re-check), lock the assessment row for update, and return fresh serialized detail.
  - Create → `DRAFT`, audit `assessment.created` (`after` title/status/duration/pass_mark). Update → draft only else `Conflict("Only draft assessments can be edited.")`. Delete → draft only else `Conflict("Only draft assessments can be deleted.")`; soft delete and audit `assessment.deleted` with `before` title/status/question_count and `after {"deleted": true}`.
  - `set_assessment_questions` → draft only; validates all `problem_id`s belong to the company and are not soft-deleted (`ValidationError({"questions": ["Question N: Problem not found."]})`), replaces all questions atomically with `order = index` and default points from the problem; no partial replacement on failure.
  - Publish validation (`_validate_publish`): `duration_minutes > 0`, at least one question, `pass_mark > 0` (message `"Pass mark must be greater than 0."`) and `pass_mark <= total_points` (`"Pass mark cannot exceed the total score (<total>)."`), each source problem exists/owned/not deleted, coding problems have ≥1 sample and ≥1 hidden test case, MCQ problems have 2–10 options with exactly one correct option (single-answer) or at least one correct option (multiple-answer). Errors are collected under `duration_minutes`, `questions`, `pass_mark`.
  - `publish_assessment` → only from `DRAFT` else `Conflict("Assessment must be in draft status to publish.")`; locks questions (`select_for_update`) with problem tags/options/test cases prefetched, writes `build_problem_snapshot(problem)` to each question's `snapshot` (includes internal image `public_id` and `captured_at` in DB only), sets `status=PUBLISHED` and `published_at`, audits `assessment.published` with status/question counts/total points/snapshotted count.
  - `close_assessment` → only from `PUBLISHED` else `Conflict("Only published assessments can be closed.")`; sets `CLOSED` + `closed_at`; audit `assessment.closed`. `archive_assessment` → only from `CLOSED` else `Conflict("Only closed assessments can be archived.")`; sets `ARCHIVED` + `archived_at`; audit `assessment.archived`.
  - `duplicate_assessment` → allowed from any non-deleted status; creates a new `DRAFT` with copied details and copies each source question's `problem_id`, `order`, `points` and snapshot dict verbatim (duplicated drafts therefore serve snapshot content until republished); audit `assessment.duplicated` records source ID/status in `before` and new ID/status/question count in `after`.
  - Note: `create_assessment` writes an audit entry; `update_assessment` and `set_assessment_questions` do not currently write audit entries (the plan/acceptance list audit for publish/close/archive/duplicate/delete).
- **Endpoints** (`apps/assessments/views.py`, `apps/assessments/urls.py`; under `/api/v1/`, no trailing slash, standard envelope, `Cache-Control: no-store`)
  - Permissions: `IsAuthenticated` + `IsRecruiterSelf` (exact recruiter role, no admin/staff bypass); unsafe methods add `IsNotDemo`; company suspension checked on every mutation. Read methods remain allowed for demo and suspended-company recruiters.
  - `GET /assessments` — paginated company-scoped list (`"Assessments retrieved."`, `{ items, meta: { page, limit, total, totalPages } }`).
  - `POST /assessments` — create draft (`201`, `"Assessment created."`).
  - `GET /assessments/:id` — owned non-deleted detail (`"Assessment retrieved."`) including `instructions` and ordered `questions` with `source` and `problem` content.
  - `PATCH /assessments/:id` — partial update of draft (`"Assessment updated."`); non-draft → `409`.
  - `DELETE /assessments/:id` — soft-delete draft (`"Assessment deleted."`, data `{}`); non-draft → `409`.
  - `PUT /assessments/:id/questions` — atomic ordered replacement (`"Assessment questions updated."`); non-draft → `409`.
  - `POST /assessments/:id/publish` — publish draft (`"Assessment published."`); non-draft → `409`.
  - `POST /assessments/:id/close` — close published (`"Assessment closed."`); other status → `409`.
  - `POST /assessments/:id/archive` — archive closed (`"Assessment archived."`); other status → `409`.
  - `POST /assessments/:id/duplicate` — copy to new draft (`201`, `"Assessment duplicated."`).
- **Demo seed** (`apps/accounts/management/commands/seed_demo_users.py`)
  - `_seed_demo_assessment(company)` skips when an assessment with title `"Full-Stack Screening"` already exists for the company (including soft-deleted ones via `all_objects`). Otherwise it creates a 90-minute draft with pass mark 350 through `create_assessment`, attaches the four seeded demo problems in fixed title order (`Two Sum`, `HTTP Status Codes`, `SQL JOIN Types`, `Design a Rate Limiter`) with each problem's default points via `set_assessment_questions`, and publishes via `publish_assessment` (IP `"seed"`), producing real snapshots and audit rows.
- **Tests**
  - `apps/audit/tests/test_audit.py` — audit row persistence/normalization/unauthenticated actor, admin registration.
  - `apps/assessments/tests/test_models.py` — defaults, duration/pass-mark constraints, soft-delete managers, question positive points, unique order, ordering and snapshot persistence, `PROTECT` on hard problem delete vs allowed soft delete, UUID PKs.
  - `apps/assessments/tests/test_assessments_api.py` — permissions (401 unauthenticated; 403 candidate/admin), demo read-only, suspended-company mutation block/read allowance, foreign company 404 and list isolation, create defaults/strict input/bounds, long instructions preservation, draft update/protected/unknown fields, draft soft delete, list contract/search/filter/sort/order/pagination/unknown query params, delete non-draft 409, question replacement order/points/defaults/validation/atomicity/lock-after-publish, state-machine invalid transitions 409, patch after publish 409, mutation body rejection.
  - `apps/assessments/tests/test_publish_snapshots.py` — publish validations (questions, duration/pass mark, coding sample+hidden, deleted source, MCQ validation, MCQ+written acceptance), snapshot full content without exposed public IDs/internal fields, immutability after problem edit/soft delete, referenced image deletion guard, duplicate content copy + republish snapshot refresh, duplicate from every status, audit entries for assessment actions.
  - `apps/assessments/tests/test_seed.py` — `seed_demo_users` creates exactly one published demo assessment idempotently.

### Frontend (`devscore_frontend/`)

- **Types, query helpers and validation**
  - `src/types/assessment.ts` — `AssessmentStatus`/`ASSESSMENT_STATUSES`, `ASSESSMENT_SORT_FIELDS`/`AssessmentSortField`, `SortOrder` re-export, constants matching backend bounds, `AssessmentProblemContent`, `AssessmentQuestionItem`, `AssessmentListItem`, `AssessmentDetail`, create/update/question payloads, `AssessmentListFilters`, and wizard draft question shape `AssessmentQuestionDraft`.
  - `src/lib/assessment-query.ts` — `DEFAULT_ASSESSMENT_FILTERS` (`createdAt desc`, page 1, limit 10), sanitizing `parseAssessmentListFilters`, `assessmentFiltersToSearchParams`, `buildAssessmentListPath`, `hasActiveAssessmentFilters`.
  - `src/lib/validations/assessment.ts` — Zod-based details schema (title required ≤200, instructions ≤10000, duration whole number 1–1440), scoring schema (pass mark whole number 0–1,000,000, shuffle booleans), question selection schema (≤100, unique problem IDs, points whole number 1–1000; zero questions allowed so drafts can save empty), `parseWholeNumberInput`, `validateAssessmentDetails/Scoring/Questions`, and `getAssessmentPublishIssues` mirroring the client-visible publish checklist (title required, duration > 0, ≥1 question, pass mark 1..total, question points bounds, coding sample + hidden test case counts).
- **Assessment list — `/recruiter/assessments`**
  - Server page (`src/app/(protected)/recruiter/assessments/page.tsx`, `metadata`, sibling `loading.tsx` skeleton) awaits Next 16 async `searchParams`, parses/sanitizes filters, fetches `/assessments?...` and `/users/me` in parallel via `serverFetch`, redirects `401` to `/login?next=/recruiter/assessments`, renders the header with “New assessment” action (disabled for demo), the demo read-only banner, and `<AssessmentsList>`.
  - `src/components/modules/assessments/assessments-list.tsx` (`use client`) — URL-synced filters through `useUrlFilters`, debounced search (300 ms), TanStack Query key `["assessments", queryPath]` with `initialData` for the initial path and `keepPreviousData`; filter bar search/status/sort by/order/clear; table columns title (detail link), status badge, questions count, scoring (total points + pass mark), duration, shuffle flags, updated date (UTC) and actions View / Duplicate / Delete (draft only).
  - Mutations: duplicate calls `POST /assessments/:id/duplicate` with `{}` and navigates to the new draft's detail page; delete calls `DELETE /assessments/:id`, steps back a page when deleting the last item on a later page; both use `ConfirmDialog`, toasts, invalidate `["assessments"]`; demo buttons are disabled with a read-only tooltip. Handles `404`/`409` toasts and closes the dialog.
  - Distinct states: loading skeleton, error banner with retry, empty assessment list with create CTA (demo variant without CTA), no matches for active filters, out-of-range page with go-to-first-page, fetching indicator, and `Pagination` wired to `meta`.
- **5-step wizard — `/recruiter/assessments/new` and `?id=` draft edit**
  - Server page (`src/app/(protected)/recruiter/assessments/new/page.tsx`, `metadata`, sibling `loading.tsx`) reads optional `id` from async `searchParams`, validates UUID (`notFound()` on malformed), loads `/assessments/:id` (edit), default `/problems` page and `/users/me` in parallel, handles `401` with encoded `next` redirect and `404` with `notFound()`. Non-draft assessments render a locked notice with a link to the detail page instead of the editor. Demo users see a read-only banner.
  - `assessment-wizard.tsx` — 5 stages **Details → Questions → Scoring & Rules → Review → Publish** with shared `WizardSteps` indicator (`aria-current`, completion checks, `sr-only` step heading). State covers details, scoring, selected question drafts, `questionsDirty`, server/local errors and error list.
  - Progressive persistence: step advance validates the current step, creates the draft via `POST /assessments` on first save (storing the returned ID; includes details + scoring), then uses `PATCH /assessments/:id` for details/scoring and `PUT /assessments/:id/questions` only when questions changed. `persistQuestions` refreshes question metadata/content from the returned questions and clears the dirty flag. Save draft runs all three saves; Publish flushes pending saves then calls `POST /assessments/:id/publish`, toasts `"Assessment published."`, invalidates `["assessments"]` and navigates to `/recruiter/assessments/:id`. Demo users move through steps read-only without saving.
  - Error handling: `mapApiErrors` maps field errors (`questions`, `pass_mark`, `duration_minutes`, etc.) to inline messages plus a top-level error summary/list and toast; fields keep user input. Server publish validation errors are listed on the Publish step.
  - Steps/components: `details-step.tsx` (title, instructions counter, duration with inline errors), `questions-step.tsx` composing `selected-questions.tsx` (numbered list, live/snapshot badge, type/difficulty badges, per-question points input, up/down reorder, remove, running total, empty state, general errors) and `problem-picker.tsx` (TanStack Query `/problems` with search/type/difficulty/pagination, initialData from server, disables already-added problems and enforces the 100-question cap), `scoring-step.tsx` (total score panel, pass mark with `1..total` hint, shuffle checkboxes), `review-step.tsx` (summary of details/scoring/questions with Edit step shortcuts and publish checklist status), `publish-step.tsx` (checklist status, Save draft and Publish actions with demo/busy/issue disabling and server issue list).
  - `assessment-formatters.ts` — UTC date/date-time formatters, duration/points labels, status labels.
- **Assessment detail — `/recruiter/assessments/[id]`**
  - Server page (`src/app/(protected)/recruiter/assessments/[id]/page.tsx`, `metadata`, sibling `loading.tsx`) validates UUID (`notFound()`), fetches `/assessments/:id` + `/users/me`, maps `401` to login redirect with encoded `next` and `404` to `notFound()`, shows the demo read-only banner.
  - `assessment-detail.tsx` (`use client`) — header with back link, title, status badge, created/updated timestamps and actions; metadata card (questions, total score, pass mark, duration, shuffle flags, published/closed/archived timestamps); instructions rendered as plain text with `whitespace-pre-wrap`; ordered question cards with type/difficulty badges, points, `Snapshot` vs `Live content` badge, tags, plain-text statement/constraints, `next/image` statement images, coding limits/languages/starter-code `<details>` and test cases with Sample/Hidden labels and weights, MCQ options with correct-answer markers and multiple-answer badge.
  - Status-dependent actions: `DRAFT` shows Edit draft (link to wizard `?id=`), Publish, Duplicate, Delete; `PUBLISHED` shows Close + Duplicate; `CLOSED` shows Archive + Duplicate; `ARCHIVED` shows Duplicate only. Every mutation uses `ConfirmDialog`, calls `POST /assessments/:id/<action>` with `{}`, updates state with the returned detail, toasts, invalidates `["assessments"]` and calls `router.refresh()`. Duplicate navigates to the new draft detail. Delete navigates back to `/recruiter/assessments`. Demo actions are disabled with a read-only title. `409` shows the conflict message inline and refetches detail; `400` publish failures show the server error list; `404` navigates back to the list.
  - Syncs state when the server-provided assessment prop changes (render-time comparison rather than an effect to satisfy React lint rules).
- **Navigation**
  - `AppShell` recruiter nav adds `Assessments` (`/recruiter/assessments`, `ClipboardList` icon) between Overview and Problems.

## Third-Party Packages Used

- **New in this step (backend):** none. `apps.assessments`/`apps.audit` use existing Django, DRF, drf-spectacular and core helpers.
- **New in this step (frontend):** none. Reuses existing `@tanstack/react-query`, `zod`, `sonner`, `lucide-react`, `next/image`, and Next.js App Router.

## Request and Data Flow

```text
/recruiter/assessments (Server Component)
    -> await searchParams -> parseAssessmentListFilters
    -> parallel serverFetch: /assessments?... , /users/me
    -> 401 -> redirect /login?next=/recruiter/assessments
    -> AssessmentsList (client):
         URL params -> filters -> debounced search -> router.replace
         TanStack Query ["assessments", queryPath] -> BFF -> GET /api/v1/assessments
         duplicate -> ConfirmDialog -> POST /api/v1/assessments/:id/duplicate {}
                      -> toast -> invalidate ["assessments"] -> /recruiter/assessments/:newId
         delete    -> ConfirmDialog -> DELETE /api/v1/assessments/:id
                      -> toast -> step-back page if needed -> invalidate ["assessments"]

/recruiter/assessments/new?id= (Server Component)
    -> await searchParams.id -> UUID check (else notFound)
    -> edit:   parallel serverFetch /assessments/:id , /problems , /users/me (404 -> notFound)
               non-draft -> locked notice; draft -> wizard seeds state from detail
    -> create: parallel serverFetch /problems , /users/me
    -> AssessmentWizard (client):
         Step 1 Details  -> validate -> POST /assessments (first time) or PATCH /assessments/:id
         Step 2 Questions-> validate -> PUT /assessments/:id/questions only when changed
         Step 3 Scoring  -> validate -> POST (if none) or PATCH /assessments/:id
         Step 4 Review   -> client publish checklist
         Step 5 Publish  -> Save draft (flush all) or Publish (flush all -> POST /publish)
                            -> toast -> invalidate ["assessments"] -> /recruiter/assessments/:id
         ApiError -> mapApiErrors -> inline field errors + error list + toast

/recruiter/assessments/[id] (Server Component)
    -> UUID check -> parallel serverFetch /assessments/:id , /users/me (404 -> notFound)
    -> AssessmentDetail (client):
         Publish/Close/Archive/Duplicate/Delete -> ConfirmDialog
         -> POST /assessments/:id/{publish|close|archive|duplicate} {} | DELETE /assessments/:id
         -> update state + toast + invalidate ["assessments"] + router.refresh()
         409 -> inline error + GET /assessments/:id refresh; 404 -> navigate to list
```

## API Testing (Postman)

Base URL: `http://localhost:8000` (or `API_URL`). All endpoints are under `/api/v1` with **no trailing slash**. Obtain a recruiter access token with `POST /api/v1/auth/login` or `POST /api/v1/auth/demo-login` (demo is read-only). Send `Authorization: Bearer <access>` and `Content-Type: application/json` where a body is used. Create a couple of problems first (Step 5) so the question/problem IDs exist. No Postman collection exists in the repository.

### GET /api/v1/assessments
Auth: recruiter (demo allowed).
Query: `search` (≤200, title/instructions), `status=draft|published|closed|archived`, `sortBy=createdAt|updatedAt|title|durationMinutes|passMark`, `order=asc|desc`, `page`, `limit` (1–100).
Success (200):
```json
{
  "success": true,
  "message": "Assessments retrieved.",
  "data": {
    "items": [
      {
        "id": "11111111-1111-1111-1111-111111111111",
        "title": "Full-Stack Screening",
        "status": "published",
        "duration_minutes": 90,
        "pass_mark": 350,
        "shuffle_questions": false,
        "shuffle_options": false,
        "question_count": 4,
        "total_points": 700,
        "published_at": "2026-12-26T10:00:00Z",
        "closed_at": null,
        "archived_at": null,
        "created_at": "2026-12-26T09:58:00Z",
        "updated_at": "2026-12-26T10:00:00Z"
      }
    ],
    "meta": { "page": 1, "limit": 10, "total": 1, "totalPages": 1 }
  }
}
```
Errors: `400` unknown/invalid query parameter (e.g. `{"success": false, "message": "Validation failed", "errors": [{"field": "bogus", "message": "Unknown query parameter."}]}`), `401` unauthenticated, `403` non-recruiter (demo recruiter allowed).

### POST /api/v1/assessments
Auth: recruiter, non-demo, active company.
Body:
```json
{
  "title": "Backend Screening",
  "instructions": "Answer all questions.\nCoding answers run against sample and hidden tests.",
  "duration_minutes": 60,
  "pass_mark": 100,
  "shuffle_questions": false,
  "shuffle_options": true
}
```
Only `title` is required; other fields default to `""`, `60`, `0`, `false`, `false`.
Success (201):
```json
{
  "success": true,
  "message": "Assessment created.",
  "data": {
    "id": "22222222-2222-2222-2222-222222222222",
    "title": "Backend Screening",
    "instructions": "Answer all questions.\nCoding answers run against sample and hidden tests.",
    "status": "draft",
    "duration_minutes": 60,
    "pass_mark": 100,
    "shuffle_questions": false,
    "shuffle_options": true,
    "question_count": 0,
    "total_points": 0,
    "published_at": null,
    "closed_at": null,
    "archived_at": null,
    "created_at": "2026-12-26T11:00:00Z",
    "updated_at": "2026-12-26T11:00:00Z",
    "questions": []
  }
}
```
Errors: `400` missing/blank title, length/bounds violations (`duration_minutes` 1–1440, `pass_mark` 0–1,000,000), protected/unknown fields (`"This field cannot be changed."` / `"Unknown field."`); `401`; `403` non-recruiter, demo or suspended company.

### GET /api/v1/assessments/:id
Auth: recruiter (owner company; demo allowed).
Success (200): same detail shape with `message: "Assessment retrieved."` and `questions` populated in order. A question item looks like:
```json
{
  "id": "33333333-3333-3333-3333-333333333333",
  "problem_id": "44444444-4444-4444-4444-444444444444",
  "order": 0,
  "points": 100,
  "source": "snapshot",
  "problem": {
    "id": "44444444-4444-4444-4444-444444444444",
    "title": "Two Sum",
    "type": "coding",
    "statement": "Return indices of the two numbers...",
    "constraints": "2 <= nums.length <= 10^4",
    "difficulty": "easy",
    "points": 100,
    "allowed_languages": ["python", "javascript"],
    "starter_code": { "python": "def two_sum(nums, target):\n    pass\n" },
    "time_limit_ms": 2000,
    "memory_limit_mb": 256,
    "allow_multiple_answers": false,
    "tags": [{ "id": "55555555-5555-5555-5555-555555555555", "name": "arrays" }],
    "options": [],
    "test_cases": [
      { "input": "[2,7,11,15]\n9", "expected_output": "[0,1]", "is_sample": true, "weight": 1 },
      { "input": "[3,2,4]\n6", "expected_output": "[1,2]", "is_sample": false, "weight": 2 }
    ],
    "images": [{ "url": "https://res.cloudinary.com/<cloud>/image/upload/..." }],
    "option_count": 0,
    "test_case_count": 2,
    "sample_test_case_count": 1,
    "hidden_test_case_count": 1
  }
}
```
Drafts with live content report `"source": "live"`; published/closed/archived assessments and duplicated drafts report `"source": "snapshot"`. Output never includes image public IDs, snapshot `captured_at`, or test-case IDs.
Errors: `401`, `403` non-recruiter, `404` missing/soft-deleted/other company's assessment.

### PATCH /api/v1/assessments/:id
Auth: recruiter, non-demo, active company, owner, draft only.
Body (any subset): `title`, `instructions`, `duration_minutes`, `pass_mark`, `shuffle_questions`, `shuffle_options`.
Success (200): `message: "Assessment updated."` with full detail and `questions`.
Errors: `400` invalid/bounds/protected/unknown fields; `401`; `403` role/demo/suspended; `404` missing/foreign; `409` `{"success": false, "message": "Only draft assessments can be edited.", "errors": [{"field": "non_field_errors", "message": "Only draft assessments can be edited."}]}`.

### DELETE /api/v1/assessments/:id
Auth: recruiter, non-demo, active company, owner, draft only.
Success (200): `{ "success": true, "message": "Assessment deleted.", "data": {} }`.
Errors: `401`, `403`, `404` missing/foreign/already deleted, `409` non-draft (`"Only draft assessments can be deleted."`).

### PUT /api/v1/assessments/:id/questions
Auth: recruiter, non-demo, active company, owner, draft only.
Body:
```json
{
  "questions": [
    { "problem_id": "44444444-4444-4444-4444-444444444444", "points": 100 },
    { "problem_id": "66666666-6666-6666-6666-666666666666" }
  ]
}
```
`points` optional (1–1000) and defaults to the problem's `points`. Replaces all questions atomically; `order` starts at 0.
Success (200): `message: "Assessment questions updated."` with full detail; the returned questions have the stored order/points and content.
Errors: `400` (`questions` list >100/not list/duplicates/unknown fields/invalid points; `"Question N: Problem not found."` for missing, soft-deleted or other-company problems; `"Question N: This problem is already included in the assessment."`; item bounds); `401`; `403` role/demo/suspended; `404` assessment missing/foreign; `409` non-draft (`"Only draft assessments can be edited."`).

### POST /api/v1/assessments/:id/publish
Auth: recruiter, non-demo, active company, owner, draft only. Body: `{}` (or empty).
Success (200): `message: "Assessment published."` with full detail, `status: "published"`, `published_at` set, every question `source: "snapshot"`.
Errors:
- `400` publish validation with field errors, e.g.
```json
{
  "success": false,
  "message": "Validation failed",
  "errors": [
    { "field": "questions", "message": "Add at least one question before publishing." },
    { "field": "pass_mark", "message": "Pass mark must be greater than 0." }
  ]
}
```
Other messages: `"Pass mark cannot exceed the total score (150)."`, `"Question 1 (Two Sum): Coding problems need at least one sample and one hidden test case."`, `"Question 2 (Status): MCQ problems need valid answer options with at least one correct answer."`, `"Question 1 (Deleted): Source problem is missing or deleted."`, `"Duration must be greater than 0 minutes."`.
- `400` unexpected body fields; `401`; `403` role/demo/suspended; `404` assessment missing/foreign; `409` `"Assessment must be in draft status to publish."`.

### POST /api/v1/assessments/:id/close
Auth: recruiter, non-demo, active company, owner, published only. Body: `{}` (or empty).
Success (200): `message: "Assessment closed."`, `status: "closed"`, `closed_at` set.
Errors: `400` unexpected body; `401`; `403`; `404`; `409` `"Only published assessments can be closed."`.

### POST /api/v1/assessments/:id/archive
Auth: recruiter, non-demo, active company, owner, closed only. Body: `{}` (or empty).
Success (200): `message: "Assessment archived."`, `status: "archived"`, `archived_at` set.
Errors: `400` unexpected body; `401`; `403`; `404`; `409` `"Only closed assessments can be archived."`.

### POST /api/v1/assessments/:id/duplicate
Auth: recruiter, non-demo, active company, owner, any non-deleted status. Body: `{}` (or empty).
Success (201): `message: "Assessment duplicated."` with the new draft's full detail (new `id`, `status: "draft"`, copied title/instructions/duration/pass_mark/shuffles, copied questions/points/order/snapshots, timestamps cleared except created/updated).
Errors: `400` unexpected body; `401`; `403`; `404` missing/foreign/soft-deleted source.

Typical test order: login as recruiter → create problems (`POST /api/v1/problems`) → `POST /api/v1/assessments` → `PUT /api/v1/assessments/:id/questions` → `PATCH` pass_mark/duration/shuffles → `GET /api/v1/assessments/:id` → `POST /publish` → edit/delete a source problem and re-`GET` detail (snapshot unchanged) → `POST /duplicate` → `GET` new draft → `POST /publish` new draft → `POST /close` → `POST /archive` → `DELETE` a draft. Demo recruiter can only call the `GET` endpoints.

## Environment Variables Added

- None. No new backend or frontend environment variables are required. Assessment images reuse the existing Cloudinary URL/upload configuration inherited from Step 5.

## Acceptance Criteria Status

- [x] Recruiters can create, list, view, edit (drafts only), soft-delete (drafts only), duplicate and transition assessments scoped to their own company.
- [x] Assessment list supports URL-synced search (title/instructions), status filter, sorting (`createdAt`, `updatedAt`, `title`, `durationMinutes`, `passMark`), ordering and pagination with strict query validation.
- [x] `PUT /assessments/:id/questions` replaces ordered questions atomically, validates ownership/non-deleted problems, bounds, duplicates and points; draft only.
- [x] State machine `DRAFT → PUBLISHED → CLOSED → ARCHIVED` is enforced server-side; invalid transitions and edits to locked content return `409`.
- [x] Publish validates ≥1 question, duration > 0, `1 <= pass_mark <= total_points`, coding sample + hidden test cases, live non-deleted source problems, and MCQ option/correct-answer validity.
- [x] Publishing snapshots full question content; later problem edits/soft deletes do not change assessments; snapshot-referenced images are not deleted while referenced.
- [x] Duplicate creates a new draft copy of details/questions/points/order/snapshots from any status; republishing a duplicate refreshes snapshots from current live problems.
- [x] Audit logs record create/publish/close/archive/duplicate/delete with actor, target, before/after summary and IP; `apps/audit` has model/service/admin/migration/tests.
- [x] Candidates, admins and unauthenticated users cannot access recruiter assessment endpoints; demo recruiters are read-only; suspended companies receive `403` on mutations; other companies' resources return `404`.
- [x] Demo recruiter has an idempotently seeded published assessment built from four demo problems.
- [x] `/recruiter/assessments` has URL-synced filters, pagination, loading/empty/no-match/out-of-range/error states and actions (view/duplicate/delete draft).
- [x] `/recruiter/assessments/new` (with optional `?id=` draft edit) implements the 5-step wizard (Details → Questions → Scoring & Rules → Review → Publish) with Zod rules matching backend, progressive draft saving, publish checklist and field error mapping.
- [x] `/recruiter/assessments/[id]` shows metadata, instructions, questions (live/snapshot content) and status-dependent actions (Edit draft/Publish/Close/Archive/Duplicate/Delete) with confirmations and toasts.
- [x] Recruiter navigation includes Assessments; `/recruiter/*` route protection and BFF origin checks remain effective.
- [x] All backend checks/tests (Django check, migrations, Ruff, pytest, mypy, schema) and frontend lint/typecheck/build pass.
- [x] `docs/step6_plan.md`, `docs/project_plan.md`, `AGENTS.md` and this note are updated after implementation.

## Known Gaps and TODOs

- **Admin audit API is not implemented in Step 6.** `AuditLog` is written by services and registered read-only in Django admin; admin-facing audit list/API and broader moderation belong to Step 13. `update_assessment` and question replacement do not write audit entries (only create/delete/publish/close/archive/duplicate do).
- **Wizard 409 conflicts display an inline error/toast but do not reset local wizard state.** The detail page refetches on `409` and updates actions; in the wizard, a conflict such as a concurrent publish/delete shows the server message while the user's local form data remains on screen. Reloading the editor shows the authoritative state.
- **Duplicate copies snapshots by design.** A duplicated draft shows snapshot content (`source: "snapshot"`) until it is republished; publishing the duplicate refreshes snapshots from the current live problems (and fails if a source problem was soft-deleted or is now invalid). The frontend wizard's checklist cannot know about deleted sources or invalid MCQ options client-side; the server `400` is surfaced on the Publish step.
- **Question replacement resets question row IDs.** `PUT /questions` deletes and recreates question rows on each save; this is intentional and harmless for Step 6 (no attempts exist yet). Later attempts/results steps must tolerate or lock question rows once attempts reference them.
- **Pass mark/duration publishing rules are stricter than draft storage.** Drafts can store `pass_mark = 0` and empty question lists; publish enforces `pass_mark >= 1` and `<= total_points`, duration `> 0`, and valid question content. The UI checklist mirrors the client-visible subset.
- **Snapshot internal fields stay in the database.** Snapshots retain Cloudinary `public_id` values (for image deletion guards) and `captured_at`; output serializers expose only URLs/recruiter content, and future candidate-facing serializers (Steps 8–11) must build from snapshot data while excluding hidden/secret fields.
- **No live browser smoke test or frontend unit/E2E tests were run in this session.** Verification is automated backend tests and frontend lint/typecheck/production build; Step 16 owns frontend test suites. A live smoke test against `runserver`/`next start` is recommended for wizard/detail interactions (including `next/image` rendering of Cloudinary URLs).
- **Plan deviations:** none material. The confirmed Part 2 defaults were implemented as recommended (strict linear statuses, draft-only edit/delete, snapshot-copy duplication, minimal audit app, progressive persistence, duplicate navigates to new draft detail).

## Testing

- `.\venv\Scripts\python.exe devscore_backend\manage.py check` — passed (no issues).
- `.\venv\Scripts\python.exe devscore_backend\manage.py makemigrations --check --dry-run` — no changes detected.
- `.\venv\Scripts\python.exe -m pytest devscore_backend` — 462 passed (includes 40 new assessment/audit test functions plus parametrized coverage; 44 new tests over the 418-test Step 5 baseline).
- `.\venv\Scripts\ruff.exe check devscore_backend` — all checks passed.
- `cd devscore_backend; ..\venv\Scripts\mypy.exe apps devscore_backend --config-file pyproject.toml` — success, no issues in 104 source files.
- `.\venv\Scripts\python.exe devscore_backend\manage.py spectacular --file NUL --validate` — 0 errors (1 pre-existing `role` enum naming warning).
- Frontend (`devscore_frontend/`): `npm run lint`, `npm run typecheck`, `npm run build` — all passed; build includes `/recruiter/assessments`, `/recruiter/assessments/new` and `/recruiter/assessments/[id]` (30 routes generated).
- Manual live smoke testing of the assessment UI against `runserver`/`next start` was not performed in this session beyond the automated checks above.
