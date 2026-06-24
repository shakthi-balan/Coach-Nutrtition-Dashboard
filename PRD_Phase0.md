# PRD — Phase 0: Multi-User Nutrition App Foundation

**Status:** Draft for build approval
**Owner:** Shak
**Scope:** Turn the single-file React CSV prototype into a server-backed web app with Admin / Junior Coach / Client roles, a real database, and plan generation moved server-side.
**Phase 0 done = a working, manually testable app where all three roles log in and the core "generate + persist a plan" loop runs end to end.**

---

## 1. Context

Today the planner is one React component that:
- reads an onboarding CSV in the browser,
- lets you pick a client and edit a calorie target,
- calls the Claude API **from the browser** to generate a Week 1 plan,
- shows/exports the result.

Two things make that a prototype rather than an app: the data lives in a CSV that vanishes on refresh, and the API key would ship to the client. Phase 0 fixes both — a database holds clients and plans, and the Claude call moves behind FastAPI. The existing component is reused almost verbatim as the coach's "generate plan" screen.

Phase 0 deliberately stops before plan history analytics (Phase 1) and dashboards (Phase 2), but the schema is laid so those drop in without rework.

---

## 2. Goals & non-goals

**Goals**
- Persistent Postgres-ready database (SQLite in dev).
- JWT login for three roles: Admin, Junior Coach, Client.
- Row-level access scoping enforced in one place, not sprinkled per-endpoint.
- CSV import becomes a one-time load into `client_profiles`.
- Claude call runs server-side; a deterministic Python engine owns the macro math, the LLM only composes meals.
- Every plan is saved as a row (history is automatic from here on).

**Non-goals (deferred to later phases)**
- Weekly progress check-ins and the adaptive re-planning engine (Phase 1).
- Analytics dashboard, charts, derived metrics tables (Phase 2).
- Billing, notifications, WhatsApp/Telegram integration, file/photo uploads.
- Production deployment hardening (covered as an optional milestone, not required for Phase 0).

---

## 3. Roles & permissions

| Capability | Admin | Junior Coach |
|---|:---:|:---:|
| Log in / view own profile | ✅ | ✅ |
| Create/manage staff accounts | ✅ | ❌ |
| Import onboarding CSV | ✅ | ❌ |
| Assign clients to coaches | ✅ | ❌ |
| View **all** clients | ✅ | ❌ |
| View **assigned** clients only | — | ✅ |
| Generate / regenerate a plan | ✅ | ✅ (assigned only) |
| View a client's plans | ✅ | ✅ (assigned only) |

Clients are **data records, not accounts** in Phase 0 — they don't log in. The scoping rule is one dependency returning the client IDs the caller may touch (all clients for admin / assigned clients for a junior coach). Every client-data query filters through it, so new endpoints inherit access control for free.

---

## 4. Tech stack (locked)

- **Backend:** FastAPI, SQLAlchemy 2.0 (async), Pydantic v2, Uvicorn. Alembic from M1 (M0 uses `create_all`).
- **Auth:** `fastapi-users` (JWT backend) for staff accounts, with a custom `role` column (admin / junior) and a `require_role` dependency layered on top.
- **DB:** SQLite in dev via `aiosqlite`; Postgres-ready via `asyncpg` (config-only swap). UUID primary keys throughout.
- **Identity split:** Staff (admin, junior coach) are `fastapi-users` rows in `users`. Clients are data-only rows in a separate `clients` table — no login in Phase 0. A nullable `clients.user_id` link is added later when client self-serve lands.
- **AI:** Anthropic Python SDK, server-side. Deterministic macro engine in plain Python.
- **Frontend:** React + Vite, React Router, a small fetch wrapper, an auth context.
- **Tests:** `pytest` + `httpx` async test client. Anthropic API is **mocked** in tests so they're fast and deterministic.

---

## 5. Repository structure (target by end of Phase 0)

```
nutrition-app/
├── README.md                  # run both apps + per-milestone test index
├── backend/
│   ├── README.md              # setup, run, manual test script
│   ├── requirements.txt
│   ├── .env.example
│   ├── alembic/               # migrations
│   ├── app/
│   │   ├── main.py            # FastAPI app + router registration
│   │   ├── config.py         # pydantic-settings, reads .env
│   │   ├── database.py       # engine, session, Base
│   │   ├── core/
│   │   │   ├── security.py    # hashing, JWT encode/decode
│   │   │   └── deps.py        # get_current_user, require_role, client_scope
│   │   ├── models/           # SQLAlchemy models
│   │   ├── schemas/          # Pydantic request/response
│   │   ├── routers/          # auth, users, clients, plans
│   │   ├── services/
│   │   │   ├── macro_engine.py  # deterministic macro math
│   │   │   ├── llm.py           # Anthropic call wrapper
│   │   │   └── csv_import.py    # CSV → client_profiles
│   │   └── seed.py           # seed admin/coach/client + sample clients
│   └── tests/                # pytest, one file per concern
└── frontend/
    ├── README.md
    ├── package.json
    └── src/
        ├── api/client.js     # fetch wrapper, attaches token
        ├── context/AuthContext.jsx
        ├── pages/            # Login, Home, ClientList, ClientDetail, PlanView
        ├── components/       # reused NutritionPlanner + shared UI
        └── App.jsx           # router + role-aware routes
```

---

## 6. Milestones

Each milestone is a **complete app you can run and click through**. Each ships with: inline-commented code, an updated README section with a copy-paste manual test script, and pytest files. A milestone is "done" only when its acceptance checklist passes manually **and** its tests are green.

### M0 — Runnable skeleton

**Objective:** Both apps start, talk to each other, and the DB connects. Nothing domain-specific yet.

**Scope**
- FastAPI app with `GET /health` returning `{status, db: "ok"}`.
- `config.py` reading `.env`; `database.py` with SQLite engine + session; `Base` declared.
- Alembic initialised; first empty migration applied.
- Minimal React app that calls `/health` on load and shows "API connected" / error.

**Deliverables:** `backend/` skeleton, `frontend/` skeleton, root + backend READMEs, `tests/test_health.py`.

**Manual test:** start backend (`uvicorn`), start frontend (`npm run dev`), open the page → see "API connected." Stop the backend → see the error state.

**Acceptance**
- [ ] `GET /health` returns 200 with db ok.
- [ ] Frontend shows live connection status.
- [ ] `pytest` passes (health test).
- [ ] README "Run" steps work from a clean clone.

---

### M1 — Auth & roles (staff)

**Objective:** Admin and Junior Coach can log in and land on a role-aware home page. (Clients don't log in — they're data records.)

**Scope**
- `fastapi-users` wired with the JWT auth backend; `User` model extended with `role` (admin / junior) and `name`. Alembic introduced here with the first real migration (`users`).
- Login endpoint (from fastapi-users) → JWT; `GET /me` → current user.
- `deps.py`: `current_active_user` (from the library) + a custom `require_role` dependency.
- `seed.py` creates one admin and one junior coach.
- Frontend: Login page, auth context storing the token, a Home page that renders different content for admin vs coach, logout.

**Deliverables:** auth router, security/deps modules, seed script, Login + Home pages, README section, `tests/test_auth.py`.

**Manual test:** log in as each of the three seeded users → each sees their role's home text. Try a protected route with no token → rejected. Log out → back to login.

**Acceptance**
- [ ] Login succeeds with seeded creds, fails with bad creds (401).
- [ ] `GET /me` returns the right user; rejects missing/invalid token (401).
- [ ] `require_role` blocks wrong-role access (403).
- [ ] Frontend persists session across refresh and logs out cleanly.
- [ ] `pytest` green: login ok/fail, protected route, role gate.

---

### M2 — Clients & CSV import

**Objective:** Real client data in the DB, visible per the access rules.

**Scope**
- `clients` table (id, first_name, last_name, email, height_cm, weight_kg, diet_type, meals_per_day, goal, medical_condition, `intake` JSON, created_at) + `coach_assignments` (coach_id → users.id, client_id → clients.id).
- `client_scope` dependency (all for admin / assigned for junior coach).
- Endpoints: `POST /clients/import` (admin, CSV upload), `GET /clients` (scoped list), `GET /clients/{id}` (scoped detail), `POST /clients/{id}/assign` (admin).
- Frontend: searchable client list (the prototype's dropdown, now API-backed), client detail showing the Height / Weight / Medical Condition cards.

**Deliverables:** client models/schemas/router, `csv_import.py`, scope dependency, list + detail pages, sample CSV in repo, README section, `tests/test_clients.py`, `tests/test_scope.py`.

**Manual test:** as admin, import the sample CSV → clients appear; assign two to the coach. Log in as that coach → see only those two. As a client → see only self. As coach, try to open an unassigned client by ID → 403.

**Acceptance**
- [ ] CSV import parses sample file and upserts profiles.
- [ ] Admin sees all; coach sees only assigned; client sees only self.
- [ ] Direct-ID access to an out-of-scope client returns 403.
- [ ] Client detail shows Height / Weight / Medical Condition correctly.
- [ ] `pytest` green: import parsing, scope filtering for each role.

---

### M3 — Server-side plan generation & persistence (core loop)

**Objective:** Generate a plan via the backend, save it, and see history grow.

**Scope**
- `nutrition_plans` table (id, client_id, created_by, week_no, cal_target, protein_g, carb_g, fat_g, plan_text, `input_snapshot` JSON, model_used, status, created_at).
- `macro_engine.py`: deterministic targets from weight/goal/calorie override (pure function, unit-tested).
- `llm.py`: builds the prompt, calls Claude, returns plan text (mockable).
- `POST /clients/{id}/generate-plan` (scoped to admin/assigned coach) → computes targets, calls LLM, stores a **new** plan row, returns it.
- `GET /clients/{id}/plans` (scoped) and `GET /plans/{id}`.
- Frontend: the existing NutritionPlanner wired to the backend (editable calorie field intact), plan display, and a plan history list.

**Deliverables:** plan model/schema/router, macro_engine, llm wrapper, wired NutritionPlanner + history view, README section, `tests/test_macro_engine.py`, `tests/test_plans.py`.

**Manual test:** as coach, open an assigned client → generate a plan → it appears and persists after refresh → generate again → two versions in history. Log in as that client → see the plans, no generate button. As coach, attempt generation for an unassigned client → 403.

**Acceptance**
- [ ] Macro engine is deterministic (same inputs → same macros), unit-tested.
- [ ] Generate endpoint stores a row with a populated `input_snapshot`; Anthropic is mocked in tests.
- [ ] Each generation creates a new plan (no overwrite); history lists all.
- [ ] Scope enforced on both generate and list.
- [ ] `pytest` green across engine + plans + scope.

---

### M4 — (Optional) Containerise & Postgres swap

**Objective:** One-command run and a real Postgres, without changing app code.

**Scope:** `docker-compose.yml` (backend, frontend, postgres), switch the DB URL via env, run migrations on start. Pure infrastructure — no behaviour change.

**Acceptance**
- [ ] `docker compose up` runs all three; app behaves identically to M3.
- [ ] Same migrations apply cleanly to Postgres.

---

## 7. Cross-cutting requirements

**Testing strategy.** Backend unit + integration tests with pytest and the FastAPI test client; Anthropic is always mocked. Each milestone's README includes a manual test script (the click-through above) so you can verify by hand independent of the suite. Frontend stays manually tested in Phase 0 (component tests deferred).

**Security notes.** Passwords hashed with bcrypt, never stored or logged in plaintext. JWT secret from `.env` only. The Anthropic key lives server-side in `.env`, never reaches the browser. Every client-data query passes through the scope dependency.

**Config.** All secrets in `.env` (a committed `.env.example` documents them). No secrets in code or in the repo.

**Code quality.** Inline comments explain *why*, not *what*, at each non-obvious step (scope logic, JWT handling, macro math, the LLM/engine split). Each module starts with a one-line purpose comment.

---

## 8. Decisions (locked)

1. **Client login in Phase 0** — No. Clients are data-only records in a `clients` table; staff log in, clients don't. Client self-serve deferred to a later phase (add `clients.user_id`).
2. **Auth implementation** — `fastapi-users` with a JWT backend, plus a custom `role` column and `require_role`.
3. **Dev database** — SQLite (`aiosqlite`) in dev, Postgres-ready (`asyncpg`) via config-only swap.
4. **Anthropic in tests** — mocked.
5. **Frontend** — full shell with router + per-role pages.
6. **Repo** — single mono-repo with `backend/` and `frontend/`.

---

## 9. Out of scope → future phases

- **Phase 1:** `progress_logs`, `plan_meals`, the adaptive weekly re-planning engine, plan-to-plan linkage.
- **Phase 2:** `client_week_metrics` derived schema, per-client and roster dashboards, charts.
