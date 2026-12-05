# 3. System architecture, ingestion pipeline & repository structure

## 3.1 Modular monolith vs. microservices

**Decision: modular monolith for the MVP and Phase 2.**

| Criterion | Modular monolith | Microservices |
|---|---|---|
| Team size (2–4 devs) | One deployable, one repo, simple local setup | Overhead per service (CI, deploys, contracts) |
| Data model | One PostgreSQL; joins across listings, valuations and users are trivial | Distributed data and sync problems early |
| Cost | 3 containers (api, worker, web) + managed DB + Redis | 8–12 services, service mesh, more observability |
| Future split | Package boundaries + an internal interface per module make extraction easy | Already split |

The monolith is split into **Python packages with enforced boundaries** (import-linter rules): modules talk through their `service.py` interfaces, never through each other's tables. Candidates to extract first, once load justifies it: **ingestion workers** (bursty, I/O-bound), the **valuation service** (CPU-bound, ML), and the **public API gateway**.

## 3.2 Logical architecture (the 10 required layers)

```mermaid
flowchart TB
  subgraph S[Authorised sources]
    ML[Mercado Libre API]
    DF[Dealer feeds / DMS CSV]
    LP[Licensed portal feed]
    SII[SII fiscal tables]
    HP[History provider API]
    US[User submissions]
  end
  subgraph ING[1 · Ingestion layer]
    C[Connectors<br/>incremental, rate-limited]
    RAW[(Raw archive<br/>S3)]
  end
  subgraph NORM[2 · Cleaning & normalisation]
    P[Parsers + validators]
    X[LLM structured extraction]
    CAT[Catalogue matcher]
  end
  subgraph ID[3 · Identity & dedup]
    DD[Blocking + scoring<br/>VIN/plate hash, photo pHash]
    RQ[Review queue]
  end
  DB[(4 · PostgreSQL<br/>listings, history, catalogue,<br/>valuations, users)]
  subgraph VAL[5 · Valuation engine]
    ST[stat-comps-v1]
    MLM[ML challenger<br/>CatBoost / LightGBM]
  end
  OPP[6 · Opportunity & fraud scoring]
  AI[7 · AI assistant<br/>LLM + tools]
  API[8 · Public / app API<br/>FastAPI]
  WEB[9 · Next.js app<br/>es-CL, mobile-first]
  ADM[10 · Admin & monitoring<br/>DQ checks, Sentry, logs]
  S --> C --> RAW --> P --> X --> CAT --> DD --> DB
  DD --> RQ
  DB --> ST --> DB
  DB --> MLM
  DB --> OPP --> DB
  DB --> API
  AI --> API
  API --> WEB
  ADM -.-> C & P & DD & ST
  R[(Redis<br/>cache, queues, rate limits)] --- API
  R --- C
```

## 3.3 Deployment architecture

```mermaid
flowchart TB
  U[Users: browser / PWA] --> CDN[CDN + WAF]
  CDN --> WEB[Next.js<br/>Vercel or container]
  WEB --> API[FastAPI · uvicorn<br/>2+ containers]
  EXT[API clients] --> CDN
  API --> PG[(Managed PostgreSQL 16<br/>+ read replica in Phase 2)]
  API --> RD[(Managed Redis)]
  API --> OAI[LLM provider<br/>structured outputs]
  API --> AUTH[Supabase Auth]
  API --> PAY[Flow / Mercado Pago]
  BEAT[Celery beat] --> RD
  W1[Celery workers: ingest] --> RD
  W2[Celery workers: valuation, scoring, alerts] --> RD
  W1 & W2 --> PG
  W1 --> S3[(S3-compatible storage<br/>raw, photos if licensed, reports)]
  API & W1 & W2 --> OBS[Sentry + structured JSON logs + metrics]
```

Cloud: any provider with managed PostgreSQL and a region near Chile (e.g. AWS sa-east-1 São Paulo, or GCP southamerica-west1 Santiago). Infrastructure as code with Terraform; containers built by GitHub Actions.

## 3.4 Data ingestion architecture

### Connector contract

```python
class Connector(Protocol):
    code: str                       # 'mercadolibre_cl'
    def plan(self, cursor: Cursor) -> list[FetchTask]: ...      # what to fetch since last cursor
    def fetch(self, task: FetchTask) -> Iterable[RawRecord]: ... # authorised I/O only
    def parse(self, raw: RawRecord) -> ParsedListing | Rejection: ...
    def capabilities(self) -> Caps: ...  # photos? seller type? removal signal? license limits
```

- Each connector is a package under `backend/app/ingestion/connectors/<code>/`. A new marketplace or country = a new package plus a `sources` row. **No changes to the core.**
- The **runner** enforces the legal gate (`sources.legal = 'approved'`), per-source rate limits (Redis token bucket), retries with backoff, an incremental cursor, and the `ingestion_runs` metrics.
- **Raw archive:** every payload → S3 (`raw/<source>/<yyyy-mm-dd>/<external_id>.json`), with its content hash in `raw_records`. Unchanged payloads (same hash) are skipped downstream, which saves processing and LLM cost.
- **No circumvention:** connectors never handle CAPTCHAs, logins they are not licensed for, or paywalls, and they honour robots.txt and terms. "Permitted crawl" requires written permission recorded in `sources.license_notes`.

### Pipeline (incremental, Celery)

| # | Step | Task | Trigger | Idempotency key |
|---|---|---|---|---|
| 1 | Retrieve new and updated listings | `ingest.run(source)` | beat: every 30–360 min per source | `(source, cursor)` |
| 2 | Extract and normalise | `normalize.listing(raw_id)` → parser + LLM extraction (only if needed) + catalogue matcher | per raw record | `content_hash` |
| 3 | Validate prices and specs | rules: price range per model-year, km/year plausibility, year within generation, CLP vs UF detection | inline | — |
| 4 | Identify duplicates | `dedup.match(listing_id)` | after upsert | `listing_id` |
| 5 | Update price history | append to `listing_price_history` if price changed; status history on removal | inline in upsert | `(listing, observed_at)` |
| 6 | Recalculate market values | `valuation.segment(model_id, year)`: only segments that changed (dirty-set in Redis) | debounced 15 min | segment key |
| 7 | Opportunity & confidence scores | `scoring.listing(id)` for listings in recalculated segments | after 6 | `valuation_id` |
| 8 | Update search index | PostgreSQL `tsvector` + trigram (MVP); OpenSearch only if needed | trigger/inline | — |
| 9 | Send alerts | `alerts.match(listing_ids)` → `alert_matches` (PK prevents repeats) → email/push | after 7 | `(alert, listing)` |
| 10 | Monitor quality & connectors | `dq.run()` → `data_quality_checks`; Sentry alerts on threshold breach | hourly / daily | run id |

**Removal detection:** for full-sync sources, a listing absent from the run's fetched set (scoped to the dealer for CSV uploads), or flagged by the API → `status = removed`, `removed_at` and a status-history row. A grace period of several missed syncs can be added per source if a feed proves flaky. Removed listings whose last price was stable are the main *sale proxy*, used in calibration.

### Deduplication

1. **Exact keys:** VIN hash or plate hash match → same vehicle (score 1.0).
2. **Blocking:** same model + model year ± 0 + region, km within ±3 %, price within ±12 %.
3. **Scoring** (logistic model, hand-set weights at first): photo perceptual-hash similarity, km difference, colour, version, description similarity (trigram), seller identity, publication-date proximity.
4. **Decision:** ≥ 0.90 auto-merge into a `listing_clusters` row; 0.70–0.90 → `dedup_review_queue`; < 0.70 → distinct.
5. Analytics count **clusters, not listings**. Each cluster has one canonical listing (best data quality) for display, and every source link is kept.

## 3.5 Repository structure

```
autovalor-ai/
├── README.md
├── docs/                         # this specification (01–10)
├── db/
│   ├── migrations/               # plain SQL, applied by the migration runner
│   └── seeds/                    # reference data (no market prices)
├── backend/
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py               # FastAPI app factory
│   │   ├── core/                 # config, psycopg pool, migrations runner, object store
│   │   ├── ingestion/
│   │   │   ├── runner.py         # legal gate, rate limit, cursors, metrics
│   │   │   └── connectors/
│   │   │       ├── mercadolibre_cl/
│   │   │       ├── dealer_csv/
│   │   │       └── demo_synthetic/
│   │   ├── normalization/        # parsers, validators, llm_extract.py, catalogue_matcher.py
│   │   ├── identity/             # dedup blocking/scoring, review queue
│   │   ├── catalogue/            # makes/models/versions service
│   │   ├── valuation/            # statistical.py (built), ml/, backtest.py
│   │   ├── scoring/              # opportunity + fraud (scoring.py built)
│   │   ├── assistant/            # tools.py, prompts/, guardrails.py, evals/
│   │   ├── alerts/
│   │   ├── billing/              # plans, limits, flow.py, mercadopago.py, webhooks
│   │   ├── dealers/
│   │   ├── reports/              # PDF generation
│   │   ├── admin/
│   │   └── api/v1/               # routers: listings, valuations, market, alerts, dealers, assistant, admin
│   ├── workers/                  # celery app, beat schedule
│   ├── scripts/                  # generate_synthetic.py (built), backtest CLI
│   └── tests/                    # unit, integration (testcontainers Postgres), contract
├── frontend/
│   ├── app/(public)/             # mercado, buscar, auto/[id], comparar, asistente, planes
│   ├── app/(dealer)/automotora/
│   ├── app/(admin)/admin/
│   ├── components/               # design system: ScoreDial, RangeBar, DeviationChip, ProvenanceBadge...
│   ├── lib/api/                  # typed client generated from OpenAPI
│   └── messages/es-CL.json       # i18n strings (next-intl)
├── prototype/                    # interactive HTML prototype (built)
├── infra/
│   ├── docker/                   # Dockerfiles api, worker, web
│   ├── docker-compose.yml        # local: postgres, redis, minio, api, worker, web
│   └── terraform/
└── .github/workflows/            # ci.yml (lint, test, build), deploy.yml
```
