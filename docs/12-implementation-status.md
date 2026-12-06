# 12. Implementation status (Phase 1: backend and web app)

Everything in this section runs. The backend is covered by tests (`backend/tests`: 14 engine tests + 17 integration tests against a real PostgreSQL 16 database); the web app was checked in a browser at 1280 px and 390 px.

## Built

| Pipeline step (docs/03 §3.4) | Module | Notes |
|---|---|---|
| 1 Retrieve listings | `ingestion/runner.py`, `connectors/demo_synthetic.py`, `connectors/dealer_csv.py` | Legal gate (unapproved sources refused, enforced in DB too), incremental cursors, raw payload archive, content-hash skip of unchanged ads |
| 2 Extract & normalise | `normalization/rules.py`, `catalogue/matcher.py` | Spanish value maps (bencina, automática, 4x4…), make/model aliases, fuzzy version matching with score |
| 3 Validate | `normalization/rules.py` | Price range (also catches UF/USD typed as CLP), year, km; rejected records kept with reasons |
| 4 Deduplicate | `identity/dedup.py` | Plate-hash identity, blocking + scoring, auto-merge ≥ 0.90, review queue 0.70–0.90. 69 of 70 synthetic cross-posts merged automatically |
| 5 Price & status history | runner | Append-only; removal detection per full sync (scoped per dealer) |
| 6 Recalculate values | `valuation/service.py`, `valuation/fitting.py` | Depreciation and km rates fitted per model by OLS, regional index fitted with shrinkage, unchanged valuations not re-stored |
| 7 Scores | `valuation/scoring.py` via service | Opportunity + separate fraud risk (risky text, duplicate photos across sellers, implausible km) |
| 8 Search index | `listings.search_vector` (Spanish tsvector) | Used by `GET /v1/listings?q=` |
| 9 Alerts | `alerts/matcher.py` | Criteria in JSONB, never notifies twice, excludes risk/insufficient bands; email sending is a stub (logs) |
| 10 Quality monitoring | `dq/checks.py`, `dq/stats.py` | 5 checks per source; daily market aggregates |
| Orchestration | `pipeline.py`, `workers/` (Celery + beat), `cli.py` | Verified end to end through Redis |
| API | `api/v1/*` | Listings search/detail/history/comparables, «¿Cuánto vale mi auto?», market overview/opportunities/price cuts/trends/depreciation, catalogue, alerts (JWT + plan limit), dealer CSV upload + inventory (org membership), admin (staff token) |
| Web app (layer 9) | `frontend/` (Next.js 15, App Router, Tailwind) | Server-rendered pages reading the API: Mercado (overview, segment chart per model, opportunities, price cuts), Buscar (filters kept in the URL, sorting, pagination), Auto (valuation range, score breakdown, separate risk flags, price history, depreciation forecast, segment position, weighted comparables with every adjustment factor, provenance badge per field), Comparar (up to 5, list kept in the browser), «¿Cuánto vale mi auto?» (server action; declines to give a figure when comparables are too few), Admin (DQ checks, runs, review queue via staff token), Planes. Spanish (es-CL), CLP, light and dark mode, synthetic-data notice on every page |
| Opportunities (buy / sell) | `GET /v1/market/opportunity-map`, `frontend/app/oportunidades` | Scatter of asking price vs estimated value for every car, and a ranking with a suggested buy offer (never above asking), a resale asking price (the market estimate), a quick-sale price (P25) and the gross margin. Cars with low valuation confidence, any material fraud risk, or a price more than 30 % under market are never ranked |
| Hosting (Vercel) | `vercel.json`, `api/index.py`, `app/bootstrap.py`, `app/api/v1/cron.py` | API as a Python function on Neon Postgres; first request migrates and loads the synthetic market (advisory-locked, tested with concurrent first requests); optional daily cron simulates one more market day; the public dev admin token is refused when hosted |
| Ops | `infra/docker-compose.yml`, `infra/docker/backend.Dockerfile`, `infra/docker/web.Dockerfile`, `.github/workflows/ci.yml` | Backend image built locally; the web image's standalone runtime was run and served every page (the Docker daemon was unavailable for a full web image build). CI runs the backend suite against a Postgres service, plus frontend typecheck and build |

Measured locally on 860 active listings: search 30–60 ms, overview 22 ms, full re-valuation of 6 models about 2 s.

## Decisions taken during implementation

- **Demo mode for hosting without a backend** (`frontend/lib/demo.ts`, `backend/scripts/export_demo_snapshot.py`): with no `AV_API_URL` on Vercel, or with `AV_DEMO=1`, the app serves a snapshot of the real API's answers over the synthetic market. Search, filters and sorting run over the snapshot and gave the same results as the API in testing. The valuation form uses the engine's own answers pre-computed on a grid (model × year × km rounded to 10.000, Región Metropolitana, no version), and the form states that limitation.
- **Server components call the API directly** (`frontend/lib/api.ts`, base URL `AV_API_URL`); the browser never sees the admin token. Charts are small hand-written SVG components, with no charting library.
- **Every summary sentence on the vehicle page is generated deterministically** from the valuation and listing fields (`frontend/lib/summary.ts`), so no number appears that the engine did not produce. When the asking price is already below the estimated range, no negotiation range is suggested.
- **psycopg 3 with explicit SQL** instead of an ORM: the analytical queries (percentiles, lateral joins, JSONB criteria) are clearer as SQL, and the schema is owned by the SQL migrations.
- **Removal = absent from a full sync.** This is simpler and more robust than timestamp comparison. A per-source grace period can be added if needed.
- **Valuations are stored only when they change** (> 0.5 % estimate, confidence or deviation), so the append-only history stays compact with 30-minute syncs.

## Not built yet (next steps, in order)

1. **First real connector**: Mercado Libre API, once its terms are reviewed (the source row exists, `legal = pending_review`).
2. **LLM structured extraction** for free-text listings, and the **assistant** with tool calling and the numeric-consistency guardrail.
3. Email delivery for alerts (provider integration), staff JWT roles replacing the dev admin token, rate limiting.
4. Sign-in (Supabase Auth) in the web app, saved searches and alerts UI, and the dealer dashboard.
5. Phase 2 items: payments (Flow / Mercado Pago), PDF reports, history-provider integration, ML challenger.
