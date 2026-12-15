# AGENTS.md

## Project and source of truth
- DevScore: full-stack developer assessment platform — Django REST API in `devscore_backend/`, Next.js (App Router, TS) in `devscore_frontend/`.
- `developer-assessment-platform-requirement.md` is the authoritative spec (stack, folder layout §3.1, API envelope/paths §10, state machines §5.5, business rules §7, security §13). If code conflicts with it, flag the conflict rather than guessing.
- Repo is early scaffold: backend is a bare Django skeleton (SQLite, no apps/DRF/requirements.txt yet); frontend is mostly stock create-next-app. Do not assume features described in the spec exist.

## Commands
- Backend virtualenv is at repo root `venv/` (Python 3.13, Django 5.2.20 only). Run from repo root:
  - `.\venv\Scripts\python.exe devscore_backend\manage.py check`
  - `.\venv\Scripts\python.exe devscore_backend\manage.py migrate`
  - `.\venv\Scripts\python.exe devscore_backend\manage.py runserver`
- Frontend commands run from `devscore_frontend/` (npm lockfile): `npm run dev`, `npm run build`, `npm run lint`.
  - No typecheck or test script exists; use `npx tsc --noEmit` for typecheck. `npm run lint` is plain `eslint` (no args).

## Frontend quirks (Next.js 16.5.1 / React 19.3.1)
- This Next.js version differs from training data; consult bundled docs under `devscore_frontend/node_modules/next/dist/docs/` before using unfamiliar APIs.
- `next.config.ts` enables `cacheComponents` and `partialPrefetching`.
- Tailwind v4 is wired through the `@tailwindcss/turbopack` loader in `next.config.ts`; there is no PostCSS config.
- Path alias `@/*` maps to `devscore_frontend/src/*`.
- `/create-spec` expects `devscore_frontend/AGENTS.md`, which does not exist yet (do not confuse it with `node_modules/next/AGENTS.md`).

## Backend constraints
- Create the custom `User` model in `accounts` before the first migration; use `apps.<name>` naming and the `apps/` + split `settings/` layout from requirement §3.1 when adding apps (updating `DJANGO_SETTINGS_MODULE` in `manage.py`, `wsgi.py`, `asgi.py`, and `celery.py`).
- API convention: paths under `/api/v1/` with no trailing slash; responses use `{ success, message, data }` / `{ success, message, errors }`; request flow is `urls → views → serializers → services/selectors → models` with business logic in services.

## Workflow commands
- `.opencode/commands/create-spec.md` (`/create-spec <step> <slug>`) writes `.opencode/specs/<step>-<slug>.md` for one of the 16 roadmap steps; `.opencode/commands/implementation_explanation.md` writes `.opencode/implementation-notes/<step>-<slug>.md` for completed work. Neither directory exists yet.
- Those workflows are documentation-only: no application code changes, no package installs, no migrations, and no `git`/`gh` commands — version control is handled manually by the user.
