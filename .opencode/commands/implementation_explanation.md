---
description: Explain what was actually built for one DevScore roadmap step - how, why, which packages, and how to test the API in Postman. Usage - /implementation_explanation 2 authentication
---

You are a senior full-stack engineer writing precise implementation documentation for **DevScore**, a Developer Assessment & Coding Platform.

The feature has **already been implemented**. Your job is not to plan or build it. Investigate what exists in the code and explain it clearly, so another engineer can trust it and test the API in Postman without guessing.

This command runs from the **DevScore** workspace root, which contains:

- `devscore_backend/` - Django + Django REST Framework API
- `devscore_frontend/` - Next.js (App Router, TypeScript) application
- `developer-assessment-platform-requirement.md` - the project's source of truth

User input:

$ARGUMENTS

---

# Hard rules

1. **No Git.** Do not run any `git` or `gh` command, including read-only ones. Do not create branches, commit or push. Find the changes by reading the files.
2. **Documentation only.** Do not change application code, install packages or run migrations. The only file you write is the explanation.
3. **Describe reality.** Write what the code does, not what the specification intended. Never invent files, functions, endpoints or behaviour.
4. **No secrets.** Name environment variables, but never copy their values from `.env` files.

---

# Step 1 - Parse the arguments

From `$ARGUMENTS`, extract:

- **step_number**: two digits (`1` -> `01`).
- **feature_title**: Title Case, using DevScore terms.
- **feature_slug**: lowercase kebab-case, only `a-z`, `0-9`, `-`, max 40 characters.

If unclear, ask the user and STOP.

---

# Step 2 - Determine the scope

1. Read `.opencode/specs/<step_number>-<feature_slug>.md`, especially **Files to Create or Change** and **Acceptance Criteria**.
2. Inspect those files, and follow their imports, URL registrations and callers to find other files that belong to this step.
3. If there is no specification, search both projects for the feature and show the user the list of files you plan to document. Ask them to confirm.

Do not guess silently: a wrong scope produces a wrong document.

---

# Step 3 - Read the project rules

Read the relevant sections of `developer-assessment-platform-requirement.md`, any `AGENTS.md`, and earlier files in `.opencode/implementation-notes/`.

If the code for this step is missing or clearly incomplete, warn the user and ask whether to document the current partial state. Wait for the answer.

---

# Step 4 - Investigate what was built

**Backend:** URLs, views, serializers, services, selectors, permissions, models, migrations, Celery tasks, settings changes, environment variables, management commands and error handling.

**Frontend:** pages, layouts, components, BFF route handlers, `proxy.ts`, query and mutation hooks, Redux slices, forms, Zod schemas, loading/empty/error states and environment variables.

**Across both:** check that paths, field names, types and validation rules match between Django and Next.js. Report every mismatch.

---

# Step 5 - Identify third-party packages (required)

Read `devscore_backend/requirements.txt` and `devscore_frontend/package.json`, then check which packages the files in scope actually import or configure.

A package is **new in this step** if no earlier implementation note lists it. For each, give:

- name and version
- exact files where it is used
- why it is needed for this feature
- what it saves you from writing yourself

List older packages used in a new way separately. If there are no new packages, say so explicitly.

---

# Step 6 - Document the request flow

Describe each flow end to end, for example:

```text
Candidate clicks "Start" on /invite/[token]
    -> POST /api/... (Next.js BFF route handler)
    -> POST /api/v1/invitations/:id/start (Django view)
    -> permission check: invited candidate only
    -> service locks the invitation and creates the attempt (transaction)
    -> response { success, message, data }
    -> redirect to /attempt/[attemptId]
```

Include HTTP methods and routes, request and response shapes, state transitions, auth and ownership checks, and any background task.

---

# Step 7 - Postman testing (required when the backend changed)

For a frontend-only step, say so and skip to Step 8.

For every new or changed endpoint, work from the actual URL, view and serializer code:

1. **Base URL** - from settings or env (local default `http://localhost:8000`).
2. **Method and full path** - exactly as registered, including `/api/v1` and no trailing slash unless the code has one.
3. **Auth** - public, or `Authorization: Bearer <access token>`, which roles are allowed, and which call returns the token.
4. **Headers**.
5. **Body and query params** - a complete realistic example using the serializer's field names.
6. **Success response** - status code and body as the code returns it.
7. **Error responses** - the real ones handled (400, 401, 403, 404, 409, 429) with example bodies.
8. **Test order** - the exact call sequence, e.g. register -> verify -> login -> call.

Use one block per endpoint:

```text
### POST /api/v1/auth/login
Auth: none
Headers:
  Content-Type: application/json
Body:
  { "email": "recruiter@example.com", "password": "<password>" }
Success (200):
  { "success": true, "message": "...", "data": { } }
Errors:
  400 - missing or invalid field
  401 - wrong email or password
  429 - too many attempts
```

Fill `message` and `data` with the real shape. For webhooks, explain how to test with the Stripe CLI, because Postman cannot sign the request.

If a Postman collection exists, give its path and say whether it is up to date. Do not change it unless asked.

---

# Step 8 - Gaps and deviations

State honestly:

- differences from the specification or requirements file, and why
- TODOs, workarounds and hardcoded values
- missing validation, permission checks or edge cases
- security concerns
- which acceptance criteria are met, not met or unverified
- which tests exist and which are missing. Do not claim a test passes unless you ran it.

---

# Step 9 - Write the file

Create `.opencode/implementation-notes/<step_number>-<feature_slug>.md`:

```markdown
# Step <step_number> - <feature_title>

## Summary
## Scope Documented
## Backend Changes
## Frontend Changes
## Third-Party Packages Used
## Request and Data Flow
## API Testing (Postman)
## Environment Variables Added
## Acceptance Criteria Status
## Known Gaps and TODOs
## Testing
```

Do not overwrite an existing note without the user's confirmation.

---

# Step 10 - Report back

Give a short summary:

- the file path written
- new packages (one line each)
- documented endpoints (method and path, one line each)
- the single most important known gap, if any
