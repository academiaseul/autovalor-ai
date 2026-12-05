# 11. Testing & validation strategy, and commercial launch

## 11.1 Testing strategy

| Layer | What | Tools | Gate |
|---|---|---|---|
| Unit | Valuation maths (quantiles, outliers, adjustments, confidence), scoring, parsers, validators, catalogue matcher | pytest, hypothesis (property tests: estimate within [P10, P90], monotonic in km) | CI, 85 % coverage on `valuation/`, `scoring/`, `normalization/` |
| Connector contract | Recorded fixtures per source (VCR); schema drift detection | pytest + recorded payloads | CI; nightly live smoke test (read-only, rate-limited) |
| Integration | Migrations, RLS policies, pipeline end-to-end on a Postgres container | testcontainers, the SQL migrations in `db/` | CI |
| API | OpenAPI contract, auth/RBAC matrix (every role × endpoint), quotas | schemathesis, pytest | CI |
| Front-end | Components (Storybook), E2E flows (search → vehicle → compare → report checkout), visual regression, a11y | Playwright, axe-core | CI on PR |
| Data quality | Null rates, version match, duplicate rate, price plausibility, freshness per source | `dq.run()` → `data_quality_checks` | Hourly; Sentry alert on breach |
| Model validation | Time-split backtests: MdAPE, MAPE, MAE, P90 APE, interval coverage, per segment | `backend/scripts/backtest.py` | Monthly; promotion rules in §5.3 |
| Scoring calibration | Sell-through by band, score drift, false-positive fraud rate (from moderation) | SQL notebooks | Monthly |
| LLM evals | ~300 Chilean-Spanish questions: groundedness (no number outside tool output), correct refusals, tone, prompt-injection cases | eval harness + LLM-as-judge + human spot checks | On every prompt or model change |
| Load | 200 RPS search, 20 RPS valuation | k6 | Before public launch |
| Security | SAST, dependency and image scanning, external pentest | Semgrep, pip-audit, Trivy | CI / annually |

**Already in this repository:** 14 passing unit tests, including an end-to-end backtest on the synthetic market (MdAPE 3.2 %, P90 7.2 %). This proves that the code recovers a known ground truth; it does **not** predict real-world accuracy, which will be lower because of noisier data, misspecified versions and unobserved condition.

**Ground truth in production:** (1) dealer-reported sale prices; (2) last stable asking price before removal; (3) users who report their purchase price (in-app prompt after a "saved" listing is removed). Validation always uses future data relative to training.

## 11.2 User validation

- **Phase 0:** 15 dealer interviews (pricing process, tools, willingness to pay), 10 buyer interviews; a landing page with a waiting list and price-point A/B tests (Buyer Pro CLP 3.990 / 4.990 / 6.990; report CLP 1.990 / 2.990 / 4.990).
- **Beta:** 50 buyers and 10 dealers; weekly usability sessions on the prototype flows; success = dealers using recommended prices on ≥ 30 % of stock.
- **Trust test:** do users understand "valor de publicación" vs. sale price, and the provenance badges? Target ≥ 80 % correct in comprehension checks.

## 11.3 Commercial launch strategy

**Positioning:** *"Sabe cuánto vale cualquier auto usado en Chile antes de negociar."* Honest, data-backed and on the buyer's side. Never "garantizado".

**Sequence: B2B first, then B2C.**

1. **Dealers (months 1–4 after MVP):** Santiago automotora clusters first (Av. Las Condes, Gran Avenida, Maipú, Movicenter), then Concepción, Viña and Antofagasta. Offer: 60-day free Automotora Pro in exchange for their feed. Field sales plus WhatsApp onboarding. Target 25 paying, 60 active.
2. **Consumers (launch, month 4–5):** free valuation as the hook.
   - **SEO:** programmatic market pages ("Precio Toyota RAV4 2019 usado en Chile"), updated daily, with median, range and trend. This is likely the largest organic channel.
   - **Content:** monthly *Índice AutoValor* of used-car prices for the press (business media, automotive sites, radio). Earned media from a credible index is cheap and builds authority.
   - **Social:** short "¿Está a buen precio?" videos analysing real listings, with the seller's permission or using anonymised data.
   - **Partnerships:** mechanic inspection networks (cross-referral), insurers (valuation at quote time), and financieras (embedded valuation in credit flows).
3. **Enterprise / API (month 6+):** banks, financieras and insurers. Pilot priced from CLP 199.990/month. Proof via backtest reports on their own portfolio.

**Pricing hypotheses to validate:** Free · Report CLP 2.990 (includes history-check cost) · Buyer Pro CLP 4.990/month (most buyers need 1–3 months; offer a 3-month pass) · Automotora Pro CLP 49.990/month (3 seats, 150 units) · Enterprise from CLP 199.990 · API usage-based (e.g. CLP 150–400 per valuation by volume, to be validated).

**Launch KPIs (first 90 days after public launch):** 20k valuations, 5k MAU, 300 paid reports/month, 25 paying dealers, MRR ≈ CLP 2.5–3 M, CAC payback < 3 months for dealers.

**Key risks and mitigations**

| Risk | Mitigation |
|---|---|
| No portal licence | Dealer-first strategy; Mercado Libre API; honest coverage labels |
| Valuations perceived as wrong | Show ranges, comparables and confidence; feedback button "este valor me parece incorrecto" feeding review |
| Portals react competitively | Partner framing, link-outs, no scraping, no seller contact harvesting |
| Low consumer conversion | Monetise via reports and B2B; keep consumer free tier generous for SEO and data |
| Regulatory change (Ley 21.719 enforcement) | Privacy-by-design architecture from day one; DPO; DPIA |
