# AutoValor AI

**Inteligencia para comprar y vender mejor.** Market intelligence for used cars in Chile, designed to expand across Latin America.

> All market data in this repository is **synthetic demonstration data**. No real listings, prices, sellers or vehicle histories are included.

## Deliverables map

| # | Deliverable | Where |
|---|---|---|
| 1 | Executive product overview (+ feasibility verdict) | `docs/01-feasibility-and-executive-overview.md` |
| 2 | Product requirements document | `docs/02-prd.md` |
| 3 | System architecture diagram | `docs/03-architecture.md` §3.2–3.3 |
| 4 | Database ERD | `docs/04-data-model.md` §4.1 |
| 5 | Database schema & SQL migrations | `db/migrations/0001_core.sql`, `0002_analytics_accounts.sql`, `db/seeds/` (tested on PostgreSQL 16) |
| 6 | Data ingestion architecture | `docs/03-architecture.md` §3.4 |
| 7 | Valuation algorithm specification | `docs/05-valuation-and-scoring.md` §5.1–5.4 + `backend/app/valuation/statistical.py` |
| 8 | Opportunity scoring methodology | `docs/05-valuation-and-scoring.md` §5.5–5.7 + `backend/app/valuation/scoring.py` |
| 9 | API endpoint documentation | `docs/06-api.md` |
| 10 | High-fidelity UX/UI designs | `docs/07-ux-design.md` + prototype |
| 11 | Interactive frontend prototype | `prototype/index.html` (+ `data.js`) |
| 12 | Repository & folder structure | `docs/03-architecture.md` §3.5 |
| 13 | Security & privacy architecture | `docs/08-security-privacy.md` |
| 14 | Development roadmap | `docs/09-roadmap-hours-budget-costs.md` §9.1 |
| 15 | Hours by module | §9.2 |
| 16 | Budget at USD 20/h | §9.3 |
| 17 | Infrastructure & AI operating costs | §9.4 |
| 18 | Data licensing & integration feasibility | `docs/10-data-licensing-feasibility.md` |
| 19 | Testing & validation strategy | `docs/11-testing-and-launch.md` §11.1–11.2 |
| 20 | Commercial launch strategy | `docs/11-testing-and-launch.md` §11.3 |
| — | Phase 1 implementation status | `docs/12-implementation-status.md` |

## Backend (Phase 1)

```bash
python3 -m venv .venv && .venv/bin/pip install -r backend/requirements-dev.txt
export AV_DATABASE_URL=postgresql://user@localhost:5432/autovalor   # empty database
cd backend
../.venv/bin/python -m app.cli migrate          # schema + seeds
../.venv/bin/python -m app.cli ingest-all       # day 0 on the three synthetic sources
../.venv/bin/python -m app.cli days 2           # simulate 2 more days (price cuts, removals, new cars)
../.venv/bin/python -m app.cli dealer-csv stock.csv org:<uuid>   # dealer inventory upload
../.venv/bin/uvicorn app.main:app --reload      # API docs at http://localhost:8000/v1/docs
AV_TEST_PG=postgresql://user@localhost:5432/postgres ../.venv/bin/python -m pytest   # 31 tests
```

## Web app (Phase 1)

```bash
cd frontend && npm ci
AV_API_URL=http://localhost:8000 AV_ADMIN_TOKEN=<same as the API> npm run dev   # http://localhost:3000
npm run typecheck && npm run build                                               # what CI runs
```

### Deploy the web app on Vercel (demo mode, no backend needed)

In Vercel: **Add New → Project → import this repository → Root Directory: `frontend`** → Deploy. No environment variables are needed.
Without `AV_API_URL`, the app runs in **demo mode** (`frontend/lib/demo.ts`): it serves `frontend/demo/snapshot.json`, a snapshot of the real API over the synthetic market,
and the valuation form uses the engine's own answers pre-computed for Región Metropolitana, no version and km rounded to 10.000 (the page says so).
Refresh the snapshot with `python -I backend/scripts/export_demo_snapshot.py http://localhost:8000 <admin-token>` against a running API.
To use a live backend instead, set `AV_API_URL` (and `AV_ADMIN_TOKEN`) in the Vercel project; force demo mode anywhere with `AV_DEMO=1`.

### Deploy the API on Vercel (live backend, free tiers)

The repository root is a second Vercel project: `vercel.json` + `api/index.py` run the FastAPI app as a Python function.

1. Vercel → **Add New → Project** → import this repository again, name it `autovalor-api`, **leave Root Directory as `./`** → Deploy.
2. In that project: **Storage → Create Database → Neon (Postgres)** → connect it to the project (this adds `DATABASE_URL`) → **Deployments → Redeploy**.
   The first request migrates the empty database and loads the synthetic market (about 5–10 s, once).
3. Optional: add `AV_ADMIN_TOKEN` (a long random value) to enable `/v1/admin/*`, and `CRON_SECRET` to let the daily cron simulate one more market day.
4. In the web project: **Settings → Environment Variables** → `AV_API_URL = https://<api-project>.vercel.app` (and the same `AV_ADMIN_TOKEN`) → Redeploy. The web app leaves demo mode and reads the live API.

Or the whole stack (Postgres, Redis, API, Celery worker and beat, web): `docker compose -f infra/docker-compose.yml up --build`.
Status and next steps: `docs/12-implementation-status.md`.

## Run what's here

```bash
# Valuation + scoring engine tests (incl. a backtest on the synthetic market)
python3 -m pytest -q backend/tests

# Regenerate the synthetic market and the prototype's data file
python3 -I backend/scripts/generate_synthetic.py        # → prototype/data.js

# Apply the schema to a local PostgreSQL 16
psql -v ON_ERROR_STOP=1 -f db/migrations/0001_core.sql \
     -f db/migrations/0002_analytics_accounts.sql -f db/seeds/0001_reference.sql \
     -f db/seeds/0002_catalogue_cl.sql

# Open the prototype
open prototype/index.html          # or serve the folder with any static server
```

The valuation engine itself is dependency-free Python 3.11+.
