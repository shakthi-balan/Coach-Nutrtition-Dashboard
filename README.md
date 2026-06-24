# Nutrition App

A two-sided nutrition coaching app. Staff (admin + junior coach) log in to manage
clients and generate AI nutrition plans; clients are data records in Phase 0.

This repo is built in **milestones** — each one is a complete, runnable app you can
test by hand before moving on. See `PRD_Phase0.md` for the full plan.

## Current milestone: M0 — runnable skeleton

A FastAPI backend with a `/health` check and a React frontend that displays the
live API connection status. No domain features yet — this proves the stack runs
end to end.

## Quick start

Two terminals.

**Terminal 1 — backend:**
```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload      # http://127.0.0.1:8000
```

**Terminal 2 — frontend:**
```bash
cd frontend
npm install
cp .env.example .env
npm run dev                         # http://localhost:5173
```

Open the frontend URL → you should see **“API connected”** and the `/health` JSON.

## Run the tests

```bash
cd backend && pytest
```

## Milestone map

| Milestone | What you can do after it | Status |
|---|---|---|
| **M0** | Run both apps; see API connected | ✅ this build |
| M1 | Log in as admin / junior coach | ⬜ next |
| M2 | Import clients from CSV; scoped client lists | ⬜ |
| M3 | Generate & persist nutrition plans server-side | ⬜ |
| M4 | One-command Docker + Postgres (optional) | ⬜ |

## Stack

- Backend: FastAPI, async SQLAlchemy 2.0, SQLite (dev) / Postgres (prod)
- Auth (M1): fastapi-users with JWT + a custom role column
- Frontend: React + Vite
- AI (M3): Anthropic API, server-side, with a deterministic Python macro engine



# Backend
  cd nutrition-app/backend && uvicorn app.main:app --reload --port 8000

# Frontend (separate terminal)
cd nutrition-app/frontend && npm run dev

Open http://localhost:5173 and log in with:
  - admin@nutrition.app / admin123
  - coach@nutrition.app / coach123