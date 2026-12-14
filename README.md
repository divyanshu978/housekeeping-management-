# StayOps Housekeeping

A lightweight housekeeping operations dashboard for hotel staff. StayOps groups rooms by status and provides room checkout, cleaning assignments, task tracking, and guest-request review through a web dashboard backed by a REST API.

> **Project status:** This repository is a development/demo application, not a production-ready hotel system. Read [Security and production readiness](#security-and-production-readiness) before using it with real guest or hotel data.

## Contents

- [Features](#features)
- [Technology stack](#technology-stack)
- [Architecture](#architecture)
- [Repository structure](#repository-structure)
- [Requirements](#requirements)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Housekeeping workflows](#housekeeping-workflows)
- [API reference](#api-reference)
- [Testing and quality checks](#testing-and-quality-checks)
- [Forking and contributing](#forking-and-contributing)
- [Operations and troubleshooting](#operations-and-troubleshooting)
- [Security and production readiness](#security-and-production-readiness)
- [License](#license)

## Features

- See occupied, dirty, and ready rooms in a responsive dashboard.
- Review guest details, pending tasks, assigned cleaners, and guest requests in a room detail panel.
- Check out an occupied guest; the room becomes dirty and a cleaning task is created.
- Assign an available cleaner to a room's pending cleaning task.
- Complete a task; completing a cleaning task marks the room ready.
- Add staff tasks and record guest messages from the room panel.
- Optionally use the Google Gemini API to extract guest requests, staff tasks, and notes.
- Preserve the original guest message for staff review when AI extraction is not configured, unavailable, invalid, or unclear.
- Start with ten sample rooms (101–110), three sample cleaners, and example cleaning assignments.

## Technology stack

| Area | Technology |
| --- | --- |
| Web application | Next.js 15, React 19, TypeScript |
| Styling | Tailwind CSS 3 and project-specific CSS |
| API | Python, FastAPI, Pydantic |
| Persistence | SQLAlchemy 2 and PostgreSQL 16 |
| PostgreSQL driver | Psycopg 3 |
| Local database service | Docker Compose |
| Backend tests | pytest, FastAPI TestClient, HTTPX |

Dependency versions are maintained in [`frontend/package.json`](frontend/package.json), [`frontend/package-lock.json`](frontend/package-lock.json), and [`backend/requirements.txt`](backend/requirements.txt).

## Architecture

```mermaid
flowchart LR
    Staff[Hotel staff browser]
    UI[Next.js dashboard]
    API[FastAPI REST API]
    Logic[Housekeeping service layer]
    DB[(PostgreSQL)]
    LLM[Optional Google Gemini API]

    Staff --> UI
    UI -->|HTTP JSON| API
    API --> Logic
    Logic --> DB
    Logic -. Guest request extraction .-> LLM
```

### Request and data flow

1. The browser fetches rooms and cleaners from the API; it does not use a separate hardcoded room dataset.
2. FastAPI validates request bodies with Pydantic and delegates room/task rules to `backend/app/service.py`.
3. SQLAlchemy persists rooms, cleaners, tasks, and guest requests in the database configured by `DATABASE_URL`.
4. The room detail response includes guest data, tasks, assigned cleaners, and extracted or review-needed guest requests.
5. Guest-request extraction is optional. When extraction fails, the original message is stored with `NEEDS_REVIEW`.

### Main data models

- **Room:** room number, current status, optional guest name, and guest count.
- **Cleaner:** staff member available for assignment.
- **Task:** room work item, type, status, optional cleaner, and timestamps.
- **GuestRequest:** original guest message, extracted request/task/note arrays, review status, and timestamp.

Rooms use `OCCUPIED`, `DIRTY`, or `READY` statuses. Tasks use `PENDING` or `COMPLETED`; cleaning tasks are represented by task type `CLEANING`, and other staff/request tasks use `GUEST_REQUEST`.

## Repository structure

```text
.
├── backend/
│   ├── app/
│   │   ├── database.py        # Engine, session factory, and DB dependency
│   │   ├── main.py            # FastAPI app, seed data, routes, CORS
│   │   ├── models.py          # SQLAlchemy entities and constraints
│   │   ├── schemas.py         # Pydantic request/response schemas
│   │   └── service.py         # Housekeeping and guest-request logic
│   ├── tests/
│   │   └── test_housekeeping.py
│   └── requirements.txt
├── frontend/
│   ├── app/
│   │   ├── globals.css        # Responsive monochrome design
│   │   ├── layout.tsx         # App shell and metadata
│   │   └── page.tsx           # Dashboard and room-detail interactions
│   ├── lib/api.ts             # Typed browser-side API client
│   ├── package.json
│   └── ...
├── docker-compose.yml         # Local PostgreSQL container
├── .env.example               # Environment variable template
├── .gitignore
├── run-backend.ps1            # Windows backend launcher
└── README.md
```

## Requirements

- Git
- Python 3.10 or later
- Node.js 18.18 or later and npm
- Docker Desktop with the Docker Compose plugin for the included PostgreSQL setup

PostgreSQL can also be hosted separately; configure its connection string with `DATABASE_URL`.

## Quick start

Run the backend and frontend in separate terminal windows. Commands below are shown for PowerShell on Windows; use the equivalent activation command for your shell if needed.

### 1. Get the code

```powershell
$githubUser = "your-username"
$forkName = "your-fork"
git clone "https://github.com/$githubUser/$forkName.git"
Set-Location $forkName
```

If you are working directly from the original repository, use its clone URL instead of the fork URL.

### 2. Configure environment variables

Create a local `.env` from the checked-in template:

```powershell
Copy-Item .env.example .env
```

The template uses local development credentials for the Compose database. Do not reuse these credentials outside local development.

### 3. Start the backend and PostgreSQL

The Windows convenience launcher starts the Compose database, creates a virtual environment, installs backend dependencies, and starts Uvicorn:

```powershell
.\run-backend.ps1
```

Or start each backend step manually:

```powershell
docker compose up -d db
Set-Location backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

The API listens at <http://localhost:8000>. FastAPI's interactive docs are at <http://localhost:8000/docs>, and the health endpoint is <http://localhost:8000/api/health>.

### 4. Start the frontend

In another terminal:

```powershell
Set-Location frontend
npm install
npm run dev
```

Open <http://localhost:3000>. The frontend contacts `NEXT_PUBLIC_API_URL`, which defaults to `http://localhost:8000`.

### 5. Confirm the application is running

```powershell
Invoke-RestMethod http://localhost:8000/api/health
```

Expected response:

```json
{"status":"ok"}
```

The dashboard should show rooms 101–110 after the API has initialized the database.

## Configuration

Set values in the root `.env` file. Environment variables explicitly set in the process take precedence over values loaded from the file.

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `DATABASE_URL` | No | `postgresql+psycopg://stayops:stayops@localhost:5432/stayops` | SQLAlchemy database URL. Standard `postgresql://` and `postgres://` URLs (such as Render's) are normalized to the installed Psycopg 3 driver. |
| `FRONTEND_ORIGINS` | No | `http://localhost:3000` | Comma-separated browser origins permitted by the API CORS middleware. |
| `NEXT_PUBLIC_API_URL` | No | `http://localhost:8000` | API base URL compiled into the Next.js browser bundle. Set before building the frontend. |
| `GEMINI_API_KEY` | No | Unset | Google AI Studio API key for guest-request extraction. |
| `GEMINI_MODEL` | No | `gemini-2.5-flash` | Gemini model used for extraction. |

`NEXT_PUBLIC_API_URL` is public browser configuration; it must not contain secrets. Never put API keys in `NEXT_PUBLIC_*` variables or commit them to Git.

Create a Gemini API key in [Google AI Studio](https://aistudio.google.com/app/apikey), then set `GEMINI_API_KEY` in the root `.env` file. When AI is not configured, the application still saves guest messages as `NEEDS_REVIEW`. When configured, the guest's original message is sent to the Gemini API. Review Google's privacy and data-retention terms before using real guest data.

## Housekeeping workflows

### Check out a guest

```text
OCCUPIED room -> guest checkout -> DIRTY room + one pending CLEANING task
```

Only occupied rooms can be checked out. The guest name is cleared. Duplicate pending cleaning tasks are prevented both by application logic and a database uniqueness constraint.

### Assign a cleaner and finish cleaning

```text
DIRTY room + pending CLEANING task
    -> assign cleaner
    -> complete cleaning task
    -> READY room
```

Cleaner assignment is allowed only for a dirty room with a pending cleaning task. Completing a cleaning task changes the room to ready. Completing other pending tasks does not change room status.

### Process a guest request

```text
Guest message -> save original -> optional extraction -> create extracted tasks
                                  \-> NEEDS_REVIEW if extraction cannot be trusted
```

Staff can view the original message, extracted items, and review status in the room panel. A request marked `NEEDS_REVIEW` can be marked reviewed by staff.

## API reference

All routes are prefixed with `/api`. Interactive request/response documentation is available at `/docs`.

| Method | Route | Description |
| --- | --- | --- |
| `GET` | `/health` | Health check. |
| `GET` | `/rooms` | List rooms with tasks and guest requests. |
| `GET` | `/rooms/{number}` | Get one room and its details. |
| `GET` | `/cleaners` | List cleaners. |
| `POST` | `/rooms/{number}/checkout` | Check out the guest and create a cleaning task. No request body. |
| `POST` | `/rooms/{number}/assign-cleaner` | Assign a cleaner to the pending cleaning task. |
| `POST` | `/rooms/{number}/tasks` | Create a staff task. |
| `POST` | `/rooms/{number}/tasks/{task_id}/complete` | Complete a pending task. |
| `POST` | `/rooms/{number}/guest-requests` | Save a guest request and attempt AI extraction. |
| `POST` | `/rooms/{number}/guest-requests/{request_id}/review` | Mark a review-needed request as reviewed. |

### Example requests

Assign cleaner ID `1` to dirty room `102`:

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri http://localhost:8000/api/rooms/102/assign-cleaner `
  -ContentType 'application/json' `
  -Body '{"cleaner_id":1}'
```

Create a task:

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri http://localhost:8000/api/rooms/103/tasks `
  -ContentType 'application/json' `
  -Body '{"title":"Deliver extra towels"}'
```

Submit a guest request:

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri http://localhost:8000/api/rooms/103/guest-requests `
  -ContentType 'application/json' `
  -Body '{"message":"Please send extra towels and skip room cleaning today."}'
```

### Error behavior

- `404 Not Found`: referenced room, task, or cleaner does not exist.
- `409 Conflict`: business rule or room/task state does not permit the requested change.
- `422 Unprocessable Entity`: request body failed Pydantic validation.

Errors include a `detail` message. The frontend displays API errors to staff.

## Database and sample data

On application startup, `Base.metadata.create_all()` creates missing tables. The API seeds ten sample rooms, three cleaners, and sample cleaning tasks only when the rooms table is empty. Restarting the API does not reseed or reset existing room data.

The Compose service stores PostgreSQL data in the named `stayops-postgres` volume. Stopping containers does not remove that volume. **The following command permanently deletes the local database volume and its data:**

```powershell
docker compose down -v
```

This project currently uses SQLAlchemy metadata creation, not Alembic migrations. Back up the database before making schema changes.

## Testing and quality checks

### Backend tests

From the project root:

```powershell
Set-Location backend
python -m pip install -r requirements.txt
python -m pytest -q
```

The current tests use an isolated in-memory SQLite database and cover checkout, duplicate checkout prevention, cleaning completion, cleaner assignment, and preserving requests when AI is unavailable.

### Frontend type check and production build

```powershell
Set-Location frontend
npm ci
npm run lint
npm run build
```

`npm run lint` currently runs the TypeScript compiler in no-emit mode. A separate ESLint configuration is not included.

## Forking and contributing

### Fork with GitHub

1. Sign in to GitHub and open the repository page.
2. Select **Fork**, choose your account or organization, and create the fork.
3. Clone your fork, replacing the placeholders:

   ```powershell
   $githubUser = "your-username"
   $forkName = "your-fork"
   git clone "https://github.com/$githubUser/$forkName.git"
   Set-Location $forkName
   ```

4. Add the source repository as `upstream` if you want to sync future changes:

   ```powershell
   git remote add upstream https://github.com/divyanshu978/housekeeping-management-.git
   git remote -v
   ```

5. Create a feature branch, make a focused change, run the relevant checks, then push:

   ```powershell
   git switch -c feature/describe-your-change
   git add <files-for-this-change>
   git commit -m "Describe the change"
   git push -u origin feature/describe-your-change
   ```

6. Open a pull request from your branch to the source repository.

Before contributing, check open issues and existing changes. Keep commits focused, include tests for changed backend behavior, and never commit `.env`, credentials, local database files, virtual environments, or dependency/build output.

## Operations and troubleshooting

### Docker is not running

Start Docker Desktop, wait until its engine is ready, then retry:

```powershell
docker compose up -d db
```

If Docker is unavailable, you can point `DATABASE_URL` at a separately installed PostgreSQL instance. The backend can also run locally against SQLite by setting a SQLite URL, for example:

```powershell
$env:DATABASE_URL = 'sqlite:///stayops-local.db'
Set-Location backend
python -m uvicorn app.main:app --reload
```

SQLite is useful for local development and tests; PostgreSQL is the configured application database.

### Frontend cannot reach the API

- Confirm the backend responds at `http://localhost:8000/api/health`.
- Set `NEXT_PUBLIC_API_URL` to the reachable API base URL and restart/rebuild the frontend after changing it.
- If accessing the frontend from another origin, add that exact origin to `FRONTEND_ORIGINS` and restart the API.
- Ensure firewall, proxy, and container port settings allow the browser to reach the API.

### Database connection fails

- Check `DATABASE_URL` spelling, host, port, database name, user, and password.
- Confirm PostgreSQL is ready: `docker compose ps`.
- Inspect PostgreSQL logs: `docker compose logs db`.

### Port already in use

Stop the existing process using port `8000` or `3000`, or configure the server to use an available port. If you change the frontend port, update `FRONTEND_ORIGINS`.

## Security and production readiness

This repository is intentionally minimal. Do **not** expose it publicly or use it for real hotel operations without completing at least the following:

- Add authentication, authorization, staff roles, and audit logging.
- Replace development database credentials; provision secrets through a secure secrets manager.
- Use TLS, restrict network exposure, set production CORS origins, and add rate limiting and request-size limits.
- Add Alembic migrations, database backup/restore procedures, retention policy, and operational monitoring.
- Review privacy, consent, data-retention, and provider requirements before sending guest text to an external AI service.
- Add production deployment configuration, health/readiness checks, structured logs, and incident procedures.
- Review dependencies and run security checks as part of CI.
- Revisit seed behavior and sample guest data before deploying to a real environment.

There is currently no authentication, authorization, booking-event handling, production migration setup, deployment configuration, or guaranteed production data protection. Treat seeded guest names and all local database credentials as development-only.

## License

No license file is currently included. Unless a license is added, the project should not be assumed to grant permissions for redistribution or reuse.
