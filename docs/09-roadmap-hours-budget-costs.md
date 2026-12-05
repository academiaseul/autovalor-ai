# 9. Roadmap, hours, budget and operating costs

All estimates assume a small senior team (2 back-end/data, 1 front-end, part-time design/PM) and USD 20/hour as instructed. They exclude data-licence fees, legal fees and marketing (shown separately where relevant).

## 9.1 Phased roadmap

```mermaid
gantt
  dateFormat YYYY-MM-DD
  axisFormat %b %y
  section Phase 0 · Validation
  Data partnerships & legal review     :p0a, 2027-01-04, 8w
  Dealer interviews, pricing tests     :p0b, 2027-01-04, 6w
  section Phase 1 · MVP
  Foundations, schema, catalogue       :p1a, 2027-02-01, 4w
  Connectors, normalisation, dedup     :p1b, after p1a, 6w
  Valuation, scoring, backtests        :p1c, after p1a, 6w
  Front-end A–E + admin                :p1d, 2027-03-01, 8w
  Assistant (basic), alerts, QA        :p1e, after p1c, 4w
  Closed beta (50 users, 10 dealers)   :milestone, 2027-05-17, 0d
  section Phase 2 · Commercial
  Payments, plans, reports             :p2a, 2027-05-24, 5w
  Dealer dashboard                     :p2b, 2027-05-24, 7w
  History provider, SII, more sources  :p2c, 2027-06-14, 6w
  ML challenger (CatBoost)             :p2d, 2027-07-01, 8w
  Public launch                        :milestone, 2027-08-02, 0d
  section Phase 3 · Scale
  Public API & Enterprise              :p3a, 2027-09-01, 8w
  PWA / mobile, push                   :p3b, 2027-09-15, 6w
  Second country (Peru)                :p3c, 2027-11-01, 10w
```

| Phase | Exit criteria |
|---|---|
| 0 · Validation (6–8 weeks, overlaps the start of build) | ≥ 1 signed data source (API terms accepted or licence) + ≥ 10 dealers agreeing to share feeds; 15 dealer interviews; landing page with a price test |
| 1 · MVP (≈ 16 weeks) | Launch models covered with confidence ≥ 60 on 70 % of listings; MdAPE ≤ 8 % in a time-split backtest; closed beta running |
| 2 · Commercial (≈ 10 weeks) | Paid reports and Automotora Pro live; 25 paying dealers; ML challenger evaluated |
| 3 · Scale | API customers, Enterprise pilot (bank/financiera), second country decision |

## 9.2 Estimated hours by module

### Phase 1: MVP

| Module | Hours |
|---|---|
| Project setup, CI/CD, Docker, IaC, environments | 60 |
| Auth, users, organisations, RBAC | 60 |
| Database schema, migrations, catalogue for the 6 launch models (all Chilean versions 2015–2026) | 80 |
| Connector framework + 2 connectors (official API + dealer CSV/feed) | 160 |
| Normalisation, validators, LLM structured extraction, catalogue matcher | 120 |
| Deduplication (blocking, pHash, scoring, review queue) | 80 |
| Statistical valuation engine + backtest harness + depreciation fitting | 120 |
| Opportunity scoring + fraud signals | 60 |
| Search (Postgres FTS/trigram) and listing APIs | 60 |
| API layer (FastAPI routers, OpenAPI, typed client) | 80 |
| Front-end: design system 60 · market 50 · search 70 · vehicle page 90 · compare 40 · admin 60 | 370 |
| AI assistant (tool calling, guardrails, eval set) | 120 |
| Alerts (matching, email) | 50 |
| QA: unit, integration, E2E, load test | 120 |
| Security & privacy (Ley 21.719 compliance work, hardening) | 50 |
| Product management, UX research and design | 120 |
| **Subtotal** | **1,710** |

### Phase 2: Commercial

| Module | Hours |
|---|---|
| Payments (Flow + Mercado Pago), subscriptions, limits, DTE | 90 |
| Dealer dashboard (inventory import, pricing, competitors, aging, acquisitions) | 160 |
| PDF reports | 50 |
| CSV / Excel exports | 30 |
| 2–3 additional connectors + SII import | 120 |
| Vehicle history provider integration | 60 |
| Push / WhatsApp alerts (opt-in) | 40 |
| ML model v1 (CatBoost / LightGBM, conformal intervals) | 160 |
| MLOps (training pipeline, registry, monitoring) | 60 |
| QA | 80 |
| **Subtotal** | **850** |

### Phase 3: Scale

| Module | Hours |
|---|---|
| Public API, metering, keys, webhooks, docs portal | 120 |
| Enterprise (SSO, bulk portfolio valuation, SLA tooling) | 150 |
| Second country (catalogue, connectors, localisation) | 200 |
| PWA / mobile app | 160 |
| Advanced analytics (time-to-sell model, price forecasting) | 160 |
| QA | 100 |
| **Subtotal** | **890** |

## 9.3 Development budget (USD 20/hour)

| Phase | Hours | Cost | With 20 % contingency |
|---|---|---|---|
| 1 · MVP | 1,710 | USD 34,200 | USD 41,040 |
| 2 · Commercial | 850 | USD 17,000 | USD 20,400 |
| 3 · Scale | 890 | USD 17,800 | USD 21,360 |
| **Total** | **3,450** | **USD 69,000** | **USD 82,800** |

Excluded and to budget separately: data licences (likely the largest variable; portal deals are often revenue-share or USD 1–5k/month, to be negotiated), history reports (per-query cost, passed through in the CLP 2.990 report price), legal review (about USD 3–6k at the start), marketing.

## 9.4 Monthly infrastructure & AI operating costs (estimates)

### Infrastructure

| Item | MVP / beta (< 10k MAU) | Growth (50–100k MAU) |
|---|---|---|
| Managed PostgreSQL (2 vCPU / 8 GB → 4–8 vCPU + replica) | USD 60–120 | USD 350–700 |
| API + worker containers | 40–100 | 200–450 |
| Front-end hosting (Vercel Pro or container + CDN) | 0–20 | 20–150 |
| Managed Redis | 15–30 | 50–120 |
| Object storage + egress | 5–15 | 30–80 |
| Sentry, logs, uptime monitoring | 0–40 | 80–200 |
| Transactional email | 0–20 | 30–80 |
| Domain, DNS, WAF | 5–20 | 20–50 |
| **Total infrastructure** | **≈ USD 125–365** | **≈ USD 780–1,830** |

### AI (LLM) usage

Costs scale with tokens. The table gives volumes. **Price per million tokens is an assumption to check against the provider's current price list.** Assumed: small model ≈ USD 0.40 input / 1.60 output; large model ≈ USD 2.50 input / 10.00 output.

| Workload | Volume (MVP) | Tokens / month | Model | Est. cost |
|---|---|---|---|---|
| Listing extraction (only new or changed content) | 30k listings × 1.5k in / 0.3k out | 45M in / 9M out | small | ≈ USD 32 |
| Assistant | 3k users × 15 msgs × 4k in / 0.4k out | 180M in / 18M out | small (large for hard queries, ~10 %) | ≈ USD 100–200 |
| Valuation explanations & reports | 3k × 2k in / 0.6k out | 6M in / 1.8M out | large | ≈ USD 33 |
| Eval runs | 300 questions × 4 runs | ~6M | mixed | ≈ USD 10–20 |
| **Total AI** | | | | **≈ USD 175–285 / month** |

Cost controls: content-hash caching (no re-extraction), prompt caching, a small model by default, per-plan message limits, deterministic templates for numbers.

**MVP total operating cost ≈ USD 300–650/month**, excluding data licences and history-report pass-through costs.
