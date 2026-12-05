# 5. Valuation algorithm & opportunity scoring

Reference implementation: `backend/app/valuation/statistical.py` and `scoring.py`, covered by `backend/tests/test_valuation.py` (14 tests passing). The prototype runs the same engine's output.

## 5.1 What is being estimated

The **asking-price market value**: the typical price at which comparable cars are *listed* today. It is **not** a transaction price. Each valuation stores a `basis`:

- `asking_market` (default): shown as *"Valor de mercado de publicación"*.
- `transaction_calibrated`: only once a segment has ≥ 30 real sale prices (dealer-reported, partner data, or stable last price before removal) to fit an ask→sale discount `δ`. Then `estimate × (1 − δ)`.

## 5.2 Phase 1: statistical valuation (stat-comps-v1)

**Step 1. Candidate comparables.** Same `model_id` (and generation when known), model year within ±2, seen in the last 120 days, deduplicated (one per cluster), not flagged as fraud.

**Step 2. Outlier removal.** Within each model-year group (n ≥ 5): robust z on log price, `z = 0.6745·(ln p − median)/MAD`. Drop if |z| > 3.5. The number excluded is reported.

**Step 3. Adjust each comparable to the subject.**

| Factor | Formula | Default (fitted per model when n ≥ 30) |
|---|---|---|
| Year | `(1 + d)^(year_subject − year_comp)` | d = 8.5 %/year, from `depreciation_curves` |
| Mileage | `exp(−k · Δkm/10 000)`, capped at ±15 % | k = 1.2 % per 10 000 km |
| Version / trim | `premium(subject) / premium(comp)` | base 0.94 · mid 1.00 · top 1.08, later per version from data |
| Region | `index(subject) / index(comp)` | fitted regional index (RM = 1.00) |

Per-model `d` and `k` are fitted monthly by a log-linear regression `ln p = α + β·age + γ·km + trim + region + ε` on 12 months of data (`depreciation_curves`).

**Step 4. Weights.**
`w = e^(−|Δyear|) · e^(−|Δkm|/30 000) · version_match · e^(−days_since_seen/60) · (0.5 + 0.5·data_quality)`
with `version_match` = 1.0 for the same version, 0.6 for a different version (0.7 when only the trim level is known).

**Step 5. Estimate and ranges.**
- Estimate = **weighted median** of adjusted prices (robust to remaining outliers).
- Weighted P10, P25, P75, P90. **Central range** = P25–P75; **wide range** = P10–P90.
- Also reported: comparable count, Kish effective sample `n_eff = (Σw)²/Σw²`, weighted mean (for diagnostics).
- Fewer than 5 comparables → **no estimate** ("Datos insuficientes"), never a guess.

**Step 6. Confidence (0–100).**
`100 × [0.45·(1 − e^(−n_eff/8)) + 0.30·max(0, 1 − IQR/estimate/0.30) + 0.15·same_version_share + 0.10·subject_data_quality]`

| Confidence | UI wording |
|---|---|
| ≥ 75 | Alta |
| 50–74 | Media |
| 40–49 | Baja (shown with a warning) |
| < 40 | Insufficient: no opportunity band |

**Negotiation range.** Opening offer ≈ min(asking, P25); walk-away ≈ min(asking, estimate); rounded to CLP 50.000.

**Deviation.** `(asking − estimate) / estimate × 100`. Shown as "x % bajo mercado" (≤ −3 %), "en línea" (±3 %) or "x % sobre mercado" (≥ +3 %).

## 5.3 Phase 2: machine learning

| Aspect | Plan |
|---|---|
| Models | **CatBoost** (native categorical handling for make/model/version/region, robust with small data). LightGBM as challenger. Linear mixed model (model random effects) as an interpretable baseline. |
| Target | `ln(price)`. Asking price at first observation; later the **last price before removal** (better sale proxy), and real transaction prices as high-weight samples. |
| Features | age (months), km, km/year, make, model, generation, version, trim, engine, fuel, transmission, drivetrain, body, colour group, region, seller type, owners (+provenance), history flags, equipment flags, photo count, month (seasonality), segment supply (active count), segment median days on market, model depreciation slope, SII fiscal value (as a prior), days on market at observation |
| Intervals | Quantile regression (CatBoost `MultiQuantile` 0.1/0.25/0.5/0.75/0.9) + **conformal calibration** on a recent hold-out so that the stated 80 % interval really covers about 80 % |
| Validation | **Time-based**: train on months 1..t, test on month t+1, rolling over 6 folds. No random splits (they leak future prices). Grouped by cluster so the same car cannot appear in train and test. |
| Metrics | MAE (CLP), MAPE, **median APE** (primary), P90 APE, interval coverage and width; reported per model, year band and price band |
| Promotion rule | ML replaces stat-comps for a segment only if MdAPE improves ≥ 10 % relative **and** coverage stays within 75–85 % for 2 consecutive months |
| Explainability | SHAP values per prediction → stored in `valuations.adjustments`, so the UI and the LLM explain "km −4 %, version +6 %…" |

**Expected impact of required factors** (to be confirmed with data): age and km dominate (60–75 % of explained variance); model/version and drivetrain next; owners, accidents, region and season usually ±1–6 %. Number of owners and condition are often missing, so the model must treat **missing as a category**, never impute "good".

## 5.4 Phase 3: generative AI

The LLM is an **interface and extractor, not a source of numbers**.

| Capability | Implementation |
|---|---|
| Extract structured data from listings | Structured outputs (JSON schema: make, model, version, year, km, owners, equipment, declared accidents, seller cues). Each field has a confidence and `evidence` span. Stored as `inferred` facts. Run only when the content hash changes. |
| Explain valuations | Prompt receives the valuation JSON (estimate, ranges, top comparables with factors, SHAP), so the text explains only those numbers |
| Compare vehicles | Tool `compare(listing_ids)` returns a computed table; the LLM summarises it |
| Missing info and inconsistencies | Rules engine flags conflicts (year vs. generation, km vs. age, declared vs. verified owners); the LLM phrases the questions to ask the seller |
| Negotiation recommendations | Tool `negotiation.range`, plus days on market, price cuts and risk flags |
| Natural-language Q&A | Tool calls: `search.listings`, `valuation.estimate`, `market.stats`, `market.depreciation_curves`, `listing.get`, `opportunity.rank` |
| Professional reports | Deterministic template (numbers from the DB) + an LLM narrative section, validated by a number-consistency check |

**Guardrails:** (1) a post-generation check rejects any CLP amount or percentage in the answer that does not appear in the tool results (± rounding); (2) a system prompt forbids estimating without tool data; (3) URLs are analysed only when their domain maps to an enabled source; (4) an offline eval set of about 300 questions in Chilean Spanish, scored for groundedness, refusal correctness and tone, runs on every prompt or model change.

## 5.5 Opportunity score (0–100)

`score = Σ weight_i × component_i`. Each component is 0–100; unknown data scores **50 (neutral)**, never "good".

| Component | Weight | Mapping |
|---|---|---|
| Price vs. estimate | 40 % | `clip(65 − 2·max(dev, −20))`: fair price → 65; −17.5 % or lower → 100 (**saturates**); +32.5 % or higher → 0 |
| Mileage vs. comparables | 10 % | `100 × (1 − km percentile among same-year comps)` |
| Owners | 5 % | 0–1 owner 90–100, 2 → 70, 3 → 50, 4+ → 30; seller-declared counts half the distance from 50; unknown 50 |
| History & condition | 10 % | verified clean 90, verified issues 20, accident ≤ 25, unknown 50 |
| Demand / resale potential | 10 % | segment median days on market: ≤ 30 days → 90, ≥ 90 days → 20 (linear) |
| Listing dynamics | 10 % | 50 + 8 × cumulative price cut % (max +40) − staleness after 45 days (max −20) |
| Data reliability | 15 % | 50 % data completeness/verification + 50 % valuation confidence |

**Bands (provisional):** 90–100 Oportunidad potencial excepcional · 75–89 Atractiva · 60–74 Precio justo · 40–59 Relativamente caro · 0–39 Bajo valor o riesgos relevantes.

**Overrides:** confidence < 40 → band `insufficient_data`; fraud risk ≥ 50 → band `risk_review` ("Revisar: señales de riesgo"). The raw score stays visible, and these listings are excluded from "best opportunities" and alerts.

On the 780-car synthetic market, the scoring produces 450 fair, 186 expensive, 129 attractive and 15 risk-review listings. Exceptional scores need a large discount *and* verified, strong data, so they are rare by design.

## 5.6 Fraud risk (0–100, separate)

| Signal | Points |
|---|---|
| Price ≤ −30 % vs. estimate | 35 |
| Price −22 % to −30 % | 15 |
| Photos reused by another seller (pHash) | 35 |
| Text: deposit before viewing, seller abroad, shipping only | 25 |
| Specification inconsistency | 20 |
| Seller account < 7 days old | 15 |
| Fewer than 3 photos | 10 |

≥ 50 → `risk_review`. The weights are a hand-set baseline; once moderation labels exist they are replaced by a calibrated logistic model.

## 5.7 Calibration plan for thresholds

Monthly, per band: share of listings removed within 21 / 45 days, median price change before removal, and (for dealers sharing sales) realised margin. Thresholds are adjusted so that "attractive" listings sell at least 1.5× faster than "fair" ones. If they do not, the weights are re-fitted (ordinal logistic regression on outcomes).
