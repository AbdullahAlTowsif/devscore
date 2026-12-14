# 💻 Developer Assessment & Coding Platform — Project Requirements

> A full-stack platform where companies create coding assessments, invite candidates, evaluate their submissions and make hiring decisions from clear reports.
>
> **Frontend:** Next.js (App Router, TypeScript) · **Backend:** Django REST Framework · **Database:** PostgreSQL

---

## 📑 Contents

1. [Project Overview](#1-project-overview)
2. [Tech Stack](#2-tech-stack)
3. [System Architecture](#3-system-architecture)
   - [3.1 Project Folder Structure](#31-project-folder-structure)
4. [User Roles & Permissions](#4-user-roles--permissions)
5. [Core Workflows](#5-core-workflows)
6. [Features](#6-features)
7. [Business Rules](#7-business-rules)
8. [Database Design](#8-database-design)
9. [Transactions, Caching & Background Jobs](#9-transactions-caching--background-jobs)
10. [API Requirements](#10-api-requirements)
11. [Frontend Requirements](#11-frontend-requirements)
12. [Pages & Routes](#12-pages--routes)
13. [Authentication & Security](#13-authentication--security)
14. [Integrations](#14-integrations)
15. [Analytics & Reporting](#15-analytics--reporting)
16. [Important Edge Cases](#16-important-edge-cases)
17. [Code Quality & Testing](#17-code-quality--testing)
18. [Deployment](#18-deployment)
19. [Definition of Done](#19-definition-of-done)

---

## 1. Project Overview

### 🎯 The Problem

Hiring developers from CVs alone is slow and unreliable. Companies often test candidates with shared documents and manual review, which makes results inconsistent, easy to cheat and hard to compare.

### 💡 The Solution

One platform that covers the whole assessment lifecycle:

```text
Company ─► Create Assessment ─► Add Problems ─► Invite Candidates
                                                       │
Company Report ◄─ Score ◄─ Evaluation ◄─ Submission ◄─ Candidate Attempts
```

- **Recruiters** build assessments from a reusable problem bank (coding, MCQ, written).
- **Candidates** take timed tests in the browser with a real code editor.
- **Code** is run against test cases in an isolated sandbox and scored automatically.
- **Admins** keep the platform safe, moderated and measurable.

### ✅ Project Goals

- A real domain system, not a simple CRUD dashboard.
- Three distinct roles, each with its own workflow and dashboard.
- Server-enforced timing, permissions and payments.
- Real API and real data only: no mock JSON, lorem ipsum, placeholder images or unfinished components in core workflows.

### 🚫 Out of Scope (Version 1)

Video or webcam proctoring, live pair-programming interviews, multiple team members per company, subscription billing and a native mobile app.

---

## 2. Tech Stack

### 🎨 Frontend

| Category | Technology | Purpose |
|---|---|---|
| Framework | Next.js 16 (App Router), TypeScript | Rendering, routing, type safety |
| Styling & UI | Tailwind CSS, shadcn/ui | Responsive, accessible UI |
| Server state | **TanStack Query** | Fetching, caching, mutations, optimistic updates |
| Client state | **Redux Toolkit** + React Redux | UI-only state (editor settings, attempt navigation, sidebar) |
| Forms & validation | **@tanstack/react-form + Zod** | All forms, type-safe validation |
| Authentication | **JWT** in httpOnly cookies + Next.js `proxy.ts` | Sessions and protected routes |
| Payments | **Stripe** Checkout (test mode) | Credit purchases |
| Charts | **Recharts** | Dashboards and analytics |
| Code editor | Monaco Editor (`@monaco-editor/react`) | In-browser coding |
| Media & icons | `next/image`, Lucide React | Optimized images, consistent icons |
| Notifications | Sonner | Toast messages |
| Deployment | **Vercel** | Production hosting |

> `proxy.ts` is the Next.js 16 name for what was previously `middleware.ts`.
> Use the latest patched 16.x release. A Next.js security release is scheduled for 15 December 2026.

### ⚙️ Backend

| Category | Technology | Purpose |
|---|---|---|
| Runtime & framework | Python 3.13, **Django 5.2 LTS**, Django REST Framework (DRF) | REST API |
| Database & ORM | PostgreSQL, Django ORM, psycopg 3 | Relations, constraints, indexes, transactions, migrations |
| Validation | DRF serializers | Strict server-side input validation |
| Authentication | `djangorestframework-simplejwt`, `google-auth` | Email/password, Google login, JWT |
| Filtering | `django-filter`, DRF search & ordering | Search, filter, sort, paginate |
| Caching & state | **Redis** (Render Key Value) | Caching, rate limiting, task queue |
| Background jobs | **Celery** + Celery Beat | Emails, code judging, expiry sweeps |
| Email | **Resend** through `django-anymail` | Transactional emails |
| File storage | **Cloudinary** (official Python SDK) | Images and documents |
| Payments | **Stripe** Python SDK | Checkout sessions and webhooks |
| Code execution | **Judge0 CE** | Isolated sandbox for candidate code |
| API docs | `drf-spectacular` (Swagger/OpenAPI) + Postman collection | Interactive documentation |
| Security | Django `SecurityMiddleware`, `django-csp`, `django-cors-headers`, DRF throttling | Headers, CORS, rate limits |
| Server & config | Gunicorn, WhiteNoise, `django-environ` | Production serving and settings |
| Code quality | Ruff, mypy + `django-stubs` | Linting, formatting, type checks |
| Testing | pytest, `pytest-django`, `factory_boy` | Unit and API tests |
| Deployment | **Render** | Production API hosting |

---

## 3. System Architecture

```text
┌──────────┐      ┌──────────────────────────┐      ┌──────────────────────┐
│ Browser  │─────►│ Next.js on Vercel        │─────►│ Django API on Render │
│          │      │ pages, proxy.ts,         │Bearer│ /api/v1/...          │
└────┬─────┘      │ route handlers (BFF)     │ JWT  └───┬──────────────────┘
     │            └──────────────────────────┘          │
     │ signed upload                                    ├─► PostgreSQL
     ▼                                                  ├─► Redis ─► Celery worker
 Cloudinary                                             ├─► Judge0 (code sandbox)
                                                        ├─► Stripe ◄─ webhook
                                                        └─► Resend (email)
```

- The browser talks to Next.js. Route handlers act as a **Backend-for-Frontend (BFF)**: they read the JWT from httpOnly cookies and forward requests to Django with a `Bearer` header.
- Server Components call Django directly from the server.
- **Django is the single source of truth** for permissions, timers, scores and credits. Frontend checks exist only for user experience.
- Backend layering: `urls → views → serializers → services → models`. Business logic lives in services, not in views.

### Suggested Django Apps

`accounts` · `companies` · `problems` · `assessments` · `attempts` · `evaluations` · `payments` · `notifications` · `analytics` · `audit` · `core`

---

### 3.1 Project Folder Structure

```text
DevScore/
├── venv/                                      # Python virtual environment (never shared)
├── .opencode/
│   ├── commands/                              # create-spec.md, implementation_explanation.md
│   ├── specs/                                 # one specification per roadmap step
│   └── implementation-notes/                  # one explanation per completed step
├── devscore_backend/                          # Django REST API
├── devscore_frontend/                         # Next.js app
└── developer-assessment-platform-requirement.md
```

> **This is the starting structure. More files and folders may be added as the project needs them.** Create each one when the feature that uses it is built, in the matching place.

#### Backend: `devscore_backend/`

```text
devscore_backend/
├── manage.py
├── requirements.txt
├── pyproject.toml                             # Ruff, mypy, pytest configuration
├── build.sh                                   # Render build: install, collectstatic, migrate
├── .env.example
├── .gitignore
├── README.md
├── devscore_backend/                          # project configuration
│   ├── __init__.py                            # loads the Celery app
│   ├── settings/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── development.py
│   │   └── production.py
│   ├── urls.py                                # root URLs
│   ├── api_urls.py                            # everything under /api/v1/
│   ├── celery.py
│   ├── asgi.py
│   └── wsgi.py
├── apps/
│   ├── __init__.py
│   ├── core/                                  # shared code, contact, uploads, health
│   │   ├── models.py                          # base models (UUID, timestamps, soft delete)
│   │   ├── renderers.py                       # { success, message, data }
│   │   ├── exceptions.py                      # { success, message, errors }
│   │   ├── pagination.py
│   │   ├── permissions.py                     # role and ownership checks
│   │   ├── throttling.py
│   │   ├── integrations/                      # judge0, stripe, cloudinary, email wrappers
│   │   └── management/commands/seed_demo.py
│   ├── accounts/                              # users, auth, candidate profile
│   ├── companies/                             # company profile, credit balance
│   ├── problems/                              # problem bank, options, test cases, tags
│   ├── assessments/                           # assessments and invitations
│   ├── attempts/                              # attempts, answers, code submissions, proctoring
│   ├── evaluations/                           # review queue, scoring, results
│   ├── payments/                              # credit packs, Stripe, webhook, ledger
│   ├── notifications/
│   ├── analytics/
│   └── audit/
└── templates/
    └── emails/
```

**Inside each app** (only the files it needs):

```text
assessments/
├── migrations/
├── tests/
├── __init__.py
├── admin.py
├── apps.py                                    # name = "apps.assessments"
├── models.py
├── serializers.py                             # input validation and output shape
├── views.py                                   # thin: permission, serializer, service
├── urls.py
├── services.py                                # business logic and transactions
├── selectors.py                               # read queries
├── permissions.py
├── filters.py
└── tasks.py                                   # Celery tasks
```

**Backend conventions**
- Request flow: `urls → views → serializers → services / selectors → models`.
- API paths have no trailing slash, matching section 10.
- Splitting `settings.py` into `settings/` means updating `DJANGO_SETTINGS_MODULE` in `manage.py`, `wsgi.py`, `asgi.py` and `celery.py`, and adding one more `.parent` to `BASE_DIR`.
- Create the custom `User` model in `accounts` **before running the first migration**.

#### Frontend: `devscore_frontend/`

```text
devscore_frontend/                             # Next.js 16, App Router
├── public/
├── src/
│   ├── app/
│   │   ├── layout.tsx                         # root layout: fonts, providers, <Toaster />
│   │   ├── globals.css                        # Tailwind v4 + shadcn/ui CSS variables
│   │   ├── favicon.ico
│   │   ├── error.tsx
│   │   ├── global-error.tsx
│   │   ├── not-found.tsx
│   │   ├── (public)/                          # public navbar + footer
│   │   │   ├── layout.tsx
│   │   │   ├── page.tsx                       # landing
│   │   │   ├── about/page.tsx
│   │   │   ├── services/page.tsx
│   │   │   ├── pricing/page.tsx
│   │   │   └── contact/page.tsx
│   │   ├── (auth)/                            # no login required
│   │   │   ├── login/page.tsx
│   │   │   ├── register/page.tsx
│   │   │   ├── verify-email/page.tsx
│   │   │   ├── forgot-password/page.tsx
│   │   │   └── reset-password/page.tsx
│   │   ├── (protected)/                       # login required (guarded by proxy.ts)
│   │   │   ├── layout.tsx                     # shared shell: navbar/sidebar + auth check
│   │   │   ├── dashboard/                     # candidate
│   │   │   │   ├── page.tsx
│   │   │   │   ├── results/[attemptId]/page.tsx
│   │   │   │   ├── history/page.tsx
│   │   │   │   └── profile/page.tsx
│   │   │   └── recruiter/
│   │   │       ├── page.tsx                   # overview
│   │   │       ├── assessments/
│   │   │       │   ├── page.tsx
│   │   │       │   ├── new/page.tsx           # wizard
│   │   │       │   └── [id]/page.tsx
│   │   │       ├── problems/
│   │   │       │   ├── page.tsx
│   │   │       │   └── new/page.tsx           # create or edit
│   │   │       ├── evaluations/
│   │   │       │   ├── page.tsx
│   │   │       │   └── [attemptId]/page.tsx
│   │   │       ├── billing/page.tsx
│   │   │       └── profile/page.tsx
│   │   ├── admin/                             # literal folder, admin only
│   │   │   ├── layout.tsx
│   │   │   ├── page.tsx                       # analytics
│   │   │   ├── manage/page.tsx
│   │   │   ├── assessments/page.tsx
│   │   │   ├── reports/page.tsx
│   │   │   └── settings/page.tsx
│   │   ├── invite/[token]/page.tsx            # public invitation preview
│   │   ├── attempt/[attemptId]/               # login required, distraction-free
│   │   │   ├── layout.tsx
│   │   │   └── page.tsx
│   │   ├── payment/
│   │   │   ├── success/page.tsx
│   │   │   └── cancel/page.tsx
│   │   └── api/                               # BFF route handlers
│   │       ├── auth/                          # login, demo-login, google, logout
│   │       └── [...path]/route.ts             # forwards to Django with the Bearer token
│   ├── components/
│   │   ├── ui/                                # shadcn/ui generated components
│   │   ├── shared/                            # Navbar, DataTable, StatCard, StatusBadge, EmptyState...
│   │   ├── providers/                         # theme, query and store providers
│   │   └── modules/
│   │       ├── auth/
│   │       ├── marketing/
│   │       ├── dashboard/
│   │       ├── problems/
│   │       ├── assessments/
│   │       ├── invitations/
│   │       ├── attempts/                      # CodeEditor, CountdownTimer, QuestionPanel
│   │       ├── evaluations/
│   │       ├── billing/
│   │       ├── profile/                       # FileUpload, TagInput
│   │       ├── notifications/
│   │       └── admin/
│   ├── lib/
│   │   ├── serverFetch.ts                     # THE server-side fetch wrapper (cookie-based auth)
│   │   ├── apiClient.ts                       # browser calls to /api/*
│   │   ├── auth.ts                            # cookie and JWT helpers
│   │   ├── validations/                       # Zod schemas
│   │   └── utils.ts                           # cn() and helpers
│   ├── store/                                 # Redux Toolkit: store, typed hooks, slices/
│   ├── hooks/                                 # useAuth, useDebounce, useCountdown...
│   ├── types/                                 # shared TS types
│   ├── config/                                # app constants
│   └── proxy.ts                               # role-based route protection and token refresh
├── .env.local.example
├── .gitignore
├── AGENTS.md
├── components.json                            # shadcn/ui config
├── eslint.config.mjs
├── next.config.ts
├── package.json
├── package-lock.json
├── postcss.config.mjs
└── tsconfig.json                              # "@/*": ["./src/*"]
```

**Frontend conventions**
- Pages stay thin and compose components from `components/modules/<feature>/`.
- Every data-fetching page folder also has a `loading.tsx` (not repeated in the tree).
- Server Components use `serverFetch.ts`; the browser calls `/api/*` route handlers. Django is never called directly from browser code (Cloudinary uploads and Stripe redirects excepted).
- Server Components cannot set cookies, so token refresh happens in `proxy.ts` and route handlers only.

---

## 4. User Roles & Permissions

Three fixed primary roles. Question authoring and evaluation are duties of the Recruiter.

| Role | Who | Main responsibilities |
|---|---|---|
| 👤 **Candidate** | Developer being assessed | Accept invitations, take assessments, view results and history |
| 🏢 **Recruiter** | Company representative | Manage company, problems, assessments, invitations, evaluations, billing |
| 🛡️ **Admin** | Platform operator | Manage users and companies, moderate content, view payments, audit logs, analytics |

### Permission Matrix

| Action | Candidate | Recruiter | Admin |
|---|:---:|:---:|:---:|
| Create / edit problems and assessments | ❌ | ✅ own company | 👁️ view and moderate |
| Invite candidates | ❌ | ✅ own company | ❌ |
| Take an assessment | ✅ invited only | ❌ | ❌ |
| Evaluate answers | ❌ | ✅ own company | ❌ |
| View results | ✅ own, once published | ✅ own company | ✅ |
| See hidden test cases and correct answers | ❌ | ✅ own problems | ✅ |
| Buy credits | ❌ | ✅ | ❌ |
| Manage users, roles, credit packs | ❌ | ❌ | ✅ |
| View audit logs | ❌ | ❌ | ✅ |

> Every rule is enforced twice: **route and UI level** in Next.js, and **object level** in DRF permission classes. A recruiter must never read another company's data.

---

## 5. Core Workflows

### 5.1 Recruiter: Build and Invite

1. Register, verify email, complete the company profile.
2. Add problems to the problem bank (with options or test cases).
3. Create an assessment with a multi-step wizard:
   **Details → Questions → Scoring & Rules → Review → Publish**
4. Buy credits if needed.
5. Invite candidates by email, one at a time or in bulk.

### 5.2 Candidate: Attempt

1. Open the invitation link, then register or log in with the invited email.
2. Read instructions, duration and anti-cheating rules.
3. Start the attempt (the server starts the timer).
4. Answer questions. Answers auto-save. Code can be run against sample tests.
5. Submit manually, or the server auto-submits when time ends.

### 5.3 Evaluation

1. MCQ answers are scored instantly.
2. Coding answers are judged against hidden test cases in the background.
3. Written answers enter the recruiter's review queue.
4. The recruiter adds scores and feedback, then **publishes the result**.
5. The candidate is notified, and the recruiter gets a ranked report.

### 5.4 Payment

```text
Choose credit pack ─► Django creates Checkout Session ─► Stripe page
      ├─ Paid      ─► webhook verified ─► credits added ─► /payment/success
      └─ Cancelled ─► /payment/cancel   (no credits added)
```

### 5.5 State Machines

| Entity | States |
|---|---|
| Assessment | `DRAFT → PUBLISHED → CLOSED → ARCHIVED` |
| Invitation | `PENDING → ACCEPTED`, or `DECLINED` / `EXPIRED` / `REVOKED` |
| Attempt | `IN_PROGRESS → SUBMITTED or AUTO_SUBMITTED → EVALUATING → PENDING_REVIEW → EVALUATED → RESULT_PUBLISHED` |
| Code submission | `QUEUED → RUNNING → ACCEPTED / WRONG_ANSWER / TIME_LIMIT / MEMORY_LIMIT / RUNTIME_ERROR / COMPILE_ERROR / JUDGE_ERROR` |
| Payment | `PENDING → PAID`, or `FAILED` / `CANCELLED` / `EXPIRED` / `REFUNDED` |

`PENDING_REVIEW` is skipped when an attempt has no written answers. Any transition not listed for an entity is rejected by the service layer.

---

## 6. Features

### 🔐 Accounts
- Register as Candidate or Recruiter; Admin accounts are seeded or created by an admin.
- Email/password and Google login, email verification, forgot/reset/change password, logout.

### 👤 Profiles
- **Candidate:** photo, headline, bio, skills, experience, links, resume upload.
- **Company:** logo, name, website, industry, size, description.

### 📚 Problem Bank
- Question types: **Coding**, **MCQ** (single or multiple answer), **Written**.
- Difficulty, tags, points, search and filters.
- Coding problems: statement, constraints, starter code, time and memory limits, sample and hidden test cases with weights.
- Languages: Python, JavaScript, Java, C++.

### 📝 Assessments
- Duration, pass mark, instructions, question order, optional shuffling.
- Draft, publish, close, archive and duplicate.

### ✉️ Invitations
- Single or bulk invite, secure unique link, expiry date, resend, revoke, reminder email.

### ⏱️ Attempts
- Server-side timer, auto-save, resume after refresh or disconnect.
- **Run** (sample tests only) and **Submit** (all tests).

### 🛡️ Anti-Cheating
- Records tab switches, window blur, fullscreen exit, copy and paste, and multiple active sessions.
- One active attempt per invitation; optional question and option shuffling.
- Events appear as a **review signal** for recruiters. They never fail a candidate automatically.
- Candidates are told what is recorded before they start.

### 🧮 Evaluation & Reports
- Automatic scoring, manual review with comments, per-question breakdown.
- Ranked candidate list, pass/fail, CSV export, assessment history.

### 🔔 Notifications
- In-app notifications (header menu for every role) plus email for important events.

### 🧰 Administration
- Manage users, roles and companies; suspend or restore accounts.
- Moderate assessments, manage credit packs, view payments, contact messages and audit logs.

---

## 7. Business Rules

**Credits**
- 1 credit = 1 candidate invitation. A new company gets 3 free credits.
- Default packs (editable by admin): Starter 10 credits / $10, Growth 50 / $40, Scale 200 / $120.
- A credit is returned if an invitation is revoked, declined or expires **before** the attempt starts.
- A balance can never be negative. Every change is written to a credit ledger.

**Assessments**
- Publishing requires at least one question, a duration above zero and a pass mark within the total score. Every coding question needs at least one sample and one hidden test case.
- Publishing takes a **snapshot** of its questions, so later edits to the problem bank do not change live or past assessments.
- A published assessment's content is locked. Duplicate it to make changes.
- Closing stops new invitations and new starts; attempts in progress may finish.

**Invitations & Attempts**
- Only the invited email can use an invitation.
- A candidate gets one attempt per invitation.
- Invitations are valid for 7 days by default (the deadline to **start**).
- `expires_at = started_at + duration`. The browser timer is display only.
- Answers received after `expires_at` (plus a 10-second network grace) are rejected.

**Scoring**
- MCQ: full points only for an exactly correct selection.
- Coding: `points × passed test weight ÷ total test weight`, using the latest submitted solution per question.
- Written: scored manually, between 0 and the question's points.
- Results are hidden from candidates until published.

---

## 8. Database Design

### Main Entities

| Entity | Key fields |
|---|---|
| `User` | email (unique), password, role, google_id, is_verified, is_active, is_demo |
| `CandidateProfile` | user (1:1), headline, bio, skills, experience, links, avatar, resume |
| `Company` | owner (1:1 User), name, logo, website, industry, size, credit_balance, status |
| `Problem` | company, type, title, statement, difficulty, points, limits, starter_code |
| `Tag` | name |
| `MCQOption` | problem, text, is_correct, order |
| `TestCase` | problem, input, expected_output, is_sample, weight |
| `Assessment` | company, title, instructions, duration, pass_mark, status |
| `AssessmentQuestion` | assessment, problem, order, points, snapshot |
| `Invitation` | assessment, email, candidate, token_hash, status, expires_at |
| `Attempt` | invitation (1:1), status, started_at, expires_at, submitted_at, score, result_published_at |
| `Answer` | attempt, question, selected_options, text, code, language, score, feedback, reviewed_by |
| `CodeSubmission` | answer, source_code, language, status, passed_count, runtime, memory, judge_token |
| `ProctorEvent` | attempt, type, occurred_at |
| `CreditPack` | name, credits, price, currency, is_active |
| `Payment` | company, pack, amount, currency, status, stripe_session_id, stripe_payment_intent |
| `CreditTransaction` | company, delta, reason, invitation, payment |
| `StripeEvent` | event_id (unique), type, processed_at |
| `Notification` | user, type, message, read_at |
| `ContactMessage` | name, email, subject, message |
| `AuditLog` | actor, action, target_type, target_id, before, after, ip, created_at |

### Relationships

```text
User ─1:1─ CandidateProfile
User ─1:1─ Company ─1:N─ Problem ─1:N─ TestCase / MCQOption
                   │        └─N:M─ Tag
                   ├─1:N─ Assessment ─1:N─ AssessmentQuestion ─N:1─ Problem
                   │            └─1:N─ Invitation ─1:1─ Attempt
                   │                                      ├─1:N─ Answer ─1:N─ CodeSubmission
                   │                                      └─1:N─ ProctorEvent
                   └─1:N─ Payment / CreditTransaction
```

### Constraints, Indexes & Data Practices

- **Unique:** user email; `(assessment, email)` for active invitations; attempt per invitation; `(attempt, question)` for answers; Stripe session and event IDs.
- **Check:** `credit_balance >= 0`, `points > 0`, `duration > 0`.
- **Indexes:** all foreign keys, `status`, `created_at`, `expires_at`, and composite indexes such as `(company, status)`.
- **Query efficiency:** `select_related`, `prefetch_related`, `only` / `values` to avoid N+1 queries.
- **Soft delete:** `deleted_at` on users, companies, problems and assessments. Deleted records are hidden by default and can be restored by an admin.
- **Audit logs:** role changes, suspensions, publish/close, revoke, score changes, result publishing, credit changes and deletes.
- UUID primary keys for anything exposed in URLs.
- Migrations are committed, and a `seed_demo` management command creates demo data.

---

## 9. Transactions, Caching & Background Jobs

### 🔒 Transaction Boundaries (`transaction.atomic`)

| Operation | Must happen together | Protection |
|---|---|---|
| Send invitations | Deduct credits, create invitations, write ledger | `select_for_update` on company; emails queued with `on_commit` |
| Start attempt | Check invitation, create attempt, mark accepted | Row lock + unique constraint |
| Submit attempt | Lock attempt, change status, queue judging | Idempotent: a second submit changes nothing |
| Stripe webhook | Record event, mark payment paid, add credits | Unique event ID; payment row lock |
| Revoke / expire invitation | Change status, refund credit | Status checked under lock |
| Publish result | Final score, status, notification | Only from `EVALUATED` |

### ⚡ Redis Caching Strategy

| Data | Lifetime | Invalidate when |
|---|---|---|
| Public content and credit packs | 1 hour | Admin changes a pack |
| Published assessment questions (no answers) | Until closed | Assessment closed |
| Dashboard statistics | 5 minutes | Time-based |
| Rate-limit counters | Per window | Automatic |

Redis is never the only copy of important data. Never cache one user's private response under a shared key.

### 🧵 Celery Jobs

- Send emails and reminders.
- Submit code to Judge0 and collect verdicts, with retries and backoff.
- Calculate attempt scores.
- **Every minute:** auto-submit expired attempts.
- **Every hour:** expire old invitations and refund credits.

> The API also checks expiry on every attempt request, so timing stays correct even if the worker is down.

---

## 10. API Requirements

At least **20 meaningful endpoints**; the list below is the full planned set. All are under `/api/v1/`.

### 10.1 Standards

**Success**
```json
{ "success": true, "message": "Operation successful", "data": {} }
```

**Error**
```json
{ "success": false, "message": "Something went wrong", "errors": [] }
```

- Use one custom DRF renderer and exception handler so every endpoint follows this format.
- Field errors look like `{ "field": "email", "message": "Enter a valid email." }`.
- Lists return `data: { "items": [], "meta": { "page", "limit", "total", "totalPages" } }`.
- Lists support `?page=1&limit=10&search=&status=&sortBy=createdAt&order=desc`.
- Correct status codes: `200, 201, 400, 401, 403, 404, 409, 429, 500`.
- Protected endpoints use `Authorization: Bearer <token>`.
- RESTful naming, documented in Swagger (`/api/v1/docs/`) and Postman.

### 10.2 Endpoints

**Legend:** 🌐 Public · 🔑 Any logged-in user · 👤 Candidate · 🏢 Recruiter · 🛡️ Admin

#### Authentication
| Method | Endpoint | Access | Purpose |
|---|---|:---:|---|
| POST | `/auth/register` | 🌐 | Register |
| POST | `/auth/login` | 🌐 | Log in |
| POST | `/auth/google` | 🌐 | Google login |
| POST | `/auth/refresh-token` | 🌐 | Rotate tokens |
| POST | `/auth/logout` | 🔑 | Blacklist refresh token |
| POST | `/auth/verify-email` | 🌐 | Verify email |
| POST | `/auth/resend-verification` | 🌐 | Resend verification |
| POST | `/auth/forgot-password` | 🌐 | Send reset link |
| POST | `/auth/reset-password` | 🌐 | Set new password |
| POST | `/auth/change-password` | 🔑 | Change password |

#### Profiles, Uploads & Notifications
| Method | Endpoint | Access | Purpose |
|---|---|:---:|---|
| GET, PATCH | `/users/me` | 🔑 | Own account |
| GET, PATCH | `/candidates/me` | 👤 | Candidate profile |
| GET, PATCH | `/companies/me` | 🏢 | Company profile |
| POST | `/uploads/signature` | 🔑 | Signed Cloudinary upload |
| GET | `/notifications` | 🔑 | List notifications |
| PATCH | `/notifications/:id/read` | 🔑 | Mark one read |
| POST | `/notifications/read-all` | 🔑 | Mark all read |

#### Problem Bank
| Method | Endpoint | Access | Purpose |
|---|---|:---:|---|
| GET, POST | `/problems` | 🏢 | List (search, filter) / create |
| GET, PATCH, DELETE | `/problems/:id` | 🏢 | Detail / update / soft delete |
| POST | `/problems/:id/test-cases` | 🏢 | Add test case |
| PATCH, DELETE | `/problems/:id/test-cases/:caseId` | 🏢 | Edit / remove |
| GET | `/tags` | 🏢 | List tags |

#### Assessments & Invitations
| Method | Endpoint | Access | Purpose |
|---|---|:---:|---|
| GET, POST | `/assessments` | 🏢 | List / create |
| GET, PATCH, DELETE | `/assessments/:id` | 🏢 | Detail / update / soft delete |
| PUT | `/assessments/:id/questions` | 🏢 | Set questions and order |
| POST | `/assessments/:id/publish` | 🏢 | Publish |
| POST | `/assessments/:id/close` | 🏢 | Close |
| POST | `/assessments/:id/archive` | 🏢 | Archive |
| POST | `/assessments/:id/duplicate` | 🏢 | Duplicate |
| GET, POST | `/assessments/:id/invitations` | 🏢 | List / bulk invite |
| POST | `/invitations/:id/resend` | 🏢 | Resend |
| POST | `/invitations/:id/revoke` | 🏢 | Revoke and refund |
| GET | `/invitations/me` | 👤 | My invitations |
| GET | `/invitations/token/:token` | 🌐 | Preview invitation (limited data) |
| POST | `/invitations/:id/decline` | 👤 | Decline |
| POST | `/invitations/:id/start` | 👤 | Start attempt |

#### Attempts
| Method | Endpoint | Access | Purpose |
|---|---|:---:|---|
| GET | `/attempts/me` | 👤 | Attempt history |
| GET | `/attempts/:id` | 👤 | Questions, saved answers, time left |
| PUT | `/attempts/:id/answers/:questionId` | 👤 | Auto-save answer |
| POST | `/attempts/:id/run` | 👤 | Run code on sample tests |
| POST | `/attempts/:id/submissions` | 👤 | Submit code for one question |
| GET | `/submissions/:id` | 👤 | Poll run or submission status |
| POST | `/attempts/:id/events` | 👤 | Record anti-cheating events |
| POST | `/attempts/:id/submit` | 👤 | Final submit |
| GET | `/attempts/:id/result` | 👤 | Published result |

#### Evaluation & Reports
| Method | Endpoint | Access | Purpose |
|---|---|:---:|---|
| GET | `/evaluations/queue` | 🏢 | Attempts waiting for review |
| GET | `/evaluations/attempts/:id` | 🏢 | Full attempt with events |
| PATCH | `/evaluations/answers/:id` | 🏢 | Score and comment |
| POST | `/evaluations/submissions/:id/rerun` | 🏢 | Re-run after a judge error |
| POST | `/evaluations/attempts/:id/complete` | 🏢 | Finalize scoring |
| POST | `/evaluations/attempts/:id/publish` | 🏢 | Publish result |
| GET | `/assessments/:id/results` | 🏢 | Ranked candidates |
| GET | `/assessments/:id/results/export` | 🏢 | CSV file (the one non-JSON response) |

#### Payments
| Method | Endpoint | Access | Purpose |
|---|---|:---:|---|
| GET | `/credit-packs` | 🌐 | Pricing |
| POST | `/payments/checkout` | 🏢 | Create Checkout Session |
| POST | `/payments/webhook` | 🌐 (Stripe signature) | Confirm payment |
| GET | `/payments` | 🏢 | Payment history |
| GET | `/payments/:id` | 🏢 | Payment detail |
| GET | `/payments/session/:sessionId` | 🏢 | Status for success page |
| GET | `/companies/me/credit-ledger` | 🏢 | Credit history |

#### Analytics, Admin & Public
| Method | Endpoint | Access | Purpose |
|---|---|:---:|---|
| GET | `/analytics/candidate` | 👤 | Candidate stats |
| GET | `/analytics/recruiter` | 🏢 | Company stats |
| GET | `/admin/dashboard-stats` | 🛡️ | Platform stats |
| GET, POST | `/admin/users` | 🛡️ | List / create users |
| GET, PATCH, DELETE | `/admin/users/:id` | 🛡️ | Detail / update / soft delete |
| PATCH | `/admin/users/:id/role` | 🛡️ | Change role |
| PATCH | `/admin/users/:id/status` | 🛡️ | Suspend or activate |
| POST | `/admin/users/:id/restore` | 🛡️ | Restore |
| GET | `/admin/companies` | 🛡️ | List companies |
| PATCH | `/admin/companies/:id/status` | 🛡️ | Suspend or activate |
| GET | `/admin/assessments` | 🛡️ | Moderation list |
| GET | `/admin/assessments/:id` | 🛡️ | Questions and results |
| PATCH | `/admin/assessments/:id/status` | 🛡️ | Force close |
| GET | `/admin/payments` | 🛡️ | All payments |
| GET, POST | `/admin/credit-packs` | 🛡️ | List / create packs |
| PATCH, DELETE | `/admin/credit-packs/:id` | 🛡️ | Update / deactivate |
| GET | `/admin/audit-logs` | 🛡️ | Audit trail |
| GET | `/admin/contact-messages` | 🛡️ | Contact inbox |
| POST | `/contact` | 🌐 | Contact form |
| GET | `/health` | 🌐 | Health check |

---

## 11. Frontend Requirements

### 🏗️ Next.js Architecture
- App Router with **Server Components by default**; add `"use client"` only for state, effects or event handlers.
- Proper use of `layout.tsx`, `page.tsx`, `loading.tsx`, `error.tsx` and `not-found.tsx`.
- Route groups `(public)`, `(auth)` and `(protected)`, plus a literal `admin/` folder (see [3.1](#31-project-folder-structure)).

### 🔄 Data & State
- TanStack Query for client-side server data: query keys, caching, invalidation and optimistic updates (e.g. marking notifications read).
- Poll submission status until a final verdict.
- **Redux Toolkit** only for client UI state (editor settings, attempt navigation, sidebar). Server data stays in TanStack Query, so RTK Query is not used.
- Create the store per request with a client `StoreProvider`, use typed `useAppDispatch` and `useAppSelector` hooks, and never read or write the store from Server Components.

### 📝 Forms
- Every form uses `@tanstack/react-form` + Zod.
- Zod rules match the DRF serializer rules.
- Real-time, human-readable errors; map API field errors back to inputs.
- Disable submit while pending.
- Multi-step wizard: **Create Assessment**.

### 🔗 URL State
All search, filters, sorting and pagination live in the URL (`?page=2&status=published&search=python`) using `useSearchParams`, so views can be shared and bookmarked.

### 🎨 UI / UX
- Mobile-first and fully responsive. On small screens the attempt page switches to tabs (Question / Editor / Output).
- One color palette, type scale and spacing system.
- **Skeleton loader** (`loading.tsx`) on every data-fetching page; no blank screens or full-page spinners.
- **Empty state** with icon and message on every list and table.
- **Error state:** toast for API failures, `error.tsx` for page crashes.
- Accessibility: keyboard navigation, ARIA labels, focus management in dialogs, WCAG AA contrast.
- Role-based navigation: users only see what their role can use.

### ♻️ Reusable Pieces
- **Components:** `DataTable`, `StatCard`, `StatusBadge`, `SearchInput`, `Pagination`, `EmptyState`, `ConfirmDialog`, `FileUpload`, `CodeEditor`, `CountdownTimer`.
- **Hooks:** `useAuth`, `useDebounce`, `usePagination`, `useUrlFilters`, `useAutoSave`, `useCountdown`, `useProctoring`.

### 🚀 Performance & SEO
- `next/image` for all images, lazy-load Monaco and charts, code splitting, avoid unnecessary re-renders.
- Metadata API (title, description, Open Graph) on all public pages.
- TypeScript strict mode, **no `any`**; typed API responses, props and form data.

### 🔐 Mandatory: One-Click Demo Login

```text
┌───────────────────────────────────────────────┐
│               Welcome Back 👋                 │
│  Email     [____________________________]     │
│  Password  [____________________________]     │
│                 [ 🔐 Login ]                  │
│           [ Continue with Google ]            │
│  ─────────────── OR ───────────────           │
│            🚀 Quick Demo Login                │
│  ┌──────────┐ ┌──────────┐ ┌──────────────┐   │
│  │ 🛡️ Admin │ │ 🏢 Recru-│ │ 👤 Candidate │   │
│  │          │ │    iter  │ │              │   │
│  │ [Login]  │ │ [Login]  │ │   [Login]    │   │
│  └──────────┘ └──────────┘ └──────────────┘   │
└───────────────────────────────────────────────┘
```

Each button logs in immediately and opens `/admin`, `/recruiter` or `/dashboard`. Demo credentials stay in server-only environment variables. Because anyone can use them, demo accounts (`is_demo`) cannot change passwords or roles, delete records or suspend users.

---

## 12. Pages & Routes

The minimum is **18 fully functional pages**. This plan has **33**, plus the 404 and error screens. No empty, duplicate or dummy pages.

### 🌐 Public (5)
| Route | Page |
|---|---|
| `/` | Landing |
| `/about` | About |
| `/services` | Features |
| `/pricing` | Credit packs and FAQ |
| `/contact` | Contact form |

### 🔐 Authentication (5)
| Route | Page |
|---|---|
| `/login` | Login with demo buttons |
| `/register` | Register as Candidate or Recruiter |
| `/verify-email` | Email verification |
| `/forgot-password` | Request reset |
| `/reset-password` | Set new password |

### 👤 Candidate (4)
| Route | Page |
|---|---|
| `/dashboard` | Invitations, active attempts, stats |
| `/dashboard/results/[attemptId]` | Result and feedback |
| `/dashboard/history` | Attempt history and notifications |
| `/dashboard/profile` | Profile, resume, security |

### 🏢 Recruiter (10)
| Route | Page |
|---|---|
| `/recruiter` | Overview and analytics |
| `/recruiter/assessments` | Assessment list |
| `/recruiter/assessments/new` | Creation wizard |
| `/recruiter/assessments/[id]` | Detail, invitations, ranked results |
| `/recruiter/problems` | Problem bank |
| `/recruiter/problems/new` | Create or edit problem (`?id=` to edit) |
| `/recruiter/evaluations` | Review queue |
| `/recruiter/evaluations/[attemptId]` | Evaluate attempt |
| `/recruiter/billing` | Credits, packs, payment history |
| `/recruiter/profile` | Company profile and security |

### 🛡️ Admin (5)
| Route | Page |
|---|---|
| `/admin` | Platform analytics |
| `/admin/manage` | Users and companies (CRUD + filters) |
| `/admin/assessments` | Moderation |
| `/admin/reports` | Audit logs and contact messages |
| `/admin/settings` | Credit packs and payments |

### ⏱️ Assessment (2) and 💳 Payment (2)
| Route | Page |
|---|---|
| `/invite/[token]` | Invitation and instructions |
| `/attempt/[attemptId]` | Timed test with editor |
| `/payment/success` | Confirms status from the API |
| `/payment/cancel` | Cancelled checkout |

### Shared
`not-found.tsx` (custom 404) · `error.tsx` and `global-error.tsx` (error boundaries)

---

## 13. Authentication & Security

### 🔑 JWT Flow
1. Django returns an **access token** (15 minutes) and **refresh token** (7 days, rotated and blacklisted after use).
2. Next.js route handlers store them in `httpOnly`, `Secure`, `SameSite=Lax` cookies. Never in `localStorage`.
3. `proxy.ts` verifies the token and redirects by role.
4. Token refresh is handled in one place, so parallel requests do not reuse an already rotated refresh token.
5. Sign tokens with **RS256**: Django keeps the private key, Next.js only needs the public key.

**Google login:** the frontend gets a Google ID token, Django verifies it and issues its own JWT. New users choose Candidate or Recruiter.

### 🛡️ Security Checklist
- Hashed passwords (Django with Argon2) and password validators.
- Invitation and reset tokens are random, expiring and stored hashed.
- DRF permission classes on every private endpoint, including ownership checks.
- CORS limited to the frontend origin; CSRF protection on BFF routes through origin checks.
- Security headers (HSTS, CSP, nosniff, frame protection) and `DEBUG=False`.
- Hidden test cases and correct answers are **never** sent to candidates.
- Candidate code is **never** executed on the Django server.
- Sanitize any user-written Markdown or HTML.
- Secrets only in environment variables.

### 🚦 Rate Limits (starting values)

| Scope | Limit |
|---|---|
| Anonymous / logged-in | 60 / 300 per minute |
| Login and password reset | 5 per minute per email and IP |
| Run code / submit code | 10 / 6 per minute |
| Invitations | 100 per day per company |
| Contact form | 3 per hour |

Since requests arrive through Vercel, the BFF forwards the real client IP with a shared secret header, and Django trusts it only when the secret matches.

---

## 14. Integrations

### 💳 Stripe (Mandatory, Test Mode)
- Hosted Checkout; the price is read from the database, never from the browser.
- The **signed webhook is the only proof of payment**. The success page only displays status.
- Handle completed, expired, failed and refunded events idempotently.
- A refund removes unused credits only; the balance never goes below zero.
- No cash on delivery, pay-later or manual "mark as paid".

### 📧 Resend

| Email | Trigger |
|---|---|
| Verify email, reset password | Account actions |
| Invitation and reminder | Recruiter invites; 24 hours before expiry |
| Submission confirmation | Attempt submitted |
| Result published | Recruiter publishes |
| Payment receipt | Verified payment |

Verify your own sending domain in Resend. The default `resend.dev` sender only delivers to your own account email.

### ☁️ Cloudinary
- Avatars, company logos, resumes (PDF) and images in problem statements.
- Django signs the upload; the browser uploads directly and shows **progress and preview**.
- Limits: images 2 MB, PDFs 5 MB; check type and size, and verify the returned asset on the server.
- Resumes are private and served through signed URLs.

### 🧪 Judge0 (Code Execution)
- Django sends code, input and limits to Judge0; Celery collects the verdict.
- Keep it behind a `CodeRunner` service interface so the provider can be swapped.
- Set CPU time, memory, output and source-size limits; disable network access for submitted code.
- The hosted free plan allows about **50 submissions per day**, and each test case uses one. For real use, self-host on a VPS or buy a plan.

---

## 15. Analytics & Reporting

| Role | Metrics | Recharts visuals |
|---|---|---|
| Candidate | Invitations, completed attempts, average score, pass rate | Score trend (line) |
| Recruiter | Active assessments, invite → start → submit funnel, average score, pass rate, hardest questions, credits used | Funnel (bar), score distribution (bar) |
| Admin | Users by role, companies, assessments, attempts, revenue, judge failures | Signups and revenue (line), roles (pie) |

Reports: per-candidate breakdown, ranked list per assessment, CSV export and assessment history.

---

## 16. Important Edge Cases

| Situation | Expected behaviour |
|---|---|
| Browser closes or internet drops | Timer continues; saved answers restore on return |
| Time ends while offline | Server auto-submits the last saved answers |
| Double click on Start or Submit | One attempt, one submission |
| Two tabs or devices | Latest session is active; the event is logged |
| Access token expires mid-test | Silent refresh, no lost answers |
| Judge0 down or quota reached | Submission stays queued, retries, then `JUDGE_ERROR`; recruiter can re-run, candidate is not penalized |
| Duplicate or out-of-order Stripe webhook | Processed once; status never moves backwards |
| Success page loads before webhook | Shows "Confirming payment" and polls |
| Two bulk invites use the last credits | Row lock allows only what the balance covers |
| Revoke while candidate is starting | Whichever locks first wins; the other gets `409` |
| Problem edited or deleted after publish | Snapshot keeps the assessment unchanged |
| Company suspended mid-test | Running attempts finish; new actions are blocked |
| Email sending fails | Retried; recruiter can resend |
| API is slow to wake up | Friendly waiting message and safe retry |

---

## 17. Code Quality & Testing

- Modular Django apps and feature-based frontend folders.
- Ruff and mypy (backend); ESLint and Prettier (frontend).
- **Backend tests:** permissions per role, credit transactions, webhook idempotency, timer expiry and scoring.
- **Frontend tests:** Vitest for logic, Playwright for login, invite → attempt → result and payment.
- CI with GitHub Actions: lint, type check, test and build.
- Separate frontend and backend repositories, each with at least **20 meaningful commits** (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`).
- Each repository has a `README.md` with setup steps and `.env.example`.

---

## 18. Deployment

| Part | Platform |
|---|---|
| Frontend | Vercel |
| Django API (Gunicorn) | Render Web Service |
| Database | Render PostgreSQL |
| Redis | Render Key Value |
| Celery worker and beat | Render Background Worker |

### ⚠️ Render Free Tier Limits
- Web services sleep when idle, so the first request is slow.
- The free PostgreSQL database **expires 30 days after creation**.
- Free Key Value is in memory only and loses data on restart.
- SMTP ports are blocked, so send email through Resend's HTTPS API (already the case here).
- Background workers have no free plan. For a demo only, run Celery beside Gunicorn in the web service; queued jobs and schedules pause while it sleeps.

For a real assessment session, use paid instances.

### 🔧 Environment Variables

**Backend**
```text
DJANGO_SECRET_KEY=          DEBUG=False               ALLOWED_HOSTS=
DATABASE_URL=               REDIS_URL=                FRONTEND_URL=
JWT_PRIVATE_KEY=            JWT_PUBLIC_KEY=           BFF_SHARED_SECRET=
GOOGLE_CLIENT_ID=           RESEND_API_KEY=           DEFAULT_FROM_EMAIL=
CLOUDINARY_URL=             STRIPE_SECRET_KEY=        STRIPE_WEBHOOK_SECRET=
JUDGE0_URL=                 JUDGE0_API_KEY=           DEMO_PASSWORD=
```

**Frontend**
```text
API_URL=                    JWT_PUBLIC_KEY=           BFF_SHARED_SECRET=
NEXT_PUBLIC_APP_URL=        NEXT_PUBLIC_GOOGLE_CLIENT_ID=
DEMO_ADMIN_EMAIL=           DEMO_RECRUITER_EMAIL=     DEMO_CANDIDATE_EMAIL=
DEMO_PASSWORD=
```

---

## 19. Definition of Done

- [ ] All three roles work end to end with strict permissions
- [ ] One-click demo login works for Admin, Recruiter and Candidate
- [ ] Email/password and Google login with JWT
- [ ] Create → invite → attempt → evaluate → report works on real data
- [ ] Coding answers run in the sandbox and score correctly
- [ ] Stripe test payment adds credits; cancel adds none
- [ ] Emails, uploads, Redis caching, rate limits and background jobs work
- [ ] Search, filter, sort and pagination are synced to the URL
- [ ] Every data page has loading, empty and error states
- [ ] Responsive on mobile, tablet and desktop
- [ ] Soft delete and audit logs are in place
- [ ] Swagger and Postman documentation are complete
- [ ] Demo data is seeded and demo credentials work
- [ ] Frontend and backend are live on Vercel and Render
