# AGENTS.md

## Project and source of truth
- DevScore: full-stack developer assessment platform — Django REST API in `devscore_backend/`, Next.js (App Router, TS) in `devscore_frontend/`.
- `developer-assessment-platform-requirement.md` is the authoritative spec (stack, folder layout §3.1, API envelope/paths §10, state machines §5.5, business rules §7, security §13). If code conflicts with it, flag the conflict rather than guessing.
- Steps 1–6 are implemented: backend has split settings, custom `accounts.User`, core envelope/permissions/pagination, health endpoint, Celery/Swagger, auth/account security, profiles/uploads, the recruiter problem bank (`apps.problems`), assessments (`apps.assessments`) and append-only audit logging (`apps.audit`); frontend has providers, BFF, API wrappers, proxy role protection, auth/profile/problem/assessment flows and shared UI. Feature apps from later steps (invitations, attempts, payments, notifications, etc.) do not exist yet — build only what the requested roadmap step needs.

## Commands
- Backend virtualenv is at repo root `venv/`; install with `.\venv\Scripts\python.exe -m pip install -r devscore_backend\requirements.txt`.
- Run Django from repo root via `.\venv\Scripts\python.exe devscore_backend\manage.py <command>` (`check`, `makemigrations`, `migrate`, `runserver`). Default settings are `devscore_backend.settings.development`; WSGI/ASGI default to `.production`.
- Backend quality checks (mypy must run from `devscore_backend/` so the settings module is importable):
  - `.\venv\Scripts\ruff.exe check devscore_backend`
  - `.\venv\Scripts\python.exe -m pytest devscore_backend`
  - `cd devscore_backend; ..\venv\Scripts\mypy.exe apps devscore_backend --config-file pyproject.toml`
- Frontend commands run from `devscore_frontend/` (npm lockfile): `npm run dev`, `npm run build`, `npm run lint`, `npm run typecheck`.

## Frontend quirks (Next.js 16.5.1 / React 19.3.1)
- This Next.js version differs from training data; consult bundled docs under `devscore_frontend/node_modules/next/dist/docs/` before using unfamiliar APIs. Route protection lives in `src/proxy.ts` (the Next 16 replacement for `middleware.ts`).
- `cacheComponents` / `partialPrefetching` are intentionally disabled in `next.config.ts`: Redux reads `Math.random()` at module init, which Cache Components rejects during prerender. Do not re-enable without solving that.
- Tailwind v4 is wired through the `@tailwindcss/turbopack` loader in `next.config.ts`; there is no PostCSS config. Theme tokens live in `src/app/globals.css`.
- Path alias `@/*` maps to `devscore_frontend/src/*`.
- `/create-spec` expects `devscore_frontend/AGENTS.md`, which does not exist yet (do not confuse it with `node_modules/next/AGENTS.md`).

## Backend constraints
- The custom `User` already exists at `apps/accounts/models.py` and is `AUTH_USER_MODEL`; extend it rather than creating another user model. Its migration is already generated and applied.
- Keep new apps under `devscore_backend/apps/` with `name = "apps.<name>"`; routes are included from `devscore_backend/api_urls.py` under `/api/v1/` with no trailing slash.
- API conventions: `{ success, message, data }` / `{ success, message, errors }`; request flow `urls → views → serializers → services/selectors → models` with business logic in services. `apps/core` owns renderer, exception handler, pagination, permissions, throttling and abstract base models.
- Business rules live in the requirements doc: server-side timing, credit ledger, assessment snapshots, and object-level ownership checks are non-negotiable.

## Workflow commands
- `.opencode/commands/create-spec.md` (`/create-spec <step> <slug>`) writes `.opencode/specs/<step>-<slug>.md` for one of the 16 roadmap steps (`.opencode/specs/` does not exist yet; plans currently live in `docs/step*_plan.md`); `.opencode/commands/implementation_explanation.md` writes `.opencode/implementation-notes/<step>-<slug>.md` for completed work (notes for Steps 1–6 exist).
- Those workflows are documentation-only: no application code changes, no package installs, no migrations, and no `git`/`gh` commands — version control is handled manually by the user.
