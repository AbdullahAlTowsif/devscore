# Step 5 — Problem Bank: Review and Implementation Plan

> Status: implemented (see `.opencode/implementation-notes/05-problem-bank.md`).
> Sources: `developer-assessment-platform-requirement.md` (§3.1, §4 permissions, §5.1, §6 Problem Bank, §7 Business Rules, §8 Database Design, §10.1–10.2, §11 Frontend, §12 Routes, §13 Security, §14 Cloudinary, §16 Edge Cases, §17 Code Quality), `docs/project_plan.md` (Step 5), `docs/step4_plan.md`, and a static review of the current `devscore_backend/` and `devscore_frontend/` code.
> Scope: recruiter problem bank with Coding, MCQ and Written problems, tags, MCQ options, sample/hidden test cases, search/filter/sort/pagination, soft delete and company scoping, plus the recruiter problem list and create/edit UI.

---

## Part 1 — Project Review

### What is already solid

- **Roadmap alignment:** Steps 1–4 are implemented — split settings, custom `accounts.User`, DRF success/error envelopes, pagination, throttles, health endpoint, Celery/Redis wiring, Swagger, Argon2 hashing, authentication with demo login, account security, candidate/company profiles and verified uploads.
- **Foundation and conventions:** API routes are mounted under `/api/v1/` with no trailing slash (`devscore_backend/devscore_backend/api_urls.py`); the `{ success, message, data }` / `{ success, message, errors }` envelope is handled by `apps/core/renderers.py` and `apps/core/exceptions.py`; `StandardPagination` provides `page`/`limit` plus `{ items, meta }` (`apps/core/pagination.py`).
- **Auth and security:** verified JWT authentication, role/exact-role permissions (`HasRole`, `IsRecruiterSelf`, `IsCandidateSelf` in `apps/core/permissions.py`), read-only demo guard (`IsNotDemo` in `apps/accounts/permissions.py`), httpOnly-cookie BFF with same-origin checks on unsafe methods (`src/app/api/[...path]/route.ts`), and role-based route protection in `src/proxy.ts` (`/recruiter/*` recruiter-only).
- **Reusable base models:** UUID primary keys, timestamps, and `SoftDeleteModel` with default `objects` hiding deleted rows and `all_objects` escape hatch (`apps/core/models.py`). `Company` is owned 1:1 by a recruiter and has a non-negative credit balance constraint.
- **Upload infrastructure:** intent-based signed Cloudinary uploads with server-side verification (`apps/core/models.py` `UploadIntent`, `apps/core/uploads.py`, `apps/core/integrations/cloudinary.py`) and reusable `FileUpload`/`TagInput`/`ConfirmDialog` frontend components.
- **Frontend patterns:** Server Components use `serverFetch`, browser code uses `apiClient` through the BFF, forms use `@tanstack/react-form` + Zod, and shared UI (`DataTable`, `EmptyState`, `StatusBadge`, `StatCard`, `AppShell`, loading skeletons) is in place.

### Gaps and issues noticed during review

| Priority | Finding | Relevance to Step 5 |
|---|---|---|
| High | `apps/problems` does not exist yet; `LOCAL_APPS` only has `accounts`, `companies`, `core`. | New app, models, migration, URL include and settings registration are required. |
| High | `HasRole` lets staff/admin bypass role checks, but admins have no `Company`; `/problems` is recruiter-only in §10.2. | Use exact-role `IsRecruiterSelf` (no admin bypass) for Step 5 so company scoping works; admin moderation belongs to Step 13. |
| High | Step 5 endpoints exist only in the spec; no problem/options/test-case/tag models or endpoints exist. | Core Step 5 functionality must be built. |
| High | The spec lists test-case endpoints but no MCQ-option endpoints. | MCQ options must be saved inline through `/problems` create/update; test cases need either only the dedicated endpoints or inline nested support as well (decision below). |
| High | `UploadIntent.Purpose` supports only avatar/resume/logo, while requirement §14 lists “images in problem statements” and `docs/step4_plan.md` deferred problem statement images to Step 5. Step 5 endpoint/model spec does not define image fields or endpoints. | Scope decision required: implement problem-image uploads now or explicitly defer. |
| Medium | Soft delete exists in `core` but no feature app uses it yet. | `Problem` should inherit `SoftDeleteModel`; default querysets must hide deleted problems from list/detail/test-case access. |
| Medium | Frontend lacks shared `SearchInput`, `Pagination`, `useDebounce` and `useUrlFilters`, which §11 lists as reusable pieces. | Add them in Step 5 for the problem list and reuse in later steps. |
| Medium | Existing `DataTable` is presentational only (no pagination or row actions). | Wrap it with pagination controls and action columns; keep it generic. |
| Medium | No filtering/search/sort pattern is established in feature apps yet; DRF filter backends are configured but unused. | Put filtering/search/sorting in `problems/selectors.py` and validate query params explicitly. |
| Medium | `Company.status = suspended` is not enforced on profile mutations, although §16 says suspended companies cannot perform new actions. | Optionally enforce active company on problem mutations; profile behavior is existing debt outside this step. |
| Low | Root `AGENTS.md` says only Step 1 is implemented and references `devscore_backend/api_urls.py`, while the actual file is `devscore_backend/devscore_backend/api_urls.py` and Steps 2–4 plus implementation notes exist. | Documentation drift; update `docs/project_plan.md` and implementation notes after Step 5. |

---

## Part 2 — Recommended Step 5 Decisions

1. **Exact recruiter permissions for this step.** All problem-bank endpoints require an authenticated user with `role == "recruiter"` and no staff/admin bypass. Admins view/modify problems through admin endpoints in Step 13. Mutations require a non-demo account.
2. **Company scoping via ownership.** All problem queries filter to the recruiter’s company (`get_or_create_company_for_owner`); another company’s problem or test case returns `404` (not `403`) to avoid leaking existence. Tags are global canonical labels.
3. **Problem type is immutable after creation.** Changing `type` on PATCH is rejected so options/test cases and coding settings cannot be orphaned.
4. **Type-specific fields on one model.** Coding limits, allowed languages and per-language starter code live on `Problem`; MCQ options and coding test cases live in related models. Written problems use only common fields.
5. **Options are nested in problem writes; test cases have dedicated endpoints.** Because the spec defines no MCQ-option endpoint, `/problems` create/update accepts inline `options` and replaces them atomically. Recommended: also accept optional inline `test_cases` on create/update for atomic form saves while keeping the dedicated test-case endpoints for granular CRUD (needs approval; see Open Decisions).
6. **Soft delete for problems; hard delete for test cases.** `DELETE /problems/:id` sets `deleted_at` and hides the problem by default. Test cases are owned child rows removed directly.
7. **No publish-time validation in Step 5.** Drafts may be incomplete (e.g. coding problem without sample/hidden cases). Step 6 assessment publishing enforces “at least one sample and one hidden test case”.
8. **Plain-text statements by default.** Statements are stored and displayed as plain text (preserving line breaks) — no raw HTML rendering. If Markdown is added later, it must be sanitized. Recruiter responses include correct answers and hidden cases; candidate-facing APIs in later steps must never expose them.
9. **Problem statement images are a scope decision.** Recommended: implement basic image support now by extending the existing upload-intent flow with a `problem_image` purpose and a problem image field, since Step 4 deferred it to Step 5. Otherwise explicitly document the deferral.

---

## Part 3 — Backend Implementation Plan

### 1. App setup and configuration

- Create `devscore_backend/apps/problems/` with `__init__.py`, `apps.py` (`name = "apps.problems"`), `models.py`, `serializers.py`, `services.py`, `selectors.py`, `views.py`, `urls.py`, `admin.py`, `permissions.py` (if needed), `migrations/`, and `tests/`.
- Add `"apps.problems"` to `LOCAL_APPS` in `devscore_backend/devscore_backend/settings/base.py`.
- Include `path("", include("apps.problems.urls"))` in `devscore_backend/devscore_backend/api_urls.py` before the catch-all `ApiNotFoundView`.
- No new Python dependencies are required for core Step 5.

### 2. Models and migration

All models use UUID primary keys via core base models. Add Django admin registration for `Problem`, `Tag`, `MCQOption` and `TestCase`.

#### `apps/problems/models.py` — `Problem(SoftDeleteModel)`

- `company`: FK → `companies.Company` (`on_delete=CASCADE`, `related_name="problems"`).
- `type`: choices `coding` / `mcq` / `written`; `db_index=True`.
- `title`: `CharField(max_length=200)`.
- `statement`: `TextField(max_length=10000)`.
- `constraints`: `TextField(max_length=5000, blank=True)` for coding problems.
- `difficulty`: choices `easy` / `medium` / `hard`, default `medium`, `db_index=True`.
- `points`: positive integer with explicit `CheckConstraint(condition=Q(points__gt=0), name="problem_points_positive")`; serializer bound e.g. 1–1000.
- Coding fields:
  - `allowed_languages`: `JSONField(default=list)` with allowed codes `python`, `javascript`, `java`, `cpp` (matches §6 languages).
  - `starter_code`: `JSONField(default=dict)` mapping language code → starter source (supports “starters” per language; avoids a second model).
  - `time_limit_ms`: positive integer (e.g. 100–10000, default 2000).
  - `memory_limit_mb`: positive integer (e.g. 16–512, default 256).
- MCQ field:
  - `allow_multiple_answers`: `BooleanField(default=False)` (single vs multiple answer).
- `tags`: `ManyToManyField("problems.Tag", related_name="problems", blank=True)`.
- Indexes: `(company, type)`, `(company, difficulty)`, `(company, deleted_at)`, plus K/FK and timestamp indexes inherited from base fields.
- Soft delete inherited (`deleted_at`, `objects` hiding deleted rows, `all_objects`).

Type-specific validation rules:
- **Coding:** at least one allowed language; starter code keys only allowed languages (and values bounded in length); time/memory limits in range; no MCQ options; test cases allowed.
- **MCQ:** 2–10 options; at least one correct; single-answer problems require exactly one correct option; no test cases/coding settings.
- **Written:** common fields only (title, statement, difficulty, points, tags); reject coding/MCQ-specific fields.

#### `Tag`

- `id` UUID, `name` `CharField(max_length=50)`, timestamps as needed.
- Global/canonical shared tags (spec lists `Tag | name` with no company FK).
- Case-insensitive uniqueness via `UniqueConstraint(Lower("name"), name="tag_name_ci_unique")`; trim whitespace; reuse tags ignoring case on problem save.
- No tag create/update/delete endpoint in the spec; tags are created implicitly through problem writes and listed via `/tags`.

#### `MCQOption`

- `problem`: FK → `Problem` (`on_delete=CASCADE`, `related_name="options"`).
- `text`: `CharField(max_length=1000)`.
- `is_correct`: `BooleanField(default=False)`.
- `order`: `PositiveSmallIntegerField()`.
- Constraints: `UniqueConstraint(fields=["problem", "order"], name="mcqoption_unique_order_per_problem")`; `CheckConstraint(condition=Q(order__gte=0), name="mcqoption_order_nonnegative")`.
- Options are replaced/updated atomically when saving MCQ problems.

#### `TestCase`

- `problem`: FK → `Problem` (`on_delete=CASCADE`, `related_name="test_cases"`).
- `input`: `TextField(blank=True)`.
- `expected_output`: `TextField()`.
- `is_sample`: `BooleanField(default=False, db_index=True)`.
- `weight`: positive integer, default 1, with `CheckConstraint(condition=Q(weight__gt=0), name="testcase_weight_positive")`.
- Only coding problems may own test cases. Hidden vs sample is explicit in recruiter responses only.

#### Migration

- Add `apps/problems/migrations/0001_initial.py` containing the four models, constraints and indexes.
- If problem statement images are approved, also add `UploadIntent.Purpose.PROBLEM_IMAGE` (image, max 2 MB, public delivery) and a `statement_images` field on `Problem`, generating a `core` migration (`0002_...`) plus the problem model field.

### 3. Permissions and ownership

- All Step 5 endpoints: `IsAuthenticated` + `IsRecruiterSelf` (exact recruiter role, no admin bypass).
- Mutations (`POST`, `PATCH`, `DELETE`) additionally require `IsNotDemo`.
- Status codes:
  - unauthenticated → `401`;
  - candidate/admin → `403`;
  - demo recruiter → GET allowed, mutations `403`;
  - other company’s problem/test case → `404` (scoped queryset);
  - mismatched `problem id` + `case id` → `404`.
- Every selector/query filters by `problem.company.owner == request.user`, resolving the company through `get_or_create_company_for_owner`.
- Test-case access resolves through an owned, non-deleted problem only.
- Optionally reject mutations when `company.status != active` with `403` (matches §16 edge case).
- Reject unknown/protected fields via `StrictInputSerializerMixin` (`company`, `id`, `deleted_at`, timestamps, computed fields).

### 4. Endpoints and contracts

All under `/api/v1/`, no trailing slash, standard envelope:

| Method | Endpoint | Access | Behavior |
|---|---|---|---|
| `GET` | `/problems` | Recruiter | Paginated list scoped to company. Filters: `search` (title, statement, tag name), `type`, `difficulty`, `tag`; sorting: `sortBy=createdAt\|updatedAt\|title\|points`, `order=asc\|desc` (default newest first); `page`/`limit` via `StandardPagination` (default 10, max 100). Invalid/unknown params return `400` field errors. |
| `POST` | `/problems` | Recruiter, non-demo | Create problem (`201`). Accepts inline `options` for MCQ (required) and, if approved, optional inline `test_cases` for coding. Returns full recruiter detail. |
| `GET` | `/problems/:id` | Recruiter | Owned detail with tags, options (including `is_correct`), test cases (including `is_sample` and `weight`), counts and timestamps. |
| `PATCH` | `/problems/:id` | Recruiter, non-demo | Partial update; validate resulting problem for its type. MCQ `options` replaced atomically when provided. Changing `type` is rejected. |
| `DELETE` | `/problems/:id` | Recruiter, non-demo | Soft delete; returns `200` envelope; hidden from all default queries afterwards. |
| `POST` | `/problems/:id/test-cases` | Recruiter, non-demo | Add test case to a coding problem (`201`). Reject on non-coding problems. |
| `PATCH` | `/problems/:id/test-cases/:caseId` | Recruiter, non-demo | Edit `input`, `expected_output`, `is_sample`, `weight`. |
| `DELETE` | `/problems/:id/test-cases/:caseId` | Recruiter, non-demo | Remove test case. |
| `GET` | `/tags` | Recruiter | List available tags for filters/autocomplete (bounded or paginated, sorted by name). |

Endpoint notes:
- Test cases are not required to exist on save (drafts allowed); Step 6 publish validation will require ≥1 sample and ≥1 hidden case for coding questions.
- Recruiter responses include `is_correct`, hidden test inputs/expected outputs and weights; candidate-facing serializers in later steps must exclude them.
- Add `extend_schema` annotations and request/response serializers so Swagger stays complete.

### 5. Backend architecture

- **`serializers.py`:** strict input serializers per operation (`ProblemCreateSerializer`, `ProblemUpdateSerializer`, `TestCaseInputSerializer`, nested option/test-case serializers), output serializers (`ProblemListItemSerializer`, `ProblemDetailSerializer`, `MCQOptionSerializer`, `TestCaseSerializer`, `TagSerializer`), and validation matching the backend rules. Nested option/test-case errors should be reported under predictable field keys; note that `apps/core/exceptions.py` flattens nested serializer errors under the container field name.
- **`selectors.py`:** `get_problem_for_company`, `list_problems_for_company` using `select_related("company")`, `prefetch_related("tags", "options", "test_cases")` and annotations for counts to avoid N+1 queries; filtering/search/sort helpers with validated params.
- **`services.py`:** create/update/delete problem, atomic MCQ option replacement, tag get-or-create/normalization, test-case add/update/delete, soft delete; wrap multi-row mutations in `transaction.atomic()`; use `select_for_update` where needed for option replacement/test-case changes.
- **`views.py`:** thin `APIView`s following the existing `companies`/`accounts` convention, manual envelope helper, pagination via `StandardPagination`, service calls.
- **`urls.py`:** paths `problems`, `problems/<uuid:id>`, `problems/<uuid:id>/test-cases`, `problems/<uuid:id>/test-cases/<uuid:caseId>`, `tags`.
- No Celery tasks, caching, notifications or audit logging changes are required in this step.

### 6. Problem statement images (decision pending)

If approved for Step 5:

- Extend `UploadIntent.Purpose` with `PROBLEM_IMAGE` (image JPG/PNG/WebP, max 2 MB, public `upload` delivery) and update upload signing validation (`apps/core/uploads.py`) to allow recruiters to request it.
- Store attached problem images on `Problem` (e.g. `statement_images` JSON list of Cloudinary public IDs or a related image model), accepting write-only `image_upload_ids` on problem create/update; verify and consume intents with existing helpers and schedule replaced/removed asset deletion on commit.
- Return `images: [{ "url": ... }]` in problem responses (never public IDs or upload IDs).

If deferred, document the gap in the implementation note so it can be picked up with assessments or admin moderation.

### 7. Demo seed (optional, recommended)

- Extend `seed_demo_users` idempotently to create a small set of sample problems (coding, MCQ with single and multiple answers, written; sample and hidden test cases; tags) for the demo recruiter so the demo problem bank is populated and browsable in read-only mode. Full `seed_demo` remains Step 16.

---

## Part 4 — Frontend Implementation Plan

### 1. Shared infrastructure

- Add `src/components/shared/search-input.tsx` (accessible search input with clear button; debounced at call site).
- Add `src/components/shared/pagination.tsx` (previous/next and page controls plus range/total summary using list `meta`).
- Add `src/hooks/useDebounce.ts` and `src/hooks/useUrlFilters.ts` (read/update URL query params with `useSearchParams` + `router.replace`, preserving unrelated params).
- Extend `DataTable` only if needed for row actions/mobile layout; keep it generic.
- BFF catch-all already forwards all methods with same-origin checks; no new route handlers are needed.
- Next.js route protection already covers `/recruiter/*`; no `proxy.ts` change needed.
- No new frontend dependencies are required.

### 2. Types and validation

- `src/types/problem.ts`:
  - `ProblemType = "coding" | "mcq" | "written"`, `Difficulty = "easy" | "medium" | "hard"`, `LanguageCode = "python" | "javascript" | "java" | "cpp"`;
  - `Tag`, `MCQOption`, `TestCase`, `ProblemListItem`, `Problem` (detail), create/update payload types;
  - option lists `PROBLEM_TYPES`, `DIFFICULTIES`, `LANGUAGES` and constants (limits, max tags, max test cases, max options).
- `src/lib/validations/problem.ts`: Zod schemas mirroring backend rules:
  - common: title/statement/constraints lengths, points range, difficulty enum, tags max count/length;
  - coding: at least one language, per-language starter code max length, time/memory bounds, test-case input/output lengths, positive weight;
  - MCQ: option count bounds (2–10), text required/max length, single-answer exactly one correct, multiple-answer at least one correct;
  - discriminated by `type`, plus payload validation for create/update.

### 3. Problem list — `/recruiter/problems`

- `src/app/(protected)/recruiter/problems/page.tsx` (Server Component) with `metadata` and sibling `loading.tsx` skeleton.
  - Await `searchParams` (Next 16 async) to read `search`, `type`, `difficulty`, `tag`, `sortBy`, `order`, `page`, `limit`.
  - Fetch `/problems?...` and `/tags` via `serverFetch` in parallel; handle `401` consistently with other protected pages.
  - Render header with “New problem” action (hidden/disabled for demo) and pass initial data plus `user.is_demo` to a client `ProblemsList`.
- `ProblemsList` (`use client`):
  - URL-synced filters via `useSearchParams`/`useUrlFilters`; debounced search; reset `page` when filters/sort change; TanStack Query keys such as `["problems", params]` with `initialData`, invalidation after delete.
  - Filter bar: search input, type select, difficulty select, tag select, sort control.
  - `DataTable` columns: title, type badge, difficulty, points, tags, test-case counts (coding), updated date, actions (Edit link to `/problems/new?id=...`, Delete using `ConfirmDialog` + `apiClient` DELETE + toast + query invalidation).
  - Distinguish empty bank vs no-matches states with `EmptyState`; pagination controls; demo read-only banner; error toast/error boundary.
- `loading.tsx`: skeleton matching header, filter bar and table rows.

### 4. Create/edit problem — `/recruiter/problems/new?id=`

- `src/app/(protected)/recruiter/problems/new/page.tsx` (Server Component) with `metadata` and sibling `loading.tsx`.
  - Read `searchParams.id`; in edit mode fetch `/problems/:id` and `/tags` via `serverFetch`; handle `404` with `notFound()` or a friendly error; in create mode fetch `/tags` only.
  - Pass initial problem and `user.is_demo` to client `ProblemForm`.
- `ProblemForm` (`use client`) using `@tanstack/react-form` + Zod:
  - Common fields: title, statement, difficulty, points, tags (`TagInput`, with suggestions from `/tags`).
  - Type selector (`coding` / `mcq` / `written`): editable in create mode, locked/disabled in edit mode.
  - Coding fields: constraints, allowed-language checkboxes, per-language starter code textareas (monospace), time/memory numeric inputs, test-cases editor with add/remove rows, `input`, `expected_output`, weight, and `is_sample` toggle clearly labelled “Sample (visible in Run)” vs “Hidden (judge only)”.
  - MCQ fields: single/multiple answer switch, options editor with add/remove and ordering, correct-answer control (radio for single-answer, checkboxes for multiple-answer), client validation matching server rules.
  - Written fields: common fields only.
  - Submit via `apiClient` POST/PATCH; map server field/nested errors to inputs and show toast plus inline errors; disable submit while pending; success toast and redirect to `/recruiter/problems` (or stay in edit after update).
  - Test-case handling: if inline nested writes are approved, send them in the same problem request; otherwise create/update the problem first and reconcile test cases through `/problems/:id/test-cases` endpoints, showing clear partial-failure guidance.
  - Demo accounts: read-only banner and disabled inputs/save/test-case actions.
- Component breakdown under `src/components/modules/problems/`: `problems-list.tsx`, `problem-form.tsx`, `test-cases-editor.tsx`, `mcq-options-editor.tsx`, `problem-type-badge.tsx` (or shared badge handling) and any small field subcomponents.

### 5. Navigation

- Update `src/components/shared/app-shell.tsx` recruiter navigation to include “Problems” (`/recruiter/problems`) between Overview and Profile.
- Optionally update the recruiter overview `/recruiter` “Problems” stat later with analytics (Step 14).

---

## Part 5 — Business Workflow

1. Recruiter opens `/recruiter/problems`; backend resolves their company and returns only that company’s non-deleted problems.
2. Recruiter filters/searches/sorts/paginates; state lives in the URL and is reflected in API query params.
3. Recruiter creates a problem: chooses type and fills type-specific fields, options or test cases, tags.
4. Backend validates type-specific rules, normalizes/reuses tags case-insensitively, replaces MCQ options atomically, and persists the problem.
5. Recruiter edits or retires a problem: edits validate the resulting state; delete soft-deletes and hides it from default queries.
6. Test cases are managed per coding problem through dedicated endpoints (or inline on save if approved); hidden cases and correct answers remain visible only to the owning recruiter.
7. Assessment publishing in Step 6 will snapshot problems; later edits/deletes will not affect published assessments, and publish will require ≥1 sample and ≥1 hidden test case.

No state machine exists for problems in §5.5; only soft-delete visibility applies.

---

## Part 6 — Security Checklist

- **Never sent to candidates in this step:** there are no candidate-facing problem endpoints yet; recruiter endpoints expose hidden test cases and correct answers only to the owning recruiter. Future candidate serializers must exclude `is_correct`, `is_sample=true` filtering, hidden inputs/expected outputs and answer keys.
- **Access refused:** unauthenticated → `401`; candidates and admins → `403`; demo recruiters → mutation `403`; other companies’ resources → `404`.
- **Company isolation:** every query is scoped to the recruiter’s company; problem/test-case IDs from another company cannot be read or modified.
- **Uploads (if images are in scope):** reuse intent-based signing/verification; never accept client-provided Cloudinary public IDs/URLs; only owner-purchased intents can attach; responses expose URLs, not public IDs or upload IDs.
- **Content safety:** statements render as plain text (`whitespace-pre-wrap`) — no raw HTML/Markdown injection; validate all field lengths and reject unknown/protected fields.
- **BFF/CSRF:** existing same-origin check on unsafe methods applies to all new PATCH/POST/DELETE requests.

---

## Part 7 — Failure Handling

- Invalid input → `400` with field-specific errors mapped back to form fields; nested option/test-case errors shown under their section.
- Unknown problem/test case or foreign company → `404` envelope; frontend shows not-found/friendly error in edit mode.
- Wrong role/demo mutation → `403` envelope; toast/error banner shown; UI disables mutations for demo accounts.
- API unavailable → existing BFF `502`/`503` envelope; list/form show error state/toast without losing entered form data.
- Soft-deleted problem → `404` on detail/update/test-case endpoints; disappears from list on refresh.
- Failed transaction (e.g. invalid option set, tag conflict) → rollback and `400`; no partial problem/option state.
- If test cases are managed via separate endpoints without inline writes, partial creation failure leaves the problem editable and the UI instructs the recruiter to retry test-case saves in edit mode.

---

## Part 8 — Files to Create or Change

### Backend

| Path | Status | Purpose |
|---|---|---|
| `devscore_backend/apps/problems/__init__.py` | new | App package. |
| `devscore_backend/apps/problems/apps.py` | new | App config (`name = "apps.problems"`). |
| `devscore_backend/apps/problems/models.py` | new | `Problem`, `Tag`, `MCQOption`, `TestCase`. |
| `devscore_backend/apps/problems/serializers.py` | new | Strict inputs and output serializers. |
| `devscore_backend/apps/problems/selectors.py` | new | Company-scoped read queries and filtering. |
| `devscore_backend/apps/problems/services.py` | new | Create/update/delete/tag/test-case business logic. |
| `devscore_backend/apps/problems/views.py` | new | Thin API views. |
| `devscore_backend/apps/problems/urls.py` | new | Problem, test-case and tag routes. |
| `devscore_backend/apps/problems/permissions.py` | new (optional) | Company/ownership helper permission if useful. |
| `devscore_backend/apps/problems/admin.py` | new | Django admin registrations. |
| `devscore_backend/apps/problems/migrations/0001_initial.py` | new | Schema/migration. |
| `devscore_backend/apps/problems/tests/...` | new | Model, permission, CRUD, filter and validation tests. |
| `devscore_backend/devscore_backend/settings/base.py` | existing | Add `"apps.problems"` to `LOCAL_APPS`. |
| `devscore_backend/devscore_backend/api_urls.py` | existing | Include `apps.problems.urls`. |
| `devscore_backend/apps/accounts/management/commands/seed_demo_users.py` | existing (optional) | Idempotent demo problems. |
| `devscore_backend/apps/core/models.py` | existing (if images approved) | Add `UploadIntent.Purpose.PROBLEM_IMAGE`; migration. |
| `devscore_backend/apps/core/uploads.py` | existing (if images approved) | Allow recruiter problem-image intents. |
| `devscore_backend/apps/problems/migrations/0002_...` / `apps/core/migrations/0002_...` | new (if images approved) | Image field/purpose migration. |

### Frontend

| Path | Status | Purpose |
|---|---|---|
| `devscore_frontend/src/types/problem.ts` | new | Problem/tag/option/test-case types and constants. |
| `devscore_frontend/src/lib/validations/problem.ts` | new | Zod schemas matching backend rules. |
| `devscore_frontend/src/hooks/useDebounce.ts` | new | Debounced search/filter updates. |
| `devscore_frontend/src/hooks/useUrlFilters.ts` | new | URL query state helper. |
| `devscore_frontend/src/components/shared/search-input.tsx` | new | Reusable search input. |
| `devscore_frontend/src/components/shared/pagination.tsx` | new | Reusable pagination controls. |
| `devscore_frontend/src/app/(protected)/recruiter/problems/page.tsx` | new | Server-rendered problem bank list. |
| `devscore_frontend/src/app/(protected)/recruiter/problems/loading.tsx` | new | List skeleton. |
| `devscore_frontend/src/app/(protected)/recruiter/problems/new/page.tsx` | new | Create/edit problem server page. |
| `devscore_frontend/src/app/(protected)/recruiter/problems/new/loading.tsx` | new | Form skeleton. |
| `devscore_frontend/src/components/modules/problems/problems-list.tsx` | new | Client list with filters/table/actions. |
| `devscore_frontend/src/components/modules/problems/problem-form.tsx` | new | Create/edit form. |
| `devscore_frontend/src/components/modules/problems/test-cases-editor.tsx` | new | Sample/hidden test case editor. |
| `devscore_frontend/src/components/modules/problems/mcq-options-editor.tsx` | new | MCQ options/correct-answer editor. |
| `devscore_frontend/src/components/modules/problems/problem-type-badge.tsx` | new | Type/difficulty display helper. |
| `devscore_frontend/src/components/shared/app-shell.tsx` | existing | Add Problems navigation link. |

### Documentation

| Path | Status | Purpose |
|---|---|---|
| `docs/step5_plan.md` | new | This plan. |
| `docs/project_plan.md` | existing (after implementation) | Mark Step 5 implemented and update baseline. |
| `.opencode/implementation-notes/05-problem-bank.md` | new (after implementation) | Implementation summary and verification results. |

---

## Part 9 — Tests and Verification

### Backend tests to add

- **Models/constraints:** `points > 0`, `weight > 0`, option order uniqueness, soft-delete manager hides deleted problems by default and `all_objects` sees them.
- **Permissions:** unauthenticated `401`; candidate `403`; admin `403`; demo recruiter GET allowed but mutations `403`; other recruiter gets `404` on problem/test-case detail/update/delete; company scoping on list/filter/tags.
- **CRUD and validation:** creation/update for coding, MCQ and written; MCQ option count, single vs multiple correct-answer rules; coding language/starter/limits validation; inline options replacement; type immutability; unknown/protected field rejection; test-case CRUD and rejection on non-coding problems.
- **List contract:** pagination meta, `search`, `type`, `difficulty`, `tag`, `sortBy`/`order`, invalid query params `400`.
- **Tags:** trim/normalize, case-insensitive reuse, `/tags` authorization and response.
- **Soft delete:** deleted problem hidden from list/detail/test-case endpoints; `deleted_at` set.
- **Visibility:** hidden test cases and `is_correct` present only in recruiter responses; no candidate endpoint exposes them.
- **Images (if approved):** problem-image upload intent purpose/role mapping, verification/attach, rejection of wrong owner/purpose/oversize/invalid format.
- **Seed (if added):** demo problems seeded idempotently.

### Verification commands

- Backend:
  - `.\venv\Scripts\python.exe devscore_backend\manage.py check`
  - `.\venv\Scripts\python.exe devscore_backend\manage.py makemigrations --check`
  - `.\venv\Scripts\ruff.exe check devscore_backend`
  - `.\venv\Scripts\python.exe -m pytest devscore_backend`
  - `cd devscore_backend; ..\venv\Scripts\mypy.exe apps devscore_backend --config-file pyproject.toml`
  - Spectacular schema generation/validation.
- Frontend:
  - `npm run lint`
  - `npm run typecheck`
  - `npm run build`

### Manual flows

- Demo recruiter sees read-only problem list/form and cannot mutate.
- Create/edit/delete coding, MCQ (single and multiple) and written problems.
- Coding problem test cases: add/edit/remove, sample vs hidden labels, weights.
- MCQ correct-answer rules enforced in UI and API.
- Search/filter/sort/pagination sync with the URL and survive reload; empty bank vs no-matches states.
- API failure toasts and form error mapping; 404 edit link handling.

---

## Part 10 — Suggested Implementation Order

1. Add `apps/problems` models, migration, admin, settings and URL registration.
2. Implement permissions, selectors, services, serializers, views and URLs with backend tests; run backend checks.
3. Add frontend problem types, Zod schemas, shared `SearchInput`/`Pagination` and hooks.
4. Build `/recruiter/problems` list with `loading.tsx` and update `AppShell` navigation.
5. Build `/recruiter/problems/new` form with type-specific editors and `loading.tsx`.
6. Run full backend/frontend verification and manual flows; update `docs/project_plan.md` and add `.opencode/implementation-notes/05-problem-bank.md`.

---

## Part 11 — Acceptance Criteria

- [ ] Recruiters can create, list, view, edit and soft-delete problems scoped to their own company.
- [ ] Coding, MCQ (single and multiple answer) and Written problems are supported with type-specific fields and validation.
- [ ] Coding problems support constraints, allowed languages, per-language starter code, time/memory limits, and sample/hidden test cases with weights.
- [ ] MCQ problems support ordered options with correct-answer flags; options are saved inline and replaced atomically.
- [ ] Tags are normalized, case-insensitively reused, attached to problems and listed via `/tags`.
- [ ] Test cases can be added, edited and removed through `/problems/:id/test-cases` endpoints; hidden vs sample is explicit.
- [ ] List supports search, type/difficulty/tag filters, sorting and pagination with standard meta and validation.
- [ ] Candidates, admins and unauthenticated users cannot access recruiter problem endpoints; demo recruiters are read-only; other companies’ resources return `404`.
- [ ] Soft-deleted problems are hidden by default and retain `deleted_at` for later admin restore.
- [ ] `/recruiter/problems` has URL-synced filters, loading/empty/no-match/error states and pagination.
- [ ] `/recruiter/problems/new?id=` creates and edits all three problem types with Zod rules matching backend validation and field error mapping.
- [ ] Navigation includes Problems for recruiters; `/recruiter/*` route protection and BFF origin checks remain effective.
- [ ] All backend checks/tests (Ruff, pytest, mypy, migrations, schema) and frontend lint/typecheck/build pass.
- [ ] Implementation notes and `docs/project_plan.md` are updated after implementation.

---

## Part 12 — Open Decisions to Confirm Before Implementation

1. **Problem statement images (§14):** implement now using a new `UploadIntent` purpose and problem image field, or defer? *Recommendation: implement basic image upload/attach now, since Step 4 deferred it to Step 5.*
2. **Nested test cases on problem create/update:** accept optional inline `test_cases` alongside the dedicated endpoints (atomic form save), or strictly use only the dedicated endpoints? *Recommendation: inline `options` is required; allow inline `test_cases` too for atomic saves, keeping the endpoints for granular CRUD.*
3. **Tags:** global canonical tags (case-insensitive reuse) vs company-scoped tags? *Recommendation: global, matching `Tag | name` in the data model.*
4. **Starter code/languages:** per-language starter map with `allowed_languages` list vs one `starter_code` string? *Recommendation: per-language map; it will fit Judge0/attempts in Steps 9–10.*
5. **Problem type immutability:** reject changing `type` after creation? *Recommendation: immutable.*
6. **Admin access:** defer problem viewing/moderation to Step 13 admin endpoints? *Recommendation: yes, use exact recruiter access for Step 5.*
7. **Suspended companies:** block problem mutations while suspended? *Recommendation: yes, enforce active company on mutations.*
8. **Demo data:** seed a few demo problems for the demo recruiter? *Recommendation: yes, idempotently.*

---

## Deferred / Out of Scope

- Assessment creation, question snapshots and publish validations requiring sample/hidden test cases (Step 6).
- Candidate-facing problem/attempt serializers and hiding hidden test cases/correct answers at attempt time (Steps 6, 9, 10).
- Judge0 code execution and language runner mappings (Step 10).
- Admin problem viewing/moderation and restore endpoint (Step 13).
- Full `seed_demo` management command (Step 16).
- Vitest/Playwright test infrastructure (Step 16).
