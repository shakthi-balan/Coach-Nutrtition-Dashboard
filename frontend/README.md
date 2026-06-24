# Frontend — Nutrition App

React + Vite.

## Milestone status

- **M0 (this build):** single screen that calls `/health` and shows the API connection status.
- M1+ replace this with a router, a login page, and per-role pages.

## Setup & run

```bash
cd frontend
npm install
cp .env.example .env          # points at http://127.0.0.1:8000 by default
npm run dev
```

Open the URL Vite prints (default `http://localhost:5173`).

## Manual test (M0)

1. Start the **backend** first (`uvicorn app.main:app --reload` in `../backend`).
2. Run `npm run dev` and open the page.
3. You should see a green dot and **“API connected”**, plus the raw `/health` JSON.
4. Stop the backend and refresh — the dot turns red with **“API unreachable.”**

## Layout

```
src/
  api/client.js      # fetch wrapper (single source for the API base URL)
  App.jsx            # M0 connection-status screen
  main.jsx           # React entry
  context/           # auth context        (M1)
  pages/             # Login, Home, etc.    (M1+)
  components/        # reused NutritionPlanner (M3)
```
