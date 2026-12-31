# Step 6 — Assessments: Review and Implementation Plan

> Status: implemented (see `.opencode/implementation-notes/06-assessments.md`).
> Sources: `developer-assessment-platform-requirement.md` (§3.1, §4 permissions, §5.1, §5.5 state machines, §6 Assessments, §7 Business Rules, §8 Database Design, §10.1–10.2, §11 Frontend, §12 Routes, §13 Security, §16 Edge Cases, §17 Code Quality), `docs/project_plan.md` (Step 6), `docs/step5_plan.md`, and a review of the current `devscore_backend/` and `devscore_frontend/` code.
> Scope: recruiter assessments with question snapshotting, publish validations, state-machine enforcement, content locking, duplication, audit logging, and the recruiter assessment list, creation wizard and detail UI.

---

## Part 1 — Project Review

### Verification run for this review

- `.\venv\Scripts\ruff.exe check devscore_backend` — passed.
- `.\venv\Scripts\python.exe -m pytest devscore_backend` — 418 passed.
- Frontend `npm run typecheck` — passed.
- No application files were changed during this review/planning pass.

### What is already solid

- **Roadmap alignment:** Steps 1–5 are implemented and documented in `.opencode/implementation-notes/01`–`05`.
- **Architecture and conventions:** request flow is `urls → views → serializers → services/selectors → models`; routes are mounted under `/api/v1/` with no trailing slash; the `{ success, message, data }` / `{ success, message, errors }` envelope is handled by `apps/core/renderers.py` and `apps/core/exceptions.py`; `StandardPagination` provides `{ items, meta }`.
- **Permissions and scoping:** `HasRole`, exact-role `IsRecruiterSelf`/`IsCandidateSelf` (`apps/core/permissions.py`), read-only demo guard `IsNotDemo` (`apps/accounts/permissions.py`), company-scoped queries with `404` for foreign resources, and suspended-company mutation blocks in the problem bank. `get_or_create_company_for_owner` resolves the recruiter's company.
- **Problem bank:** `Problem`/`Tag`/`MCQOption`/`TestCase` with soft delete, strict serializers (`StrictInputSerializerMixin`), type-specific validation, tags, inline options/test cases, dedicated test-case endpoints, statement images via upload intents, and a URL-synced list plus form. 188 problem-bank tests pass.
- **Reusable frontend pieces:** BFF catch-all with same-origin checks on unsafe methods, `proxy.ts` already protecting `/recruiter/*`, `serverFetch`/`apiClient`, `DataTable`, `StatusBadge` (already has tones for `draft`, `published`, `closed`, `archived`), `EmptyState`, `ConfirmDialog`, `SearchInput`, `Pagination`, `useUrlFilters`, `useDebounce`, TanStack Query and TanStack Form + Zod patterns.
- **Reusable backend helpers:** `get_client_ip(request)` exists in `apps/core/throttling.py`; a `Conflict` (409) `APIException` exists in `apps/accounts/services.py`; `get_or_create_company_for_owner` exists in `apps/companies/selectors.py`.

### Gaps and debt relevant to Step 6

| Priority | Finding | Impact on Step 6 |
|---|---|---|
| High | `apps/assessments` does not exist; no assessment/question models, snapshot logic, publish validations, state machine, endpoints or UI. | Core Step 6 functionality must be built. |
| High | **No audit logging exists at all** (no `apps/audit`, no `AuditLog`), while Step 6 explicitly requires audit logs for publish/close. | Create a minimal `apps/audit` app now (`AuditLog` model + `record_audit` service + admin); admin read endpoint stays in Step 13. |
| High | Snapshot immutability must survive problem edits and soft delete. Today `problems.services.update_problem` schedules removed statement images for Cloudinary deletion unconditionally. | Once snapshots reference image assets, asset deletion must skip public IDs referenced by any snapshot. |
| High | Publish-time validation (≥1 question, duration > 0, pass mark within total score, coding ≥1 sample + ≥1 hidden test case) does not exist yet — intentionally deferred by Step 5. | Enforce in Step 6 publish service and mirror in the frontend Review/Publish checklist. |
| Medium | `Conflict` (409) is defined in `apps/accounts/services.py` rather than `core`; `ensure_company_active` is shaped for problems only. | Promote a shared `Conflict` to `core` (keeping the accounts import working) and extract a shared active-company helper (e.g. `companies/services.py`) for assessments to reuse. |
| Medium | No content-locking policy exists for published resources. | Detail PATCH and question replacement return `409` unless the assessment is `DRAFT`. |
| Medium | Existing profile mutation endpoints (Step 4) still do not check `Company.status`; problem mutations already do. | Prior-step debt, out of scope, but note it; assessments will block suspended companies on mutations. |
| Low | `AGENTS.md` is stale (claims only Step 1 is implemented and feature apps do not exist). | Documentation drift; update docs after implementation (outside application code). |
| Low | Recruiter overview `/recruiter` cards are static placeholders (`0`/`—`) with an empty state. | Analytics/overview filling is Step 14; Step 6 only adds Assessments navigation. |
| Low | No frontend unit/E2E test infrastructure yet. | Deferred to Step 16; verification here is lint, typecheck, build and backend tests. |

---

## Part 2 — Recommended Step 6 Decisions

1. **Strict linear state machine** per §5.5: `DRAFT → PUBLISHED → CLOSED → ARCHIVED`. Any transition not in that chain is rejected with `409 Conflict` (`publish` only from `DRAFT`, `close` only from `PUBLISHED`, `archive` only from `CLOSED`). `ARCHIVED` is terminal.
2. **Published content is locked.** `PATCH /assessments/:id` and `PUT /assessments/:id/questions` succeed only in `DRAFT` (otherwise `409`). `POST /assessments/:id/duplicate` works from any status and creates a new `DRAFT`.
3. **Soft delete is draft-only.** `DELETE /assessments/:id` soft-deletes and is allowed only for `DRAFT` assessments (`409` otherwise); published/closed/archived assessments are closed/archived instead. Soft-deleted assessments are hidden from all default queries and can be restored by admins in Step 13.
4. **Exact recruiter permissions and company scoping.** All assessment endpoints require `IsAuthenticated + IsRecruiterSelf` (no staff/admin bypass); unsafe methods additionally require `IsNotDemo`. Every query is scoped to the recruiter's company via `get_or_create_company_for_owner`; other companies' assessments/questions return `404`. Mutations on a suspended company (`status != active`) return `403` with the existing message `"Your company account is suspended. Contact support to make changes."`; reads remain available.
5. **Question-level points.** `AssessmentQuestion.points` (1–1000) is the scoring weight in the assessment, defaulting to the source problem's `points`; total score is the sum of question points. Problems may be added at most once per assessment (duplicate `problem_id` entries rejected).
6. **Snapshot at publish time.** `AssessmentQuestion.snapshot` is a JSON copy of the full problem content frozen when the assessment is published. Draft detail serves live problem data (or retained snapshot for duplicated rows, see below); published/closed/archived detail serves only snapshot data, so later problem edits/soft deletes do not change live or past assessments.
   - Snapshot content: `problem_id`, `type`, `title`, `statement`, `constraints`, `difficulty`, original `points`, `allowed_languages`, `starter_code`, `time_limit_ms`, `memory_limit_mb`, `allow_multiple_answers`, `tags` (`[{ name }]`), `options` (`[{ id, text, is_correct, order }]`), `test_cases` (`[{ input, expected_output, is_sample, weight }]`), `images` (`[{ url, public_id }]` — public ID internal, URL external), and `captured_at`.
   - Drafts show live problem content (`source: "live"`). A duplicate of a published/closed/archived assessment copies question rows including snapshots, so the new draft can preview the copied content (`source: "snapshot"`). Replacing questions via `PUT` clears snapshots; publishing a duplicate refreshes every snapshot from the current live problem data.
7. **Publish validations** (all evaluated server-side inside the locked transaction):
   - status must be `DRAFT` (`409` otherwise);
   - at least one question (`400`, field `questions`);
   - `duration_minutes > 0`;
   - `pass_mark > 0` and `pass_mark <= total_points` (sum of question points);
   - every question's source `Problem` must exist, be non-deleted and belong to the same company;
   - every coding question's source problem must have at least one sample (`is_sample=true`) and at least one hidden (`is_sample=false`) test case;
   - MCQ problems must still have valid options (defensive check against existing problems).
8. **Minimal audit app now.** Create `apps/audit` with the `AuditLog` model (per §8), `record_audit` service and Django admin registration; admin API endpoints (Step 13) are out of scope. Record `assessment.published`, `assessment.closed`, `assessment.archived`, `assessment.duplicated`, `assessment.deleted` (and optionally `assessment.created`) with actor, target, before/after summary and IP via `get_client_ip`.
9. **Seed demo data.** Extend `seed_demo_users` idempotently with a published demo assessment built from the seeded demo problems via the assessment services, so the demo recruiter has a populated read-only assessments list/detail.
10. **No new third-party packages or environment variables** are required for Step 6.

---

## Part 3 — Backend Implementation Plan

### 1. App setup and configuration

- Create `devscore_backend/apps/audit/` with `__init__.py`, `apps.py` (`name = "apps.audit"`), `models.py`, `services.py`, `admin.py`, `migrations/`, `tests/`.
- Create `devscore_backend/apps/assessments/` with `__init__.py`, `apps.py` (`name = "apps.assessments"`), `models.py`, `serializers.py`, `services.py`, `selectors.py`, `views.py`, `urls.py`, `admin.py`, `permissions.py` (if needed), `filters.py` (if needed), `migrations/`, and `tests/`.
- Add `"apps.audit"` and `"apps.assessments"` to `LOCAL_APPS` in `devscore_backend/devscore_backend/settings/base.py`.
- Include `path("", include("apps.assessments.urls"))` in `devscore_backend/devscore_backend/api_urls.py` before the catch-all `ApiNotFoundView`. `apps.audit` has no public URLs in this step.
- Promote a shared `Conflict` (409) exception into `apps/core/exceptions.py` (or a small `apps/core` module) and keep `apps/accounts/services.py` importing/re-exporting it so existing imports/tests keep working.
- Extract the active-company check (`ensure_company_active`) into a shared helper (e.g. `apps/companies/services.py`) and use it from both problems and assessments (or add a thin shared wrapper without changing behavior).
- Add an optional input bound for publish validation in tests if needed (no new settings required; limits live in serializers/models).

### 2. Models and migrations

All models use UUID primary keys via core base models. Register `Assessment`, `AssessmentQuestion` and `AuditLog` in Django admin.

#### `apps/audit/models.py`

- `AuditLog(UUIDModel)` (or `TimeStampedModel`; include `created_at` indexed):
  - `actor`: FK → `settings.AUTH_USER_MODEL` (`on_delete=SET_NULL`, null=True, blank=True, related_name="audit_logs").
  - `action`: `CharField(max_length=100, db_index=True)` (e.g. `"assessment.published"`).
  - `target_type`: `CharField(max_length=50)` (e.g. `"assessment"`), indexed.
  - `target_id`: `UUIDField(db_index=True)`.
  - `before`: `JSONField(default=dict, blank=True)`.
  - `after`: `JSONField(default=dict, blank=True)`.
  - `ip`: `CharField(max_length=45, blank=True)`.
  - Ordering newest first; composite index `(target_type, target_id)`.
- `apps/audit/services.py`: `record_audit(*, actor, action, target_type, target_id, before=None, after=None, ip="")` creating a row; JSON-serializable summaries only (statuses, counts, ids — never secrets or full hidden test payloads unless needed; keep summaries compact).
- `apps/audit/admin.py`: read-only admin registration.

#### `apps/assessments/models.py`

`Assessment(SoftDeleteModel)`:
- `company`: FK → `companies.Company` (`on_delete=CASCADE`, `related_name="assessments"`).
- `title`: `CharField(max_length=200)`.
- `instructions`: `TextField(max_length=10000, blank=True)`.
- `duration_minutes`: `PositiveIntegerField(default=60)` with `CheckConstraint(condition=Q(duration_minutes__gt=0), name="assessment_duration_positive")`.
- `pass_mark`: `PositiveIntegerField(default=0)` with `CheckConstraint(condition=Q(pass_mark__gte=0), name="assessment_pass_mark_nonnegative")`; publish enforces `1..total_points`.
- `shuffle_questions`: `BooleanField(default=False)`.
- `shuffle_options`: `BooleanField(default=False)`.
- `status`: `CharField(max_length=20, choices=DRAFT/PUBLISHED/CLOSED/ARCHIVED, default=DRAFT, db_index=True)`.
- `published_at`, `closed_at`, `archived_at`: nullable `DateTimeField`s.
- Inherits `deleted_at` + soft-delete managers.
- Meta: ordering `["-created_at"]`; indexes `(company, status)`, `(company, deleted_at)`; constraints as above; verbose names.

`AssessmentQuestion(UUIDModel)` (or `TimeStampedModel`; include `created_at`/`updated_at` if useful):
- `assessment`: FK → `Assessment` (`on_delete=CASCADE`, `related_name="questions"`).
- `problem`: FK → `problems.Problem` (`on_delete=PROTECT`, `related_name="assessment_questions"`). Problem soft delete remains allowed; snapshot protects published content.
- `order`: `PositiveSmallIntegerField()`; unique constraint `(assessment, order)` (`assessmentquestion_unique_order_per_assessment`) and check `order >= 0`.
- `points`: `PositiveIntegerField()` with check `points > 0`.
- `snapshot`: `JSONField(default=dict, blank=True)`.
- Meta: ordering `["order", "id"]`; index on `assessment` (FK index) and `problem`.

Migrations:
- `apps/audit/migrations/0001_initial.py`.
- `apps/assessments/migrations/0001_initial.py`.

### 3. Serializers and validation rules

Use `StrictInputSerializerMixin` so unknown/protected fields return 400 field errors. Protected assessment fields include: `id`, `company`, `status`, `published_at`, `closed_at`, `archived_at`, `deleted_at`, `created_at`, `updated_at`, `question_count`, `total_points`, and computed/serialized fields. Protected question fields include `id`, `assessment`, `order`, `snapshot`, `source`, `problem` (detail object; input uses `problem_id`).

#### Assessment input rules

Common bounds:
- `title`: nonblank, trimmed, ≤200.
- `instructions`: ≤10000, blank allowed, preserves line breaks.
- `duration_minutes`: integer 1–1440 (default 60 on create). Requirement says duration > 0; upper bound is a sanity limit mirrored in Zod.
- `pass_mark`: integer 0–1,000,000 (default 0 on create); drafts may have a pass mark above the current total score until publish validation runs.
- `shuffle_questions`, `shuffle_options`: booleans, default false.

`AssessmentCreateSerializer`:
- `title` required; `instructions` optional default `""`; `duration_minutes` optional default 60; `pass_mark` optional default 0; `shuffle_questions`/`shuffle_options` optional default false.
- Rejects protected/unknown fields and `questions` (questions are set only via `PUT /assessments/:id/questions`).

`AssessmentUpdateSerializer`:
- Partial PATCH serializer; all assessment fields optional; same validators; unknown/protected fields rejected.

`AssessmentQuestionsPutSerializer` (or nested question input parser):
- Body: `{ "questions": [ { "problem_id": "<uuid>", "points": 100 }, ... ] }` in desired order.
- `questions` must be a list, max 100 items (allow `[]` to clear a draft).
- Each item strict: `problem_id` required UUID; `points` optional integer 1–1000 (defaults to the problem's current `points` when omitted on initial add; when provided used as-is).
- Reject duplicate `problem_id` values within the payload.
- Resolve problems through the recruiter's company, non-deleted only; unknown/foreign/deleted problems produce field errors like `"Question 1: Problem not found."` under `questions` (flattened by the core exception handler like problems' nested options/test cases).
- Order is assigned from list index (0..n-1); input `order` is rejected as protected/unknown.

`AssessmentListQuerySerializer`:
- `search` (max 200, blank allowed, trimmed; matches title/instructions case-insensitive).
- `status` choice (`draft|published|closed|archived`).
- `sortBy` choice (`createdAt|updatedAt|title|durationMinutes|passMark`; default `createdAt`).
- `order` choice (`asc|desc`; default `desc`).
- `page` (≥1, default 1), `limit` (1–100, default 10).
- Unknown query params rejected with `400` field errors (same pattern as `problems`).

#### Output serializers

List item:
- `id`, `title`, `status`, `duration_minutes`, `pass_mark`, `shuffle_questions`, `shuffle_options`, `question_count`, `total_points`, `published_at`, `closed_at`, `archived_at`, `created_at`, `updated_at`.

Detail:
- All list fields plus `instructions`.
- `questions`: array ordered by `order`, each with:
  - `id` (AssessmentQuestion UUID), `problem_id`, `order`, `points`, `source` (`"live"` or `"snapshot"`), and `problem` (recruiter-facing content object).
  - `problem` content: `id`, `title`, `type`, `statement`, `constraints`, `difficulty`, `points`, `allowed_languages`, `starter_code`, `time_limit_ms`, `memory_limit_mb`, `allow_multiple_answers`, `tags` (`[{ name }]` or id/name), `options` (with `is_correct`, `order`), `test_cases` (with `is_sample`, `weight`), `images` (`[{ url }]` — no public IDs in output), `option_count`, `test_case_count`, `sample_test_case_count`, `hidden_test_case_count`.
  - `source` is `"snapshot"` when the assessment is published/closed/archived, or when a duplicated draft row still carries a snapshot; `"live"` otherwise (draft rows built from live problem data).
- Recruiter responses intentionally include correct answers, hidden test cases and weights; candidate-facing serializers in Steps 8–11 must never reuse this representation directly.

#### Error handling

- Invalid state transition / locked content / draft-only delete: `409 Conflict` with a clear message (`"Only draft assessments can be edited."`, `"Assessment must be in draft status to publish."`, etc.).
- Publish validation failures: `400` with field errors (`questions`, `pass_mark`, `duration_minutes`, `non_field_errors`) listing concrete reasons (e.g. `"Question 2 (Two Sum): Coding problems need at least one sample and one hidden test case."`).
- `404` for missing/deleted/foreign-company assessments; mismatched routes.
- `401` unauthenticated; `403` wrong role, demo mutation, suspended company mutation.

### 4. Selectors (`apps/assessments/selectors.py`)

- `get_assessment_for_company(company, assessment_id)`: owned non-deleted assessment with `select_related("company")` and prefetched ordered `questions` + `questions__problem` + problem options/test cases/tags (only needed for live content), raising `NotFound` for missing/deleted/foreign/invalid ids.
- `list_assessments_for_company(company, filters)`: `Assessment.objects.filter(company=company)`, annotated `question_count=Count("questions", distinct=True)` and `total_points=Coalesce(Sum("questions__points"), 0)`, search/status filtering, case-insensitive title sort and duration/pass-mark/timestamp sorting, `.distinct()`, `select_related("company")`.
- Helper to build question content from either snapshot JSON or live `Problem` (with prefetched relations), used by services/serializers.
- Helper `statement_image_ids_referenced_in_snapshots(public_ids)` (or a per-id check) to guard Cloudinary deletion in `problems.services.update_problem`.

### 5. Services (`apps/assessments/services.py`)

General pattern: lock company + assessment rows with `select_for_update()` inside `transaction.atomic()`, re-check company active, raise `NotFound` if row disappears, enforce state rules, serialize inside the transaction so failures roll back cleanly.

- `ensure_company_active(company)` (shared helper) called before mutations; raises `PermissionDenied` with the existing suspended-company message.
- `create_assessment(user, company, validated_data, *, ip="") -> dict`: company lock, create DRAFT with defaults, return serialized detail. Optionally audit `assessment.created` with a summary.
- `update_assessment(user, company, assessment, validated_data, *, ip="") -> dict`: lock, require `DRAFT` (`409`), apply provided fields, save, return detail.
- `delete_assessment(user, company, assessment, *, ip="") -> None`: lock, require `DRAFT` (`409`), soft delete (`deleted_at`), audit `assessment.deleted`.
- `set_assessment_questions(user, company, assessment, questions_data, *, ip="") -> dict`: lock, require `DRAFT` (`409`); validate problem ownership/non-deleted via selectors; replace rows atomically (`delete()` existing `AssessmentQuestion` rows for the assessment and `bulk_create` new ones with order 0..n-1, clearing snapshots); return detail. Use transaction rollback on any error.
- `publish_assessment(user, company, assessment, *, ip="") -> dict`:
  - lock assessment; require `DRAFT` (`409`);
  - validate `duration_minutes > 0`, at least one question, `1 <= pass_mark <= total_points` (collect field errors and raise `ValidationError` with all of them);
  - load each source problem with options/test cases/tags (reject missing/deleted/foreign problems, MCQ option validity, coding sample+hidden requirements);
  - build snapshots for every question (`build_problem_snapshot(problem)`), save snapshots, set status `PUBLISHED`, `published_at = timezone.now()`;
  - audit `assessment.published` with before (`status: "draft"`, question_count/total_points) and after (`status: "published"`, snapshot summary);
  - return detail (which now serves snapshot content).
- `close_assessment(...)`: lock; require `PUBLISHED` (`409`); set status `CLOSED`, `closed_at`; audit `assessment.closed`; return detail.
- `archive_assessment(...)`: lock; require `CLOSED` (`409`); set status `ARCHIVED`, `archived_at`; audit `assessment.archived`; return detail.
- `duplicate_assessment(user, company, assessment, *, ip="") -> dict`: lock source; create a new DRAFT copy with same title, instructions, duration, pass mark and shuffle flags; copy question rows (`problem_id`, `order`, `points`, copied `snapshot`) in one transaction; published/closed/archived timestamps null; return new detail (`201`); audit `assessment.duplicated` (source/target ids). Allowed from any status.
- `build_problem_snapshot(problem) -> dict`: pure function serializing the frozen content described in Decision 6 (captures options ordered, test cases ordered, tags, images with `public_id` + generated URL, limits, starter code, flags, `captured_at` ISO timestamp).
- `serialize_assessment_detail(assessment)` / `serialize_assessment_list_item(assessment)` helpers for views/tests.
- `guard_problem_image_deletion` integration: expose snapshot-reference check and call it from `problems.services.update_problem` before scheduling old image deletion (skip deletion for public IDs still referenced by any `AssessmentQuestion.snapshot`; conservative, avoids broken published snapshots).

### 6. Permissions and endpoints

Base permission pattern (same as `RecruiterProblemView` in Step 5):

```python
class RecruiterAssessmentView(APIView):
    permission_classes = [IsAuthenticated, IsRecruiterSelf]

    def get_permissions(self):
        permissions = [permission() for permission in self.permission_classes]
        if self.request.method not in SAFE_METHODS:
            permissions.append(IsNotDemo())
        return permissions
```

All endpoints under `/api/v1/`, no trailing slash, standard envelope, `Cache-Control: no-store`, with `extend_schema` request/response annotations for Swagger.

| Method | Endpoint | Access | Behavior |
|---|---|---|---|
| `GET` | `/assessments` | Recruiter (demo allowed) | Paginated company-scoped list with `search`, `status`, `sortBy`, `order`, `page`, `limit`; `message: "Assessments retrieved."` |
| `POST` | `/assessments` | Recruiter, non-demo, active company | Create draft (`201`, `"Assessment created."`) |
| `GET` | `/assessments/:id` | Recruiter (demo allowed) | Owned non-deleted detail with questions; `"Assessment retrieved."` |
| `PATCH` | `/assessments/:id` | Recruiter, non-demo, active company | Partial update of draft details/scoring; `409` if not draft; `"Assessment updated."` |
| `DELETE` | `/assessments/:id` | Recruiter, non-demo, active company | Soft delete draft; `409` if not draft; data `{}`, `"Assessment deleted."` |
| `PUT` | `/assessments/:id/questions` | Recruiter, non-demo, active company | Replace ordered questions atomically; draft only; `"Assessment questions updated."` |
| `POST` | `/assessments/:id/publish` | Recruiter, non-demo, active company | Validate + snapshot + DRAFT→PUBLISHED; `"Assessment published."` |
| `POST` | `/assessments/:id/close` | Recruiter, non-demo, active company | PUBLISHED→CLOSED; `"Assessment closed."` |
| `POST` | `/assessments/:id/archive` | Recruiter, non-demo, active company | CLOSED→ARCHIVED; `"Assessment archived."` |
| `POST` | `/assessments/:id/duplicate` | Recruiter, non-demo, active company | Copy to new draft (`201`, `"Assessment duplicated."`); allowed from any status |

Notes:
- Views stay thin: validate query/body with serializers, resolve company with `get_or_create_company_for_owner`, call selectors/services, pass `ip=get_client_ip(request)` to services for audit logs.
- Publish/close/archive/duplicate accept no required body; unknown body fields should be rejected or ignored per existing conventions (document: no body expected; reject unexpected JSON fields if provided).
- Invalid UUIDs in path resolve to `404` via URL converters / selectors.

### 7. Admin and demo seed

- `apps/assessments/admin.py`: register `Assessment` (list status/company/duration/pass mark/created/published, filters status/deleted_at, readonly timestamps) and `AssessmentQuestion` (assessment/problem/order/points).
- `apps/audit/admin.py`: register `AuditLog` read-only.
- `seed_demo_users`: after seeding demo problems, idempotently seed a published demo assessment for the demo recruiter's company (e.g. title `"Full-Stack Screening"`), selecting a subset of the demo problems (coding + MCQ + written) with points, then publishing through the service layer so it gets real snapshots and audit entries. Use `Assessment.all_objects.get_or_create(company=..., title=...)` (or a marker) so re-running the command does not create duplicates; only create questions/publish when newly created.

### 8. Backend tests

Create `apps/assessments/tests/conftest.py` with fixtures (recruiter/other recruiter/candidate/admin/demo recruiter, companies, problems of each type with/growing test cases, a helper to build assessment payloads).

Test suites:
- **Models/constraints (`test_models.py`):** defaults; `duration_minutes > 0` check; `pass_mark >= 0` check; question `points > 0`; unique `(assessment, order)`; ordering; soft-delete managers hide deleted by default and `all_objects` sees them; `PROTECT` on problem deletion (hard delete raises while soft delete works); snapshot JSON persists.
- **Audit (`apps/audit/tests/`):** `record_audit` creates rows with actor/target before/after/ip; admin registration import; audit rows created for publish/close/archive/duplicate/delete in assessment API tests.
- **Permissions/scoping (`test_assessments_api.py`):** unauthenticated `401`; candidate/admin `403`; demo recruiter GET list/detail allowed, POST/PATCH/PUT/DELETE/publish/close/archive/duplicate `403`; suspended company mutations `403` (reads still work); other company's assessment id returns `404` on detail/update/delete/questions/publish/close/archive/duplicate; foreign problem in questions returns `400`; list only contains own company assessments.
- **CRUD and list contract:** create/update/delete draft; strict input rejects unknown/protected fields; defaults; list pagination meta; search (title/instructions, case-insensitive); status filter; sortBy/order for all allowed fields; invalid/unknown query params `400`; soft-deleted hidden from list/detail; delete of non-draft `409`.
- **Questions `PUT`:** sets order from array index; points overrides/defaults; replace semantics (previous rows replaced, snapshots cleared); empty list clears; max 100; duplicate problem IDs rejected; deleted/foreign/unknown problem errors; non-draft `409`; atomic rollback on validation failure.
- **State machine/content locking:** publish only draft; close only published; archive only closed; invalid transitions `409`; PATCH and PUT questions after publish `409`; transitions are idempotency-safe? (state checks reject repeats with `409`); timestamps set; archived terminal.
- **Publish validations:** zero questions `400`; pass mark 0 or above total `400`; valid pass mark equal to total passes; coding problem missing sample or hidden case `400`; MCQ/written accepted; deleted source problem rejected; publish success snapshots every question and `source` becomes `"snapshot"`.
- **Snapshot immutability:** after publishing, editing the source problem (title/statement/options/test cases) or soft-deleting it leaves the published assessment detail unchanged (still returns original snapshot content); deleting/replacing problem statement images does not schedule deletion of public IDs referenced by snapshots (unit/integration test with mocked Cloudinary deletion).
- **Duplicate:** from DRAFT/PUBLISHED/CLOSED/ARCHIVED produces new id, status draft, copied fields/questions/order/points; source unchanged; copied snapshots retained on duplicate draft; publishing duplicate refreshes snapshots from current live problems; audit recorded.
- **Snapshot content:** options include correct flags/order; test cases include sample/hidden and weights; tags/images included; response never exposes Cloudinary public IDs.
- **Seed:** repeated `seed_demo_users` calls create exactly one demo assessment with questions and snapshot; demo assessment is accessible read-only to the demo recruiter.

---

## Part 4 — Frontend Implementation Plan

### 1. Shared infrastructure

- `proxy.ts` already protects `/recruiter/*`; no route-protection changes needed.
- BFF catch-all already forwards all methods with same-origin checks; no new route handlers needed for `/assessments/*`.
- No new frontend dependencies are required.
- `StatusBadge` already maps `draft`, `published`, `closed`, `archived`; reuse it for assessment statuses.

### 2. Types, query helpers and validation

- `src/types/assessment.ts`:
  - `ASSESSMENT_STATUSES` (`draft`, `published`, `closed`, `archived`) and `AssessmentStatus`.
  - `ASSESSMENT_SORT_FIELDS` (`createdAt`, `updatedAt`, `title`, `durationMinutes`, `passMark`) and `AssessmentSortField`; reuse/expose `SortOrder` conventions.
  - Constants/limits: title/instructions lengths, duration bounds (1–1440, default 60), pass mark range (0–1,000,000), question points bounds (1–1000), max questions (100).
  - `AssessmentListItem`, `AssessmentDetail`, `AssessmentQuestionItem` (including `source: "live" | "snapshot"`, `problem` content types reusing problem shaping/types where practical), create/update payloads, questions PUT payload types, `AssessmentListFilters`.
  - `PUBLISH_CHECK` helper types/constants if needed.
- `src/lib/assessment-query.ts` (mirroring `problem-query.ts`):
  - `DEFAULT_ASSESSMENT_FILTERS`, `parseAssessmentListFilters` (sanitizes status/sort/order/page/limit/search), `assessmentFiltersToSearchParams`, `buildAssessmentListPath`, `hasActiveAssessmentFilters`.
- `src/lib/validations/assessment.ts`:
  - Zod schemas matching backend rules: details step fields (title required/≤200, instructions ≤10000, duration whole number 1–1440), scoring step (pass mark whole number 0–1,000,000, shuffle booleans), question selection (1–100, unique problems, points whole number 1–1000).
  - Publish checklist helper: `getAssessmentPublishIssues(details/questions)` returning human-readable issues (no questions, duration ≤ 0, pass mark ≤ 0 or > total, coding question lacks sample or hidden test case), used on the Review/Publish step and publish error display.

### 3. Assessment list — `/recruiter/assessments`

- Server page `src/app/(protected)/recruiter/assessments/page.tsx` (`metadata`, async `searchParams` per Next 16) + sibling `loading.tsx` skeleton:
  - Sanitize filters with `parseAssessmentListFilters`, build path.
  - Fetch `/assessments?...` and `/users/me` in parallel via `serverFetch`; handle `401` with redirect to `/login?next=/recruiter/assessments`.
  - Render header with "New assessment" action (disabled with title for demo accounts, link to `/recruiter/assessments/new` otherwise), demo read-only banner, and `<AssessmentsList initialData initialFilters isDemo />`.
- Client `src/components/modules/assessments/assessments-list.tsx`:
  - URL-synced filters via `useUrlFilters` + debounced search (300 ms); TanStack Query key `["assessments", queryPath]` with `initialData` only for initial path and `keepPreviousData`; reset page on filter/sort changes.
  - Filter bar: search, status select, sort by select, order select, clear filters.
  - `DataTable` columns: title (link to detail), status badge, questions count, scoring (total points / pass mark), duration, shuffle flags, updated date (UTC), actions: View (link), Duplicate (confirm dialog, disabled for demo), Delete (draft only, destructive confirm, disabled for demo).
  - Mutations via `apiClient` (`POST /assessments/:id/duplicate`, `DELETE /assessments/:id`), success/error toasts, step back if deleting last item on a later page, invalidate `["assessments"]`; duplicate navigates to the new draft detail or wizard `?id=` (decide: navigate to `/recruiter/assessments/new?id=<newId>` so the recruiter can edit, or detail; pick one consistently in implementation — recommended detail with an Edit draft affordance).
  - Distinct states: skeleton loading, error banner with retry, empty assessment list (with create CTA), no-matches for active filters, out-of-range page with go-to-first-page, fetching indicator; pagination wired to `meta` via shared `Pagination`.

### 4. Creation wizard — `/recruiter/assessments/new` (and `?id=` draft editing)

- Server page `src/app/(protected)/recruiter/assessments/new/page.tsx` (`metadata`, sibling `loading.tsx`):
  - Read optional `id` from async `searchParams`; validate UUID (`notFound()` if malformed).
  - Edit mode: fetch `/assessments/:id`, `/problems?limit=10` (initial problem picker page), `/users/me` in parallel; handle `401` redirect (preserving encoded `next`), `404` → `notFound()`, demo banner.
  - Create mode: fetch `/problems?limit=10` and `/users/me`; redirect `401`.
  - Pass initial assessment (when editing), initial problems page, and `isDemo` into `AssessmentWizard`.
- Client `src/components/modules/assessments/assessment-wizard.tsx`:
  - 5-stage step indicator per §5.1: **Details → Questions → Scoring & Rules → Review → Publish** (top-level step state in client; URL step param optional; accessible step headings/`aria-current`).
  - **Details step:** title, instructions (textarea with counter), duration minutes, validation via Zod; Save/Next persists draft.
  - **Questions step:** problem picker using TanStack Query against `/problems` (search, type, difficulty, pagination via existing filters/path helpers) with initialData from the server page; show title/type/difficulty/points and disable adding already-selected problems; selected questions list with reorder up/down, per-question points input (default problem points), remove, running total score; validation (max 100, unique, points bounds).
  - **Scoring & Rules step:** pass mark input, shuffle questions/options switches; display total score and inline pass-mark range hint (`1..total` to publish); instructions may also be revisited here if not in Details (keep Details owns instructions; Scoring owns pass mark + shuffles).
  - **Review step:** read-only summary of details, scoring/rules, questions (with snapshot/live content previews and points), total score vs pass mark, and a publish checklist using `getAssessmentPublishIssues`.
  - **Publish step:** final confirmation with checklist status and actions: **Save draft** (when create/edit, disabled for demo) and **Publish** (disabled while issues exist or pending; demo read-only).
  - **Progressive draft persistence:** validate current step, then on first save/step advance create the draft via `POST /assessments` (store returned id; subsequent saves use `PATCH /assessments/:id` for details/scoring and `PUT /assessments/:id/questions` when questions changed). If editing `?id=`, load initial state from the server assessment (draft only; non-draft assessments redirect/not-found or show read-only notice). If the assessment is not a draft, block editing with a clear message.
  - On publish: flush pending saves, call `POST /assessments/:id/publish`, toast `"Assessment published."`, invalidate `["assessments"]`, navigate to `/recruiter/assessments/:id`.
  - Error handling: map `ApiError` fields with `mapApiErrors` (including `questions`, `pass_mark`, `duration_minutes`, `non_field_errors`); show inline field errors and toasts; keep user input on failure; handle `409` conflicts by refreshing state/message; demo users see read-only banner with fields disabled and no save/publish actions.
  - Component breakdown under `src/components/modules/assessments/`: `assessment-wizard.tsx`, `wizard-steps.tsx` (step indicator), `details-step.tsx`, `questions-step.tsx` (plus `problem-picker.tsx`, `selected-questions.tsx`), `scoring-step.tsx`, `review-step.tsx`, `publish-step.tsx`, `assessment-status-badge.tsx` (thin wrapper around `StatusBadge` if helpful), `assessment-formatters.ts`.

### 5. Assessment detail — `/recruiter/assessments/[id]`

- Server page `src/app/(protected)/recruiter/assessments/[id]/page.tsx` (`metadata`, sibling `loading.tsx`):
  - Validate `id` UUID (`notFound()` otherwise); fetch `/assessments/:id` and `/users/me` via `serverFetch`; `401` → login redirect with encoded `next`; `404` → `notFound()`.
  - Render header (title, status badge, timestamps), demo banner, and pass initial data to client `<AssessmentDetail assessment initial... isDemo />`.
- Client `src/components/modules/assessments/assessment-detail.tsx`:
  - Metadata: status, duration, pass mark vs total points, question count, shuffle questions/options, created/published/closed/archived dates, instructions (`whitespace-pre-wrap`, plain text only).
  - Questions list in order: points, type/difficulty badges, source badge (`Snapshot` vs `Live`), statement/constraints, starter code/limits, MCQ options with correct answers marked, test cases with Sample/Hidden labels and weights, tags/images (rendered safely; images via `next/image` where configured).
  - Status-dependent actions (hidden/disabled for demo with tooltip/title explaining read-only):
    - `DRAFT`: **Edit draft** (link to `/recruiter/assessments/new?id=<id>`), **Publish** (confirm dialog; calls publish; on 400 display validation issues), **Duplicate**, **Delete** (destructive confirm; soft delete; on success navigate to `/recruiter/assessments`).
    - `PUBLISHED`: **Close** (confirm; calls close), **Duplicate**.
    - `CLOSED`: **Archive** (confirm; calls archive), **Duplicate**.
    - `ARCHIVED`: **Duplicate** only.
  - Duplicate creates a new draft and navigates to it (detail or wizard; keep consistent with list behavior). All mutations use `apiClient`, toasts, `router.refresh()` and/or TanStack Query invalidation of `["assessments"]`.
  - Show friendly inline errors for `409` state conflicts and publish validation failures; refetch on stale state.

### 6. Navigation

- Update `src/components/shared/app-shell.tsx` recruiter nav items to add `Assessments` (`/recruiter/assessments`, `ClipboardList` icon) between Overview and Problems.

---

## Part 5 — Business Workflow

1. Recruiter opens `/recruiter/assessments`; backend resolves their company and returns only that company's non-deleted assessments.
2. Recruiter launches the wizard: fills Details, selects ordered problems from the problem bank with points, sets pass mark and shuffling rules, reviews and saves/publishes. Drafts are persisted progressively (`POST`, `PATCH`, `PUT questions`).
3. Server validates every request strictly; draft updates are limited to `DRAFT`; all mutations are scoped to the owner company and blocked for demo/suspended accounts.
4. On publish, the server locks rows, validates the publish rules, snapshots every question's full problem content, transitions `DRAFT → PUBLISHED`, timestamps the change and writes an audit log.
5. After publish, the assessment's questions are served from snapshots and cannot be edited; problem bank changes or soft deletes do not alter the published assessment. The recruiter can duplicate it to a new draft (copying snapshots), then edit and republish.
6. `close` stops new invitations/starts (enforced in later steps); attempts in progress may finish. `archive` is the terminal state. Drafts can be soft-deleted.
7. Detail/list actions show only valid transitions for the current status; invalid transitions are rejected server-side with `409`.

---

## Part 6 — Security Checklist

- **Access control:** every endpoint requires authenticated, exact-role recruiter (`IsRecruiterSelf`) and non-demo on mutations; candidates/admins get `403`; unauthenticated `401`.
- **Company isolation:** all selectors/services filter by the recruiter's company; foreign assessment IDs and foreign problem IDs in `PUT questions` are rejected (`404` for resources, `400` field error for payload entries); never leak existence of other companies' assessments.
- **Suspended companies:** mutations return `403` with the existing message; reads allowed.
- **Content locking:** published/closed/archived assessments cannot be modified; only publish-time snapshots are served for them; strict serializers reject protected fields (`status`, `company`, `snapshot`, timestamps, etc.).
- **Demo accounts:** read-only at permission and UI level (disabled actions/forms, read-only banner).
- **Snapshot privacy:** recruiter-only detail responses include hidden test cases/correct answers; future candidate-facing serializers (Steps 8–11) must build from snapshot data while excluding hidden/secret fields. Snapshot Cloudinary public IDs are internal only and never serialized to clients (return URLs only).
- **Asset safety:** don't schedule deletion of problem images referenced by snapshots.
- **Content safety:** plain-text rendering (`whitespace-pre-wrap`), no raw HTML/Markdown injection; length bounds on all text inputs.
- **Audit:** publish/close/archive/duplicate/delete write audit rows with actor IP via `get_client_ip`; never store secrets.
- **BFF/CSRF:** existing same-origin check on unsafe methods applies to new POST/PATCH/PUT/DELETE requests.

---

## Part 7 — Failure Handling

- Invalid input → `400` envelope with field errors mapped back to inputs (`mapApiErrors`); nested question errors shown in the Questions/Review area.
- Publish validation failures → `400` with concrete field messages; the wizard Review/Publish step also computes the checklist client-side before calling the API.
- Invalid state transitions / edits after publish / deleting non-draft → `409`; UI shows the message, refreshes state and only offers valid actions.
- Unknown/foreign/deleted assessment or problem → `404` (page `notFound()`) or `400` field error in `PUT questions`.
- Demo/wrong-role/suspended company → `403`; UI hides/disables mutations for demo; toasts for other rejections.
- API down/BFF failures → existing BFF error envelope; list/form/detail show error banner/retry or toast without losing form state; wizard keeps in-progress state and allows retrying saves.
- Transaction failure → rollback; no partial question replacement, snapshot gaps or state changes.
- Soft-deleted assessment → hidden from list/detail (`404` on detail); disappears after refresh.
- Duplicate/concurrent publish or edit → row locks serialize; second conflicting transition gets `409`.

---

## Part 8 — Files to Create or Change

### Backend

| Path | Status | Purpose |
|---|---|---|
| `devscore_backend/apps/audit/__init__.py` | new | App package. |
| `devscore_backend/apps/audit/apps.py` | new | App config (`name = "apps.audit"`). |
| `devscore_backend/apps/audit/models.py` | new | `AuditLog`. |
| `devscore_backend/apps/audit/services.py` | new | `record_audit` helper. |
| `devscore_backend/apps/audit/admin.py` | new | Read-only admin registration. |
| `devscore_backend/apps/audit/migrations/0001_initial.py` | new | Schema/migration. |
| `devscore_backend/apps/audit/tests/...` | new | Audit service tests. |
| `devscore_backend/apps/assessments/__init__.py` | new | App package. |
| `devscore_backend/apps/assessments/apps.py` | new | App config (`name = "apps.assessments"`). |
| `devscore_backend/apps/assessments/models.py` | new | `Assessment`, `AssessmentQuestion`. |
| `devscore_backend/apps/assessments/serializers.py` | new | Strict inputs, query validation and output serializers. |
| `devscore_backend/apps/assessments/selectors.py` | new | Company-scoped reads, filters, snapshot-reference helper. |
| `devscore_backend/apps/assessments/services.py` | new | CRUD, questions replacement, publish/close/archive/duplicate, snapshots, audit calls. |
| `devscore_backend/apps/assessments/views.py` | new | Thin API views. |
| `devscore_backend/apps/assessments/urls.py` | new | Assessment routes. |
| `devscore_backend/apps/assessments/permissions.py` | new (optional) | Recruiter assessment permission view base if useful. |
| `devscore_backend/apps/assessments/admin.py` | new | Admin registrations. |
| `devscore_backend/apps/assessments/migrations/0001_initial.py` | new | Schema/migration. |
| `devscore_backend/apps/assessments/tests/...` | new | Model, permissions, CRUD, questions, state machine, publish, snapshot, duplicate and seed tests. |
| `devscore_backend/apps/core/exceptions.py` (or shared module) | existing | Promote/export shared `Conflict` (409). |
| `devscore_backend/apps/accounts/services.py` | existing | Import/re-export shared `Conflict` so existing imports keep working. |
| `devscore_backend/apps/companies/services.py` | existing | Shared active-company guard helper. |
| `devscore_backend/apps/problems/services.py` | existing | Reuse shared active-company guard; guard image deletion against snapshot references. |
| `devscore_backend/apps/accounts/management/commands/seed_demo_users.py` | existing | Idempotent demo assessment seeded via services. |
| `devscore_backend/devscore_backend/settings/base.py` | existing | Add `"apps.audit"` and `"apps.assessments"` to `LOCAL_APPS`. |
| `devscore_backend/devscore_backend/api_urls.py` | existing | Include `apps.assessments.urls` before the catch-all. |

### Frontend

| Path | Status | Purpose |
|---|---|---|
| `devscore_frontend/src/types/assessment.ts` | new | Assessment/question types, statuses, sort fields, limits and payloads. |
| `devscore_frontend/src/lib/assessment-query.ts` | new | Filter defaults, URL parsing/serialization and list path builder. |
| `devscore_frontend/src/lib/validations/assessment.ts` | new | Zod schemas matching backend rules + publish checklist helper. |
| `devscore_frontend/src/app/(protected)/recruiter/assessments/page.tsx` | new | Server-rendered assessment list page. |
| `devscore_frontend/src/app/(protected)/recruiter/assessments/loading.tsx` | new | List skeleton. |
| `devscore_frontend/src/app/(protected)/recruiter/assessments/new/page.tsx` | new | Wizard server page (create + `?id=` draft edit). |
| `devscore_frontend/src/app/(protected)/recruiter/assessments/new/loading.tsx` | new | Wizard skeleton. |
| `devscore_frontend/src/app/(protected)/recruiter/assessments/[id]/page.tsx` | new | Assessment detail server page. |
| `devscore_frontend/src/app/(protected)/recruiter/assessments/[id]/loading.tsx` | new | Detail skeleton. |
| `devscore_frontend/src/components/modules/assessments/assessments-list.tsx` | new | Client list with URL filters, table, actions and states. |
| `devscore_frontend/src/components/modules/assessments/assessment-wizard.tsx` | new | 5-step wizard shell and draft persistence. |
| `devscore_frontend/src/components/modules/assessments/wizard-steps.tsx` | new | Step indicator/accessibility. |
| `devscore_frontend/src/components/modules/assessments/details-step.tsx` | new | Details step form. |
| `devscore_frontend/src/components/modules/assessments/questions-step.tsx` | new | Questions step (problem picker + selected list). |
| `devscore_frontend/src/components/modules/assessments/problem-picker.tsx` | new | Problem search/filter/pagination picker. |
| `devscore_frontend/src/components/modules/assessments/selected-questions.tsx` | new | Ordered selected questions with points/reorder/remove. |
| `devscore_frontend/src/components/modules/assessments/scoring-step.tsx` | new | Pass mark and shuffle rules step. |
| `devscore_frontend/src/components/modules/assessments/review-step.tsx` | new | Summary + publish checklist. |
| `devscore_frontend/src/components/modules/assessments/publish-step.tsx` | new | Confirm/save draft/publish actions. |
| `devscore_frontend/src/components/modules/assessments/assessment-detail.tsx` | new | Detail view and status-dependent actions. |
| `devscore_frontend/src/components/modules/assessments/assessment-formatters.ts` | new | Date/status/points formatting helpers. |
| `devscore_frontend/src/components/shared/app-shell.tsx` | existing | Add Assessments navigation link. |

### Documentation (after implementation)

| Path | Status | Purpose |
|---|---|---|
| `docs/step6_plan.md` | new | This plan. |
| `docs/project_plan.md` | existing (after implementation) | Mark Step 6 implemented and update baseline. |
| `.opencode/implementation-notes/06-assessments.md` | new (after implementation) | Implementation summary and verification results. |
| `AGENTS.md` | existing (after implementation) | Refresh stale baseline if appropriate. |

---

## Part 9 — Tests and Verification

### Verification commands

- Backend:
  - `.\venv\Scripts\python.exe devscore_backend\manage.py check`
  - `.\venv\Scripts\python.exe devscore_backend\manage.py makemigrations --check --dry-run`
  - `.\venv\Scripts\ruff.exe check devscore_backend`
  - `.\venv\Scripts\python.exe -m pytest devscore_backend`
  - `cd devscore_backend; ..\venv\Scripts\mypy.exe apps devscore_backend --config-file pyproject.toml`
  - `.\venv\Scripts\python.exe devscore_backend\manage.py spectacular --file NUL --validate`
- Frontend (`devscore_frontend/`):
  - `npm run lint`
  - `npm run typecheck`
  - `npm run build`

### Manual flows

- Demo recruiter sees read-only assessment list/detail (seeded published assessment) and cannot create/edit/publish/close/archive/duplicate/delete.
- Create assessment through wizard: details → select questions/reorder/points → scoring pass mark/shuffles → review checklist → publish; verify draft persistence across steps/reload and error mapping.
- Publish validation failures surfaced (no questions, pass mark outside total, coding problem missing sample/hidden case).
- After publish: edit/soft-delete source problem and verify assessment detail still shows snapshot content; verify locked content (no edit actions, server `409` if forced); close, archive, duplicate; timestamp updates.
- List search/filter/sort/page in URL, empty/no-match/out-of-range states, 404 detail, 401 redirect.
- API error/retry states and demo read-only UI.

---

## Part 10 — Suggested Implementation Order

1. Add `apps/audit` model/service/admin/migration/tests; promote shared `Conflict` and active-company helper; register apps in settings.
2. Add `apps/assessments` models/migration/admin, then serializers, selectors, services, views, URLs.
3. Implement snapshot builder, publish validations, state transitions, duplication and audit logging; add image-deletion guard in problem updates.
4. Write backend tests for models, permissions, CRUD/list, questions, state machine, publish, snapshots, duplicate and seed; run backend checks.
5. Extend `seed_demo_users` with an idempotent published demo assessment.
6. Add frontend types, query helpers and Zod schemas; add shared reusable pieces if gaps appear.
7. Build `/recruiter/assessments` list + `loading.tsx` and update `AppShell` navigation.
8. Build `/recruiter/assessments/new` wizard (steps, problem picker, draft persistence, publish) + `loading.tsx`.
9. Build `/recruiter/assessments/[id]` detail + status actions + `loading.tsx`.
10. Run full backend/frontend verification and manual flows; update `docs/project_plan.md`, `AGENTS.md` and add `.opencode/implementation-notes/06-assessments.md`.

---

## Part 11 — Acceptance Criteria

- [ ] Recruiters can create, list, view, edit (drafts only), soft-delete (drafts only), duplicate and transition assessments scoped to their own company.
- [ ] Assessment list supports URL-synced search (title/instructions), status filter, sorting (`createdAt`, `updatedAt`, `title`, `durationMinutes`, `passMark`), ordering and pagination with strict query validation.
- [ ] `PUT /assessments/:id/questions` replaces ordered questions atomically, validates ownership/non-deleted problems, bounds, duplicates and points; draft only.
- [ ] State machine `DRAFT → PUBLISHED → CLOSED → ARCHIVED` is enforced server-side; invalid transitions and edits to locked content return `409`.
- [ ] Publish validates ≥1 question, duration > 0, `1 <= pass_mark <= total_points`, coding sample + hidden test cases, and live non-deleted source problems.
- [ ] Publishing snapshots full question content; later problem edits/soft deletes do not change live or past assessments; snapshot images are not deleted while referenced.
- [ ] Duplicate creates a new draft copy of details/questions/points/order/snapshots; republishing refreshes snapshots from current live problems.
- [ ] Audit logs record publish/close/archive/duplicate/delete with actor, target, before/after summary and IP; `apps/audit` has model/service/admin/migration/tests.
- [ ] Candidates, admins and unauthenticated users cannot access recruiter assessment endpoints; demo recruiters are read-only; suspended companies receive `403` on mutations; other companies' resources return `404`.
- [ ] Demo recruiter has an idempotently seeded published assessment built from demo problems.
- [ ] `/recruiter/assessments` has URL-synced filters, pagination, loading/empty/no-match/out-of-range/error states and actions (view/duplicate/delete draft).
- [ ] `/recruiter/assessments/new` (with optional `?id=` draft edit) implements the 5-step wizard (Details → Questions → Scoring & Rules → Review → Publish) with Zod rules matching backend, progressive draft saving, publish checklist and field error mapping.
- [ ] `/recruiter/assessments/[id]` shows metadata, instructions, questions (live/snapshot content) and status-dependent actions (Edit draft/Publish/Close/Archive/Duplicate/Delete) with confirmations and toasts.
- [ ] Recruiter navigation includes Assessments; `/recruiter/*` route protection and BFF origin checks remain effective.
- [ ] All backend checks/tests (Django check, migrations, Ruff, pytest, mypy, schema) and frontend lint/typecheck/build pass.
- [ ] `docs/project_plan.md`, `AGENTS.md` and `.opencode/implementation-notes/06-assessments.md` are updated after implementation.

---

## Part 12 — Open Decisions to Confirm Before Implementation

1. **Archive only from `CLOSED`** (strict linear state machine) vs allowing `PUBLISHED → ARCHIVED` directly. *Recommendation: strict linear per §5.5.*
2. **Delete is draft-only soft delete** vs allowing soft delete from any status. *Recommendation: draft-only; use close/archive for live assessments.*
3. **Duplicate copies snapshots and republishing refreshes snapshots from the current problem bank** vs copying live problem references only. *Recommendation: copy snapshots and refresh on republish.*
4. **Minimal `apps.audit` now** (model/service/admin; read API in Step 13) vs deferring audit entirely. *Recommendation: implement minimal audit now because Step 6 explicitly requires audit logs.*
5. **Wizard progressively persists drafts** (create draft on first save/step advance, then PATCH/PUT as the recruiter moves through steps) vs holding all state client-side until final save/publish. *Recommendation: progressive persistence.*
6. **Duplicate/delete navigation destination:** after duplicate, navigate to the new draft detail vs directly to the wizard. *Recommendation: navigate to the new draft detail (with an “Edit draft” action), matching the list/detail action model.*
7. **Publish close/archive body:** reject unexpected JSON body fields vs ignore. *Recommendation: reject unknown body fields for consistency with strict input handling (or explicitly allow empty body only).*
8. **Upper sanity bounds** (`duration_minutes` 1–1440, `pass_mark` ≤ 1,000,000, max 100 questions) and question points 1–1000. *Recommendation: adopt these bounds and mirror them in Zod; adjust if product wants different limits.*
