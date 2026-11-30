# EduZen

[![CI](https://github.com/mantra1424/eduzen-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/mantra1424/eduzen-platform/actions/workflows/ci.yml)

A learning platform for colleges and companies: groups (classrooms or teams),
attendance, and an admin dashboard. Each organisation's data is kept fully separate.

Planned, not built yet: assessments, and an AI assistant that answers questions from uploaded documents.

> Work in progress. Rebuilt from a hackathon prototype.

**Live demo:** https://eduzen-platform.vercel.app (one-click logins for every role).
**[See how admins, teachers and students use it →](docs/WALKTHROUGH.md)**

![A student's attendance with the below-75% warning](docs/screenshots/09-student-my-attendance.png)

## Features so far

- Organisation signup (college or company) that creates the first admin
- Login with argon2-hashed passwords and JWT tokens; logout; expired sessions send users back to login
- Login lockout: 5 wrong passwords for an email lock it for 15 minutes (unknown emails too, so it never reveals who has an account)
- Change password: asks for the current one, limits guesses, and ends every older login on every device
- Signup limit: at most 20 new organisations per 24 hours, so nobody can fill the database
- Strict Content-Security-Policy and security headers on the website
- Admin dashboard: overall and weekly attendance, students below 75% across all classes, per-class comparison
- Admin user management and groups (classrooms/teams) with role-based permissions
- Every query is limited to the caller's organisation

## Tech stack

- **Backend:** FastAPI, SQLModel, PostgreSQL, Alembic, pytest
- **Frontend:** React, TypeScript, Vite, React Router, TanStack Query, Vitest
- **Tooling:** Docker Compose, uv, Ruff, GitHub Actions

## Running locally

Requirements: [Docker](https://www.docker.com/), [uv](https://docs.astral.sh/uv/), Python 3.12+.

```bash
cp .env.example .env          # then change the passwords in .env
docker compose up -d --wait   # starts Postgres on port 5433
cd backend
uv sync
uv run uvicorn app.main:app --reload
```

Postgres is version 18, the same as production. If you set this up when it was 16, the old data is
still in the `eduzen_pgdata` Docker volume; run `uv run alembic upgrade head` on the new database.

Check it's running: <http://localhost:8000/health> should return `{"status": "ok", "database": "ok"}`.
API docs: <http://localhost:8000/docs>.

### Frontend

Requirements: Node.js 24 (see `frontend/.nvmrc`). Start the backend first, then:

```bash
cd frontend
npm install
npm run dev                   # http://localhost:5173, forwards /api to the backend
```

If port 8000 is already taken, run the backend on another port and tell the frontend where it is:

```bash
uv run uvicorn app.main:app --reload --port 8001                 # in backend/
API_PROXY_TARGET=http://localhost:8001 npm run dev               # in frontend/
```

## Deployment

Free hosting: **Vercel** (frontend), **Render** (backend, from `backend/Dockerfile`) and **Neon** (Postgres).
The frontend forwards `/api/*` to the backend (`frontend/vercel.json`), so the browser sees one
site and no CORS setup is needed.

| Where | Setting | Value |
|---|---|---|
| Render | `DATABASE_URL` | Neon connection string (`postgres://…?sslmode=require` works as given) |
| Render | `JWT_SECRET` | a new random secret: `openssl rand -hex 32` |
| Render | `DEMO_MODE` | `true` to create the demo organisations on first start |
| Render | Health check path | `/ping` (not `/health`, which would keep Neon awake) |
| Render | `MAX_SIGNUPS_PER_DAY` | optional; 20 if not set, 0 turns signup off |
| Vercel | Root directory | `frontend` |
| GitHub Actions secret | `DEMO_DATABASE_URL` | same Neon connection string, for the nightly demo reset |

One-click demo logins are switched on for production builds by `frontend/.env.production`
(`VITE_DEMO_MODE=true`), so there's no Vercel setting for them.

On every start the container runs `alembic upgrade head`, then (with `DEMO_MODE=true`)
`python -m app.demo ensure`, then serves on `$PORT`. The **Reset demo data** workflow recreates
the two demo organisations every night. It's scheduled for 03:00 IST, but GitHub can start it hours
late. It never touches other organisations.

The free Render plan pauses the backend when idle. The login page starts waking it as soon as it
opens, and the app explains the wait if it takes more than a few seconds.

### Uptime monitor

Point it at `https://eduzen-platform.vercel.app/api/ping`, which checks Vercel and the backend.
`/health` also queries the database, so frequent checks of it stop Neon's free plan from sleeping
and use up its compute allowance. Render's own health check needs `/ping` for the same reason.

## Tests

```bash
cd backend
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

```bash
cd frontend
npm run typecheck && npm run lint && npm run format:check && npm test
```
