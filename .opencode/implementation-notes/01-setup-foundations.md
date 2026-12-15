# Step 01 - Project Setup and Foundations

## Summary

Step 1 builds the skeleton both applications will grow into. It adds no DevScore business feature: there are no problems, assessments, invitations, attempts, payments or evaluations yet, and the only business object is the custom `User`.

What exists at the end of this step:

- **Backend (`devscore_backend/`)** — Django 5.2 project with settings split into `base` / `development` / `production`, environment-driven configuration, a custom email-based `User` created before the first migration, a `apps/core` app that owns the response envelope (`{ success, message, data }` / `{ success, message, errors }`), pagination, role/ownership permission bases, throttle scopes, abstract base models, a health endpoint, Celery wiring, Swagger/OpenAPI, and Ruff/mypy/pytest configuration.
- **Frontend (`devscore_frontend/`)** — Next.js 16 (App Router, TypeScript) with Tailwind v4 and shadcn-style primitives, TanStack Query + Redux Toolkit + Sonner providers, a BFF catch-all route handler that forwards `/api/*` to Django, server-side and browser-side fetch wrappers that unwrap the envelope, httpOnly cookie helpers, a `proxy.ts` route-protection skeleton, root error/not-found screens, and four shared presentational components.
- **Verified end to end**: `http://localhost:3000/api/health` returns the same envelope as `http://localhost:8000/api/v1/health`.

There is **no authentication endpoint yet**, so nothing in this step requires a token. `proxy.ts`, the cookie helpers, the BFF bearer forwarding and the permission/throttle classes are plumbing that Step 2 and later steps consume.

## Scope Documented

No specification existed at `.opencode/specs/01-setup-foundations.md`, and no earlier implementation note existed. The scope below was listed to the user and confirmed before writing this note. It is derived from the code itself plus the Step 1 section of `docs/project_plan.md`.

| Area | Files |
|---|---|
| Backend config | `devscore_backend/requirements.txt`, `devscore_backend/pyproject.toml`, `devscore_backend/.env.example`, `devscore_backend/.gitignore`, `devscore_backend/staticfiles/.gitkeep` |
| Django project | `devscore_backend/manage.py`, `devscore_backend/devscore_backend/__init__.py`, `devscore_backend/devscore_backend/celery.py`, `devscore_backend/devscore_backend/wsgi.py`, `devscore_backend/devscore_backend/asgi.py`, `devscore_backend/devscore_backend/urls.py`, `devscore_backend/devscore_backend/api_urls.py` |
| Settings package | `devscore_backend/devscore_backend/settings/base.py`, `development.py`, `production.py` |
| Accounts app | `devscore_backend/apps/accounts/models.py`, `admin.py`, `apps.py`, `migrations/0001_initial.py`, `tests/test_models.py` |
| Core app | `apps/core/apps.py`, `models.py`, `renderers.py`, `exceptions.py`, `pagination.py`, `permissions.py`, `throttling.py`, `views.py`, `urls.py`, `tests/test_health.py` |
| Frontend build/style | `devscore_frontend/package.json`, `next.config.ts`, `tsconfig.json`, `eslint.config.mjs`, `components.json`, `.env.local.example`, `.gitignore`, `src/app/globals.css` |
| Frontend API layer | `src/app/api/[...path]/route.ts`, `src/lib/serverFetch.ts`, `src/lib/apiClient.ts`, `src/lib/auth.ts`, `src/types/api.ts` |
| Frontend route protection | `src/proxy.ts` |
| Frontend state | `src/store/index.ts`, `src/store/hooks.ts`, `src/store/slices/ui-slice.ts`, `src/components/providers/*` |
| Frontend UI | `src/components/ui/{button,input,card,badge,skeleton}.tsx`, `src/components/shared/{data-table,empty-state,stat-card,status-badge}.tsx`, `src/lib/utils.ts` |
| Frontend shell | `src/app/layout.tsx`, `page.tsx`, `error.tsx`, `global-error.tsx`, `not-found.tsx` |
| Cross-project docs | `AGENTS.md`, `docs/project_plan.md` (Step 1 status lines only) |

## Backend Changes

### Dependencies and tooling

`requirements.txt` groups packages by purpose and pins Django exactly (`Django==5.2.20`) while allowing minor upgrades for the rest:

- Core: `djangorestframework`, `djangorestframework-simplejwt`, `django-filter`, `drf-spectacular`, `django-cors-headers`, `django-csp`, `django-environ`.
- Database/cache/jobs: `psycopg[binary]`, `redis`, `celery`.
- Integrations reserved for later steps: `django-anymail[resend]`, `cloudinary`, `stripe`.
- Serving: `gunicorn`, `whitenoise`.
- Quality: `pytest`, `pytest-django`, `factory-boy`, `ruff`, `mypy`, `django-stubs[compatible-mypy]`.

`pyproject.toml` holds no packaging metadata beyond a minimal `[project]` block; it is the tool configuration file:

- `[tool.ruff]` — line length 100, target `py313`, migrations excluded, rules `E,F,I,UP,B` with `B904` ignored, `known-first-party = ["apps", "devscore_backend"]`.
- `[tool.pytest.ini_options]` — `DJANGO_SETTINGS_MODULE = "devscore_backend.settings.development"`, `testpaths = ["apps"]`, `addopts = "-q"`.
- `[tool.mypy]` — Python 3.13, `mypy_django_plugin.main`, `ignore_missing_imports = true`, migrations excluded.
- `[tool.django-stubs]` — `django_settings_module = "devscore_backend.settings.development"`.

mypy must be run **from inside `devscore_backend/`**, because the plugin imports `devscore_backend.settings.development` and that module is only importable when the backend directory is on `sys.path`.

### Settings package

`devscore_backend/settings/` replaces the single `settings.py`:

- `base.py` computes `BASE_DIR` with one extra `.parent` (`Path(__file__).resolve().parent.parent.parent`), so it still resolves to `devscore_backend/`. It reads `.env` from that directory through `django-environ`, then defines everything else.
- `development.py` imports `*` from `base`, sets `DEBUG = True`, `ALLOWED_HOSTS = ["*"]`, console email, `CELERY_TASK_ALWAYS_EAGER = True` with eager propagation, and `CORS_ALLOW_ALL_ORIGINS = True`.
- `production.py` imports `*` from `base`, sets `ALLOWED_HOSTS` from env (required), `CSRF_TRUSTED_ORIGINS` from env, enables HSTS/SSL redirect/secure cookies/`X_FRAME_OPTIONS = "DENY"`/referrer policy, and switches email to `anymail.backends.resend.EmailBackend` with `ANYMAIL = {"RESEND_API_KEY": ...}`.

Notable `base.py` behaviour:

- **Database**: `env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}")`, so local development uses SQLite unless `DATABASE_URL` is provided; `CONN_MAX_AGE = 60`, `ATOMIC_REQUESTS = False`.
- **Cache**: Redis when `REDIS_URL` is set, otherwise `LocMemCache` under the alias `devscore-local`.
- **Celery**: broker/result default to `REDIS_URL` or `redis://localhost:6379/0`; JSON serializers; eager flag is env-driven and overridden to `True` in development.
- **DRF**: SimpleJWT authentication, `IsAuthenticated` as the default permission, the custom renderer, JSON/form/multipart parsers, `StandardPagination` with `PAGE_SIZE = 10`, filter backends (`DjangoFilterBackend`, `SearchFilter`, `OrderingFilter`), the custom exception handler, and throttle rates `anon 60/min`, `user 300/min`, `login 5/min`, `contact 3/hour`, `code_run 10/min`, `code_submit 6/min`, `invitations 100/day`.
- **JWT**: 15-minute access token, 7-day refresh, rotation + blacklist after rotation, `UPDATE_LAST_LOGIN`, header type `Bearer`. No `SIGNING_KEY`/`VERIFYING_KEY` is configured, so SimpleJWT falls back to HS256 with `SECRET_KEY`.
- **CSP**: `django-csp` 4.x style `CONTENT_SECURITY_POLICY` dict — `default-src`/`script-src 'self'`, `style-src 'self' 'unsafe-inline'`, `connect-src 'self' <FRONTEND_URL>`, `img-src 'self' data: https://res.cloudinary.com`, `frame-ancestors 'none'`.
- **Static/media**: `WhiteNoiseMiddleware` plus `CompressedManifestStaticFilesStorage`; `STATIC_ROOT` is `devscore_backend/staticfiles`, which is why the repository keeps `staticfiles/.gitkeep` (an empty `STATIC_ROOT` produced a `UserWarning: No directory at ...` on every request).
- **Logging**: console handler for the root, `django` and `apps` loggers.

`manage.py` defaults `DJANGO_SETTINGS_MODULE` to `devscore_backend.settings.development`; `wsgi.py` and `asgi.py` default to `devscore_backend.settings.production`.

### Custom user model

`apps/accounts/models.py` defines `User(AbstractBaseUser, PermissionsMixin)` with `AUTH_USER_MODEL = "accounts.User"` set in `base.py`, before the first migration was generated.

Fields: UUID primary key, unique indexed `email`, `first_name`, `last_name`, `role` (`candidate` / `recruiter` / `admin`, default `candidate`), nullable unique `google_id`, `is_verified`, `is_active`, `is_staff`, `is_demo`, `date_joined`. `USERNAME_FIELD = "email"`, `REQUIRED_FIELDS = []`, `ordering = ["-date_joined"]`. Helpers: `full_name`, `is_candidate`, `is_recruiter`, `is_admin` (role admin **or** superuser).

`UserManager` extends `BaseUserManager` with `use_in_migrations = True`:

- `create_user` defaults role to `candidate`, `is_staff=False`, `is_superuser=False`.
- `create_superuser` forces `role=admin`, `is_staff=True`, `is_superuser=True`, `is_verified=True` and raises `ValueError` if the caller passes `is_staff`/`is_superuser` as anything but `True`.
- Both normalise the email and raise `ValueError` when it is empty.

`admin.py` registers the model with Django's `UserAdmin`, listing `email`, `role`, `is_verified`, `is_active`, `is_demo`, `date_joined`, with fieldsets for Profile, Permissions and Dates.

`migrations/0001_initial.py` creates the table with dependencies on `auth.0012_alter_user_first_name_max_length`. It is applied to the local SQLite database.

### Core API layer

`apps/core/models.py` provides three abstract models:

- `UUIDModel` — UUID primary key.
- `TimeStampedModel(UUIDModel)` — `created_at` (auto, indexed) and `updated_at`.
- `SoftDeleteModel(TimeStampedModel)` — `deleted_at` plus `objects` (`SoftDeleteManager`, hides deleted rows), `all_objects` (`AllObjectsManager`, sees everything), `delete()` (sets `deleted_at`), `hard_delete()`, `restore()`, `is_deleted`. `SoftDeleteQuerySet` also exposes `alive()`, `deleted()` and overrides `delete()`.

`apps/core/renderers.py` — `ApiJSONRenderer` wraps a response unless it already looks like an envelope:

- Data that is a dict containing `success` **and** `message` is emitted unchanged (the renderer therefore does not double-wrap the 404 view or exception responses).
- Status ≥ 400 without an envelope becomes `{ success: false, message: <response.message or "Something went wrong">, errors: [] }`.
- Everything else becomes `{ success: true, message: <response.message or "Operation successful">, data: data ?? {} }`.

The success message is read from a `message` attribute placed on the response object (`getattr(response, "message", None)`); no view sets one today, so every success uses the default `"Operation successful"`.

`apps/core/exceptions.py` — `api_exception_handler(exc, context)`:

- Converts Django `ValidationError` into a DRF `APIException`, and `Http404` into `APIException("Not found")`.
- Delegates to DRF's handler; if that returns `None`, logs the exception and returns `500 { success: false, message: "Something went wrong", errors: [{ field: "non_field_errors", message: "An unexpected error occurred." }] }`.
- For handled exceptions it picks the message from a status→message table (`400 Validation failed`, `401 Authentication required`, `403 You do not have permission to perform this action`, `404 Not found`, `405 Method not allowed`, `409 Conflict`, `429 Too many requests`, `500 Something went wrong`), falling back to `detail`/first item, then `"Request failed"`.
- `Throttled` produces `Too many requests. Try again in {wait} seconds.`
- Field errors are flattened recursively into a list of `{ field, message }` pairs; a non-field key such as `detail` keeps its own name.

`apps/core/pagination.py` — `StandardPagination(PageNumberPagination)` with `page_size = 10`, `limit` as the page-size query parameter, `max_page_size = 100`, returning `{ success: true, message: "Operation successful", data: { items, meta: { page, limit, total, totalPages } } }`.

`apps/core/permissions.py` — `HasRole` (subclasses set `required_role`; unauthenticated users fail; `is_superuser`/`is_staff` always pass), `IsCandidate`, `IsRecruiter`, `IsAdmin`, and `IsOwner` (object-level check against `owner_field`, default `user`, with a public-read escape when the view sets `allow_public_read = True`).

`apps/core/throttling.py` — `LoginRateThrottle` (`login`), `ContactRateThrottle` (`contact`), `CodeRunRateThrottle` (`code_run`), `CodeSubmitRateThrottle` (`code_submit`), `InvitationRateThrottle` (`invitations`). Rates come from `REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]`.

### URLs and health endpoint

`devscore_backend/urls.py` registers `admin/` and `api/v1/` → `devscore_backend.api_urls`.

`api_urls.py`:

- `path("", include("apps.core.urls"))`.
- `path("schema/", SpectacularAPIView.as_view(), name="schema")`.
- `path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui")`.
- `path("<path:path>", ApiNotFoundView.as_view(), name="api-not-found")` as a catch-all for unknown `/api/v1/*` paths.

`apps/core/urls.py` maps `health` (no trailing slash) to `HealthView`.

`HealthView` removes all authentication and throttles (`authentication_classes = []`, `throttle_classes = []`) and uses `AllowAny`. It opens and closes a cursor on the `default` connection; on any exception it reports `database: "unavailable"` but still returns HTTP 200. The payload is `{"status": "ok", "database": "ok", "version": "0.1.0"}` with the version hardcoded.

`ApiNotFoundView` returns HTTP 404 with a hand-built envelope and is excluded from the schema via `@extend_schema(exclude=True)`. It only implements `get`, so other methods aimed at unknown paths fall through to a 405.

Because the catch-all lives **inside** `/api/v1/`, a trailing-slash request such as `/api/v1/health/` also lands there and returns the same 404 envelope.

### Celery

`devscore_backend/celery.py` creates `Celery("devscore")`, loads config from Django settings with the `CELERY` namespace, autodiscovers tasks, and defines a `debug_task` used to confirm a worker is wired. `devscore_backend/__init__.py` imports the app as `celery_app` so `celery -A devscore_backend` finds it.

### Tests

- `apps/core/tests/test_health.py` — health returns exactly `{success, message, data:{status, database, version}}`; an unknown `/api/v1/...` route returns 404 with `success: false`, a non-empty `message` and a list `errors`.
- `apps/accounts/tests/test_models.py` — `create_user` defaults to the candidate role, non-staff, and hashes the password; `create_superuser` is admin staff superuser and verified.

### Environment and ignore files

`.env.example` names every variable the project expects, grouped as Django, database, Redis/Celery, CORS/CSRF, JWT/BFF, integrations, demo. `.gitignore` excludes `__pycache__`, virtualenvs, `.env`, `db.sqlite3`, `media/`, `staticfiles/*` (keeping `.gitkeep`), logs and tool caches.

## Frontend Changes

### Build and styling

- `next.config.ts` registers the Tailwind v4 Turbopack loader (`@tailwindcss/turbopack` applied to `*.css`) and contains an explicit comment that Cache Components is disabled because Redux reads `Math.random()` at module initialisation during prerender. Neither `cacheComponents` nor `partialPrefetching` is set, so both are off.
- `tsconfig.json` is the Next default with `strict: true`, the `next` plugin and the `@/* → ./src/*` alias.
- `eslint.config.mjs` uses `eslint-config-next` core-web-vitals + typescript flat configs.
- `components.json` is the shadcn/ui manifest: `new-york` style, RSC, `src/app/globals.css`, neutral base colour, CSS variables, Lucide icons, aliases to `@/components`, `@/lib/utils`, `@/components/ui`, `@/lib`, `@/hooks`.
- `src/app/globals.css` imports Tailwind v4, defines shadcn CSS variables in OKLCH for light and dark (including extra `success`/`warning`/`info` tokens), maps them into `@theme inline`, applies base styles, and adds a `prefers-color-scheme` dark fallback for `:root:not(.light)`.

### API layer and BFF

`src/types/api.ts` mirrors the backend envelope: `ApiFieldError { field, message }`, `ApiSuccessEnvelope<T>`, `ApiErrorEnvelope`, `ApiEnvelope<T>`, and `PaginatedData<T>` with `items` + `meta { page, limit, total, totalPages }`.

`src/lib/auth.ts` defines the cookie names `devscore_access_token` / `devscore_refresh_token`, with max ages 15 minutes / 7 days, `httpOnly`, `sameSite: "lax"`, `path: "/"`, and `secure` only in production. It exports `getAccessToken`, `setAuthCookies`, `clearAuthCookies`, all `async` because they await `cookies()` from `next/headers`.

`src/lib/serverFetch.ts` is for Server Components and route handlers:

- Reads `API_URL` (default `http://localhost:8000`).
- Dynamically imports `next/headers` inside the function, which is what allows `ApiError` to be re-used by the browser bundle without dragging `next/headers` into it.
- Calls `${API_URL}/api/v1${path}` with `Accept: application/json`, `Content-Type` for string bodies, `Authorization: Bearer <cookie>` when present, `X-BFF-Secret` when `BFF_SHARED_SECRET` is set, and `cache: "no-store"` unless the caller overrides it.
- Returns `envelope.data`, or throws `ApiError(message, status, errors)` for non-2xx, non-JSON, or `success: false`.

`src/lib/apiClient.ts` is the browser counterpart: it calls `fetch("/api" + path, { credentials: "include" })`, never Django directly, then performs the same envelope unwrap and `ApiError` throw. It re-uses the `ApiError` class from `serverFetch.ts` on purpose so both layers throw one error type.

`src/app/api/[...path]/route.ts` is the BFF catch-all:

- Exports `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS` — all the same `forward` function.
- Builds `new URL("/api/v1/" + path.join("/"), API_URL)` and copies the incoming query string.
- Forwards `Content-Type`, `Accept`, the access token from the cookie as `Authorization: Bearer`, `X-BFF-Secret` (server-side env), and `X-Forwarded-For` when the client sent one.
- Reads the body as `arrayBuffer()` for any method except `GET`/`HEAD`, uses `redirect: "manual"` and `cache: "no-store"`, and streams the upstream body back with the original status while copying only `content-type`, `content-disposition`, `cache-control` and `etag`.

Note the leading slash in the target path: any path prefix inside `API_URL` is discarded.

### Route protection

`src/proxy.ts` is the Next 16 replacement for `middleware.ts`. It guards `/dashboard`, `/recruiter`, `/admin`, `/attempt` (both the exact path and sub-paths) using a `matcher` covering `/:path*`. If the `devscore_access_token` cookie is absent it redirects to `/login?next=<pathname>`; otherwise it passes through. It does **not** decode or verify the JWT and does not know about roles — the file comment states role-aware checks and refresh arrive in Step 2.

### State and providers

- `src/store/index.ts` exports `makeStore()` (`configureStore` with a single `ui` reducer) and the `AppStore`/`RootState`/`AppDispatch` types.
- `src/store/slices/ui-slice.ts` holds `{ sidebarOpen: false }` with `setSidebarOpen` and `toggleSidebar`.
- `src/store/hooks.ts` exports typed `useAppDispatch`, `useAppSelector`, `useAppStore` via `.withTypes<...>()`.
- `src/components/providers/store-provider.tsx` is a client component that keeps one store per browser session using `useState(() => makeStore())` and wraps children in `react-redux`'s `Provider`.
- `src/components/providers/query-provider.tsx` keeps one `QueryClient` per session with `staleTime: 30_000`, `retry: 1`, `refetchOnWindowFocus: false`.
- `src/components/providers/app-providers.tsx` nests `StoreProvider → QueryProvider → children + <Toaster richColors closeButton position="top-right" />`.

### UI primitives and shared components

`button.tsx` (CVA variants default/destructive/outline/secondary/ghost/link, sizes default/sm/lg/icon, `asChild` through Radix `Slot`), `input.tsx`, `card.tsx` (`Card`, `CardHeader`, `CardTitle`, `CardDescription`, `CardContent`, `CardFooter`), `badge.tsx` (adds `success`/`warning`/`info` variants), `skeleton.tsx`. All use `cn()` from `src/lib/utils.ts` (`clsx` + `tailwind-merge`).

Shared components:

- `status-badge.tsx` — maps a lowercased status string to a badge tone. The map covers assessment/problem/invitation/attempt/evaluation/submission/payment states from the requirements (`draft`, `pending`, `pending_review`, `queued`, `running`, `evaluating`, `in_progress`, `published`, `paid`, `accepted`, `evaluated`, `active`, `result_published`, `submitted`, `auto_submitted`, `closed`, `archived`, `expired`, `revoked`, `declined`, `failed`, `cancelled`, `wrong_answer`, `runtime_error`, `compile_error`, `judge_error`, `suspended`), falling back to `secondary`, and renders the label with underscores replaced by spaces.
- `stat-card.tsx` — title, value, optional description and icon inside a `Card`.
- `empty-state.tsx` — dashed panel with title, description, icon, action.
- `data-table.tsx` — generic `<T>` table that renders columns with an optional `render(row)` and otherwise falls back to `String(row[key] ?? "")`; when `data` is empty it renders `EmptyState`.

### App shell and error screens

- `src/app/layout.tsx` loads Geist/Geist Mono as CSS variables, sets metadata (`DevScore — Developer Assessment Platform`, `%s | DevScore` template) and wraps `{children}` in `<AppProviders>` inside `<body class="flex min-h-full flex-col">`.
- `src/app/error.tsx` (client) logs the error and offers a reset button; `global-error.tsx` renders its own `<html>`/`<body>` because the root layout is unavailable; `not-found.tsx` is a server component linking home.
- `src/app/page.tsx` is still the untouched `create-next-app` starter screen (Next logo, "To get started, edit the `page.tsx` file", Vercel links). No DevScore landing page was built in this step.

## Third-Party Packages Used

There are no earlier implementation notes, so **every dependency below is new in this step**. Nothing was previously installed except the stock Next.js 16 / React 19 scaffold.

### Backend (`devscore_backend/requirements.txt`, versions as installed in the repo-root `venv/`)

| Package | Version | Used in | Why it is needed | What it replaces |
|---|---|---|---|---|
| Django | 5.2.20 | entire backend | Web framework, ORM, migrations, admin | Hand-rolled routing/ORM |
| djangorestframework | 3.18.3 | `settings/base.py`, all `apps/core` modules | API views, serializers, auth, pagination, permissions, throttling, renderer and exception hooks | Writing JSON views, auth and error handling manually |
| djangorestframework-simplejwt | 5.5.1 | `settings/base.py` (`DEFAULT_AUTHENTICATION_CLASSES`, `SIMPLE_JWT`, `token_blacklist` app) | JWT authentication and refresh-token blacklist table | Custom token signing/rotation |
| django-filter | 25.2 | `settings/base.py` filter backends | `DjangoFilterBackend` for query-string filtering | Manual `request.query_params` filtering |
| drf-spectacular | 0.30.0 | `api_urls.py`, `apps/core/views.py`, `SPECTACULAR_SETTINGS` | OpenAPI schema at `/api/v1/schema/` and Swagger UI at `/api/v1/docs/` | Hand-writing an OpenAPI document |
| django-cors-headers | 4.9.0 | `MIDDLEWARE`, CORS settings | Browser calls from the Next origin | Custom CORS headers |
| django-csp | 4.0 | `MIDDLEWARE`, `CONTENT_SECURITY_POLICY` | CSP response header | Hand-written middleware |
| django-environ | 0.14.0 | `settings/base.py` | `.env` loading and typed `env()`/`env.db()`/`env.list()` | Manual `os.environ` parsing |
| psycopg[binary] | 3.3.10 | `DATABASE_URL` parsing | PostgreSQL driver for production | Database-specific code changes |
| redis | 6.4.0 | `CACHES` Redis backend (indirectly) | Client library for `django.core.cache.backends.redis` | Custom cache client |
| celery | 5.7.0 | `devscore_backend/celery.py` | Background task app and autodiscovery | Custom worker/queue |
| django-anymail[resend] | 13.1 | `settings/production.py` `EMAIL_BACKEND` | Transactional email through Resend | Direct HTTP calls to Resend |
| cloudinary | 1.48.0 | not imported yet; `img-src` in CSP | Reserved for signed uploads in a later step | Cloudinary HTTP plumbing |
| stripe | 13.2.1 | not imported yet | Reserved for Checkout + webhooks | Stripe HTTP plumbing |
| gunicorn | 23.0.0 | not referenced in code | Production WSGI server | — |
| whitenoise | 6.12.0 | `MIDDLEWARE`, `STORAGES` | Serve compressed static files from Django | Separate static file server |
| pytest / pytest-django | 8.4.2 / 4.14.0 | `pyproject.toml`, `apps/**/tests` | Test runner and Django DB fixtures | `manage.py test` only |
| factory-boy | 3.3.3 | not used by the current tests | Reserved for model factories | Hand-built fixtures |
| ruff | 0.17.7 | `pyproject.toml` | Lint + import sorting | flake8/isort/black |
| mypy + django-stubs | 1.19.1 / 5.2.9 | `pyproject.toml` | Static typing against Django/DRF | Manual type review |

### Frontend (`devscore_frontend/package.json`, versions as installed)

| Package | Version | Used in | Why it is needed | What it replaces |
|---|---|---|---|---|
| next | 16.5.1 | app router, BFF route, `proxy.ts` | Framework, routing, server components, route handlers, proxy convention | Custom SSR/server |
| react / react-dom | 19.3.1 | all components | UI runtime | — |
| @tanstack/react-query | 5.108.7 | `query-provider.tsx` | Server-state cache for later feature pages | Hand-written fetch caching |
| @reduxjs/toolkit | 2.16.0 | `store/index.ts`, `ui-slice.ts` | Client UI state store | Redux boilerplate |
| react-redux | 9.3.1 | `store-provider.tsx`, `store/hooks.ts` | React bindings for the store | Manual subscription code |
| @tanstack/react-form | 1.33.6 | **not imported yet** | Reserved for forms in later steps | Form state wiring |
| zod | 4.6.7 | **not imported yet** | Reserved for form schema validation | Hand-written validators |
| @tanstack/react-table | 9.3.1 | **not imported yet**; `DataTable` is hand-written | Reserved for sortable/filterable tables | Table logic |
| @radix-ui/react-slot | 1.5.3 | `ui/button.tsx` | `asChild` polymorphism (renders `<Link>` as a button) | Duplicating button styles on links |
| class-variance-authority | 0.7.1 | `ui/button.tsx`, `ui/badge.tsx` | Typed style variants | Conditional className strings |
| clsx + tailwind-merge | 2.1.1 / 3.7.3 | `lib/utils.ts` | `cn()` — merge conditional classes without conflicts | Manual class concatenation |
| lucide-react | 1.92.0 | `not-found.tsx`, `error.tsx`, `global-error.tsx` | Icons | Inline SVG/icon font |
| sonner | 2.0.8 | `providers/app-providers.tsx` | Toast notifications | Custom toast system |
| tailwindcss + @tailwindcss/turbopack | 4.3.3 / 4.3.3 | `globals.css`, `next.config.ts` | Utility CSS v4 and its Turbopack loader | PostCSS pipeline and Tailwind config file |
| typescript | 5.9.3 | whole frontend | Type checking (`tsc --noEmit`) | — |
| eslint / eslint-config-next | 10.17.0 / 16.5.1 | `eslint.config.mjs` | Linting with Next rules | Manual ESLint setup |
| @types/node, @types/react, @types/react-dom | 20.19.43 / 19.3.4 / 19.3.0 | dev types | Type definitions | — |

Packages installed but not imported yet (`@tanstack/react-form`, `zod`, `@tanstack/react-table`, `stripe`, `cloudinary`, `factory-boy`) are deliberate placeholders for the roadmap; they have no code paths in this step. The shadcn CLI itself is not a dependency — `components.json` is only a manifest, and the primitives were written directly.

## Request and Data Flow

No domain state machines exist yet (no assessments, attempts, credits). The flows below are the plumbing created in this step; only flows C and D were exercised.

### A. Server-side data fetch (scaffolded, no callers yet)

```text
Server Component / route handler (future dashboard pages)
    -> serverFetch<T>("/users/me")
    -> await cookies()                     (next/headers)
    -> GET ${API_URL}/api/v1/users/me
         headers: Accept: application/json
                  Authorization: Bearer <devscore_access_token>   (if cookie exists)
                  X-BFF-Secret: ${BFF_SHARED_SECRET}             (if env set)
         cache: no-store
    -> Django view -> service/selector -> model
    -> { success: true, message, data }
    -> returns data, or throws ApiError(message, status, errors)
```

### B. Browser fetch through the BFF

```text
Client component
    -> apiClient<Health>("/health")
    -> fetch("/api/health", { credentials: "include" })
    -> Next.js route handler  src/app/api/[...path]/route.ts  (GET forward)
    -> new URL("/api/v1/" + ["health"].join("/"), API_URL) + original query
    -> copies Content-Type/Accept/X-Forwarded-For, adds
         Authorization: Bearer <cookie devscore_access_token>  (if present)
         X-BFF-Secret                                            (if env set)
    -> GET http://localhost:8000/api/v1/health
    -> streams body back with upstream status and
         content-type / content-disposition / cache-control / etag
    -> apiClient parses the envelope and returns data
```

The browser never learns `API_URL`, never sees the JWT, and never talks to Django directly.

### C. Health check, verified end to end

```text
GET http://localhost:8000/api/v1/health
    -> HealthView (AllowAny, no auth, no throttles)
    -> opens/closes a cursor on the "default" connection
    -> Response({"status":"ok","database":"ok","version":"0.1.0"})
    -> ApiJSONRenderer wraps it
    -> 200 { success: true, message: "Operation successful", data: {...} }
```

The same call through `GET http://localhost:3000/api/health` returns byte-identical JSON.

### D. Protected-route redirect (skeleton)

```text
Browser requests /dashboard/reports
    -> proxy.ts matcher "/dashboard/:path*"
    -> no devscore_access_token cookie
    -> 307 redirect to /login?next=/dashboard/reports
```

With the cookie present the request passes through, even if the token is expired or forged, because no verification happens yet.

### E. Error envelope normalisation

```text
Any handled exception (ValidationError, Http404, PermissionDenied, Throttled, APIException, ...)
    -> apps.core.exceptions.api_exception_handler
    -> DRF default handler produces status + raw data
    -> status-code message table / detail / first item / "Request failed"
    -> { success: false, message, errors: [{ field, message }, ...] }
    -> ApiJSONRenderer sees an envelope and passes it through unchanged
```

## API Testing (Postman)

Base URL: `http://localhost:8000` (the code default for `API_URL`; no `.env` file is committed, only `.env.example`).

Start the server from the repository root:

```powershell
.\venv\Scripts\python.exe devscore_backend\manage.py runserver 127.0.0.1:8000
```

There are **no authentication endpoints in this step**, so no token acquisition sequence is required. Every endpoint below is public and `HealthView` disables throttling entirely.

### GET /api/v1/health

```text
Auth: none
Headers:
  Accept: application/json
Body: none
Success (200):
  {
    "success": true,
    "message": "Operation successful",
    "data": { "status": "ok", "database": "ok", "version": "0.1.0" }
  }
Notes:
  - 200 is returned even when the database check fails; data.database then reads "unavailable".
  - No trailing slash. GET /api/v1/health/ hits the catch-all and returns 404.
  - OPTIONS /api/v1/health returns 200 with DRF metadata wrapped in the envelope:
      { "success": true, "message": "Operation successful",
        "data": { "name": "Health", "description": "Liveness probe used by local tooling and deployment platforms.",
                  "renders": ["application/json"],
                  "parses": ["application/json", "application/x-www-form-urlencoded", "multipart/form-data"] } }
  - HEAD /api/v1/health returns 200 with an empty body.
```

### POST /api/v1/health  (negative test)

```text
Auth: none
Headers:
  Content-Type: application/json
Body:
  {}
Error (405):
  {
    "success": false,
    "message": "Method not allowed",
    "errors": [ { "field": "detail", "message": "Method \"POST\" not allowed." } ]
  }
```

### GET /api/v1/{unknown-path}  (negative test)

```text
Auth: none
Example: GET /api/v1/not-a-real-route
Error (404):
  {
    "success": false,
    "message": "Not found",
    "errors": [ { "field": "non_field_errors", "message": "The requested API endpoint does not exist." } ]
  }
Notes:
  - The same body is returned for GET /api/v1/health/ (trailing slash).
  - POST /api/v1/not-a-real-route returns 405 with the "Method \"POST\" not allowed." body above,
    because the catch-all view only implements GET.
```

### GET /api/v1/schema/

```text
Auth: none
Success (200):
  Content-Type: application/vnd.oai.openapi; charset=utf-8
  Body: OpenAPI 3.0.3 YAML
  Contents: currently only the /api/v1/health path; the catch-all view is excluded
            from the schema and the schema view itself is not self-documented.
Errors: none expected; 500 only if schema generation crashes.
```

### GET /api/v1/docs/

```text
Auth: none
Success (200):
  Content-Type: text/html; charset=utf-8
  Body: Swagger UI page
Caveat:
  The response carries Content-Security-Policy: script-src 'self', while the
  drf-spectacular template loads swagger-ui-bundle.js from
  https://cdn.jsdelivr.net/npm/swagger-ui-dist@latest and an inline init script.
  The page therefore returns 200 but will most likely not render in a browser
  until CSP allows the CDN (or SWAGGER_UI_DIST is switched to SIDECAR).
  The JSON/YAML schema endpoint is unaffected.
```

### GET http://localhost:3000/api/health  (BFF verification)

```text
Auth: none
Prerequisite: Next.js running (npm run dev, or npm run build + npm start) with
              API_URL pointing at the Django server.
Success (200):
  {
    "success": true,
    "message": "Operation successful",
    "data": { "status": "ok", "database": "ok", "version": "0.1.0" }
  }
Errors:
  502/500 - Django unreachable (the route handler does not catch fetch failures,
            so Next.js returns its own error response, not the Django envelope).
```

### Test order

1. Start Django.
2. `GET /api/v1/health` → expect 200 envelope.
3. `POST /api/v1/health` → expect 405 envelope.
4. `GET /api/v1/not-a-real-route` → expect 404 envelope.
5. Start Next.js, then `GET http://localhost:3000/api/health` → expect the same envelope as step 2.

No Postman collection exists in the repository. The requirement document lists a Postman collection in the tech stack (§2) and as an "API docs" expectation, and its Definition of Done (§19) includes "Swagger and Postman documentation are complete" — that item is not met yet. The collection will need building once the auth endpoints land.

## Environment Variables Added

All names below come from the example files (`devscore_backend/.env.example`, `devscore_frontend/.env.local.example`). No real `.env` file exists in the working tree, so no values are documented here.

### Backend

| Variable | Read by | Effect / default when absent |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | `manage.py`, `celery.py` | `devscore_backend.settings.development` default in both |
| `DJANGO_SECRET_KEY` | `settings/base.py` | Required by `env()`; the `Env` declaration supplies an insecure dev fallback |
| `DEBUG` | `settings/base.py` | `False` default; `development.py` overrides to `True` |
| `ALLOWED_HOSTS` | `base.py`, `production.py` | Default `localhost,127.0.0.1` locally; required in production |
| `FRONTEND_URL` | `base.py` | Default `http://localhost:3000`; used in the CSP `connect-src` |
| `BFF_SHARED_SECRET` | `base.py` | Default empty; **stored but not validated anywhere** |
| `DATABASE_URL` | `base.py` | Defaults to SQLite at `devscore_backend/db.sqlite3` |
| `REDIS_URL` | `base.py` | Empty ⇒ `LocMemCache`; set ⇒ Redis cache |
| `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` | `base.py` | Fall back to `REDIS_URL`, then `redis://localhost:6379/0` |
| `CELERY_TASK_ALWAYS_EAGER` | `base.py` | `False`; `development.py` forces `True` |
| `EMAIL_BACKEND` | `base.py` | Console backend by default |
| `DEFAULT_FROM_EMAIL` | `base.py` | `noreply@example.com` |
| `RESEND_API_KEY` | `base.py`, `production.py` | Optional in base; required in production |
| `CORS_ALLOWED_ORIGINS` | `base.py` | Default `http://localhost:3000`; `development.py` allows all origins |
| `CSRF_TRUSTED_ORIGINS` | `base.py`, `production.py` | Default `http://localhost:3000` locally |
| `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS` | `production.py` | SSL redirect on, HSTS one year |
| `JWT_PRIVATE_KEY`, `JWT_PUBLIC_KEY` | **nothing** | Declared for Step 2 RS256 signing; unused today |
| `GOOGLE_CLIENT_ID`, `CLOUDINARY_URL`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `JUDGE0_URL`, `JUDGE0_API_KEY`, `DEMO_PASSWORD` | **nothing** | Placeholders for later steps |

### Frontend

| Variable | Read by | Effect / default |
|---|---|---|
| `API_URL` | `lib/serverFetch.ts`, `app/api/[...path]/route.ts` | Defaults to `http://localhost:8000` |
| `BFF_SHARED_SECRET` | `lib/serverFetch.ts`, BFF route | Sends `X-BFF-Secret` when set |
| `NEXT_PUBLIC_APP_URL` | not read | Declared for later absolute links |
| `NEXT_PUBLIC_GOOGLE_CLIENT_ID` | not read | Declared for Step 3 Google login |
| `DEMO_ADMIN_EMAIL`, `DEMO_RECRUITER_EMAIL`, `DEMO_CANDIDATE_EMAIL`, `DEMO_PASSWORD` | not read | Declared for Step 2 demo accounts |

## Acceptance Criteria Status

Step 1 has no specification file, so the criteria come from `docs/project_plan.md`.

| Criterion | Status | Evidence |
|---|---|---|
| `requirements.txt` / `pyproject.toml` with the listed libraries and tool config | Met | Files exist; `ruff`, `mypy`, `pytest` all run from them |
| Settings split into `base` / `development` / `production`; entrypoints updated | Met | `manage.py` → development; `wsgi.py`/`asgi.py` → production; `base.py` computes `BASE_DIR` with the extra parent |
| PostgreSQL through `DATABASE_URL`, SQLite allowed locally, Redis, `.env.example` | Met (PostgreSQL unverified) | `env.db(...)`; local run uses SQLite; psycopg installed; no PostgreSQL instance was started during verification |
| Custom `accounts.User` before the first migration | Met | `AUTH_USER_MODEL = "accounts.User"`, `0001_initial.py` applied to `db.sqlite3` |
| `apps/core` base models, envelope renderer + exception handler, pagination, permissions, throttling, `/api/v1/health` | Met | Code present and exercised by tests for the envelope and health |
| Celery + Redis wiring, Swagger, quality config | Met with caveats | Celery app loads in eager dev mode; Swagger schema validates; the docs HTML page is blocked by CSP in a browser (see gaps) |
| Tailwind v4 + shadcn primitives, `components.json`, providers in root layout | Met | `globals.css`, `components.json`, `AppProviders` in `layout.tsx` |
| `serverFetch`, `apiClient`, `auth.ts`, `proxy.ts` skeleton | Met (skeleton) | `proxy.ts` checks cookie presence only, as its own comment states |
| BFF catch-all forwarding to `/api/v1` | Met | Verified live: `/api/health` returns the Django envelope |
| Root error/not-found screens and shared components | Met | `error.tsx`, `global-error.tsx`, `not-found.tsx`, four shared components |
| **Done when**: health returns the standard envelope and the frontend builds and calls it through the BFF | Met | Django tests pass; `npm run build` succeeds; live BFF call returned the envelope |

## Known Gaps and TODOs

**Deviations from the requirement document**

1. **No spec file.** `.opencode/specs/01-setup-foundations.md` does not exist, so acceptance criteria were taken from `docs/project_plan.md` after the user confirmed the scope.
2. **RS256 is not implemented.** `JWT_PRIVATE_KEY` / `JWT_PUBLIC_KEY` are documented but never read; SimpleJWT signs with HS256 and `SECRET_KEY`. Requirement §13.5 expects RS256.
3. **Password hashing is PBKDF2, not Argon2.** No `PASSWORD_HASHERS` override exists, although §13 lists Argon2.
4. **`proxy.ts` does not verify tokens or roles.** It only checks that a cookie exists; §13.3 expects verification and role-based redirects. Token refresh (§13.4) is not implemented anywhere.
5. **The BFF shared secret is one-way.** Next.js sends `X-BFF-Secret`; Django defines `BFF_SHARED_SECRET` but no middleware or view reads it, and Django never reads `X-Forwarded-For`. So the "trust the forwarded IP only when the secret matches" rule (§13 rate limits) is unimplemented, and per-IP throttling behind Vercel will not work yet.
6. **Swagger UI is likely unusable in a browser.** `/api/v1/docs/` sends `Content-Security-Policy: script-src 'self'`, but the drf-spectacular template loads `swagger-ui-bundle.js` from jsDelivr and an inline init script. Verified from the response headers and the installed template; not verified in an actual browser. The schema endpoint itself is valid (OpenAPI 3.0.3, one path).
7. **Cache Components is disabled** in `next.config.ts` (both `cacheComponents` and `partialPrefetching` are absent). The in-file comment explains why: Redux/RTK read `Math.random()` during prerender, which Next 16 rejects. This is an intentional, documented deviation from the Next 16 default.
8. **The home page is still the create-next-app starter** (`src/app/page.tsx`), and the `(public)` and other route groups from §3.1 do not exist.
9. **`build.sh`, the backend `README.md`, `apps/core/integrations/`, `templates/emails/` and `apps/core/management/commands/seed_demo.py`** from the folder layout are not created yet.

**Workarounds and hardcoded values**

10. `HealthView` hardcodes `version: "0.1.0"` instead of reading package metadata.
11. `HealthView` returns HTTP 200 even when the database check fails (it only sets `data.database = "unavailable"`). There is no readiness endpoint that returns 503.
12. `staticfiles/.gitkeep` exists purely to silence a `UserWarning: No directory at .../staticfiles/` on every request; `.gitignore` ignores everything else in that directory.
13. `serverFetch.ts` dynamically imports `next/headers` inside the function so that `apiClient.ts` can import `ApiError` from the same module without pulling server-only code into the browser bundle. This is deliberate but non-obvious.

**Not yet wired**

14. `serverFetch`, `apiClient`, `proxy.ts`, the BFF route, `setAuthCookies`/`clearAuthCookies`, the providers, and all shared components have **no call sites** in any page. The plumbing is only exercised by the manual health call.
15. The permission classes (`HasRole`, `IsCandidate`, `IsRecruiter`, `IsAdmin`, `IsOwner`) and every throttle subclass are defined but applied nowhere. Only `HealthView` configures its (empty) class lists.
16. `factory-boy`, `stripe`, `cloudinary`, and on the frontend `@tanstack/react-form`, `zod` and `@tanstack/react-table`, are installed and unused. `DataTable` is hand-written, not built on TanStack Table.
17. `.env.example` points `REDIS_URL` and both Celery URLs at a local Redis. Copying it without Redis running leaves the cache configured for a server that is not there; health is unaffected, but any cache-backed throttle would fail.

**Security and robustness notes**

18. `development.py` sets `ALLOWED_HOSTS = ["*"]` and `CORS_ALLOW_ALL_ORIGINS = True`. Acceptable for local work, must never reach production (production settings do not inherit them).
19. `HasRole.has_permission` lets any `is_staff` or `is_superuser` account pass every role check, not just admin-role users.
20. `IsOwner` only permits public reads when the view declares `allow_public_read`; views that forget to set it will deny reads to everyone but the owner.
21. `DataTable`'s fallback cell renderer stringifies values, so nested objects render as `[object Object]`.
22. BFF route handler does not catch upstream failures: if Django is down, Next returns its own non-envelope error.
23. No CSRF/origin check is performed on BFF routes, although §13 mentions origin checks for BFF routes.

**Test coverage**

24. There is no frontend test runner or test file; the frontend has only lint, typecheck and build.
25. Backend tests cover the health envelope, the API 404 envelope, and the two user-manager paths. Nothing covers the renderer's non-envelope branches, the exception handler's status mapping, pagination, permissions or throttles.
26. No Postman collection exists.

## Testing

Everything below was executed against the current working tree while writing this note.

### Backend

| Command | Result |
|---|---|
| `.\venv\Scripts\python.exe devscore_backend\manage.py check` | `System check identified no issues (0 silenced).` |
| `.\venv\Scripts\python.exe -m pytest devscore_backend -q` | `4 passed` |
| `.\venv\Scripts\ruff.exe check devscore_backend` | `All checks passed!` |
| `cd devscore_backend; ..\venv\Scripts\mypy.exe apps devscore_backend --config-file pyproject.toml` | `Success: no issues found in 29 source files` |
| `.\venv\Scripts\python.exe devscore_backend\manage.py spectacular --file <tmp> --validate` | Exit code 0, no errors |

Migration state: `accounts.0001_initial` is applied to `devscore_backend/db.sqlite3`. No migrations exist for `apps/core`, because it contains only abstract models.

### Frontend

| Command | Result |
|---|---|
| `npm run lint` | No output, exit code 0 |
| `npm run typecheck` (`tsc --noEmit`) | No output, exit code 0 |
| `npm run build` | Compiled successfully; routes `/` (static), `/_not-found` (static), `/api/[...path]` (dynamic); `ƒ Proxy (Middleware)` |

### Live integration check

Started `manage.py runserver 127.0.0.1:8000 --noreload` and `next start -p 3000` together, then:

| Request | Response |
|---|---|
| `GET http://127.0.0.1:8000/api/v1/health` | `{"success":true,"message":"Operation successful","data":{"status":"ok","database":"ok","version":"0.1.0"}}` |
| `GET http://127.0.0.1:3000/api/health` | identical body |

Both processes were stopped afterwards; no listeners remain on ports 3000/8000.

### Tests that are missing

- Renderer/exception-handler unit tests for the 400/401/403/405/409/429/500 branches.
- Pagination meta shape test (`items`, `meta.page/limit/total/totalPages`).
- Permission and throttle behaviour tests (no endpoint applies them yet).
- Any frontend test (component, BFF route handler, or `proxy.ts` redirect).
- A Postman/Newman collection matching §10.1.
