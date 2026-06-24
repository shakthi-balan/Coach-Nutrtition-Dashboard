# Backend — Nutrition App

FastAPI + async SQLAlchemy. SQLite in dev, Postgres-ready.

## Milestone status

- **M0 (this build):** runnable skeleton — `/health` endpoint with a DB connectivity check.
- M1: auth & roles (fastapi-users), M2: clients + CSV import, M3: server-side plan generation.

## Setup

```bash
cd backend
python -m venv .venv && source .venv/bin/activate    # optional but recommended
pip install -r requirements.txt
cp .env.example .env
```

## Run

```bash
uvicorn app.main:app --reload
```

API is now at `http://127.0.0.1:8000`. A `dev.db` SQLite file is created automatically.

## Test

```bash
pytest
```

### Manual test script (M0)

1. Start the server: `uvicorn app.main:app --reload`.
2. In another terminal:
   ```bash
   curl http://127.0.0.1:8000/health
   ```
   Expected:
   ```json
   {"status": "ok", "app": "Nutrition App API", "db": "ok"}
   ```
3. Open the interactive docs at `http://127.0.0.1:8000/docs` and call `/health` from there.

## Project layout

```
app/
  config.py      # typed settings from .env
  database.py    # async engine, session, Base, init_db
  main.py        # FastAPI app + /health
  core/          # security & deps        (populated in M1)
  models/        # ORM models             (populated in M1/M2)
tests/
  conftest.py    # async test client fixture
  test_health.py # M0 acceptance test
```
