# 2. Product requirements document (PRD)

**Product:** AutoValor AI · **Market:** Chile (CLP, es-CL) · **Version:** 1.0 (MVP + Phase 2 scope)

## 2.1 Problem

Chilean used-car prices are opaque. Listings are spread over several portals; the same car appears more than once; asking prices are not sale prices; ownership and history checks are separate paid steps; and scams that use "too good to be true" prices are common. Buyers overpay or get defrauded, sellers misprice, and dealers carry aging stock.

## 2.2 Goals and success metrics (MVP, first 6 months after launch)

| Goal | Metric | Target |
|---|---|---|
| Trustworthy valuations | Median absolute % error vs. later observed price (time-split backtest) | ≤ 8 % for launch models |
| | Share of active listings with confidence ≥ 60 | ≥ 70 % |
| Useful opportunities | Share of score ≥ 75 listings removed within 21 days (a sale proxy) vs. baseline | ≥ 1.5× baseline |
| Data quality | Version match rate · duplicate auto-resolution rate | ≥ 92 % · ≥ 85 % |
| Adoption | Monthly active users · valuations per week | 5.000 · 10.000 |
| Revenue validation | Paying dealers · paid reports per month | 25 · 300 |

## 2.3 Personas

- **Camila, first-time buyer (29, Santiago):** budget CLP 14 M, wants an SUV, afraid of scams. Needs: is this price fair, what to offer, what to check.
- **Jorge, private seller (52, Concepción):** selling a 2018 Hilux. Needs: a realistic asking price and how long the sale might take.
- **Automotora Los Andes (40 cars, Maipú):** needs pricing per unit, alerts on aging stock, cars to buy below market.
- **Financiera (credit analyst):** needs a defensible collateral value and a residual-value curve via API.

## 2.4 Functional requirements

Priority: **M** = MVP, **P2** = Phase 2, **P3** = Phase 3.

### Data & catalogue
| ID | Requirement | Pri |
|---|---|---|
| D1 | Connector framework: each source is a plug-in with incremental fetch, rate limit, raw archive and legal gate | M |
| D2 | At least 2 authorised sources (or one comprehensive feed) live | M |
| D3 | Normalise make, model, version, year, km, fuel, transmission, drivetrain, region and commune | M |
| D4 | LLM structured extraction from free-text listings, stored as `inferred` facts with confidence | M |
| D5 | Cross-source deduplication with confidence score and a manual review queue | M |
| D6 | Price and status history for every listing (append-only) | M |
| D7 | SII fiscal valuation import (annual) | P2 |
| D8 | Vehicle history provider integration (per plate, paid, with consent) | P2 |
| D9 | Dealer-reported transaction prices (opt-in) | P2 |

### Valuation & scoring
| ID | Requirement | Pri |
|---|---|---|
| V1 | Statistical valuation: weighted median of adjusted comparables, P10/P25/P75/P90, comparable count, confidence 0–100 | M |
| V2 | Explainability: each comparable with its year, km, version and region adjustment factors and weight | M |
| V3 | No estimate when there are fewer than 5 comparables; show "Datos insuficientes" | M |
| V4 | Opportunity score 0–100 with 7 components and provisional bands | M |
| V5 | Fraud risk 0–100 computed separately, with named signals | M |
| V6 | Negotiation range (opening offer, walk-away) | M |
| V7 | Depreciation curve per model (annual rate, km rate) | M |
| V8 | ML model (CatBoost/LightGBM) with quantile intervals, champion/challenger vs. statistical | P2 |
| V9 | Transaction-calibrated estimates where sale data exists | P2 |

### User experience (Spanish, mobile-first)
| ID | Screen | Pri |
|---|---|---|
| U1 | Market overview: KPIs, trends, best opportunities, price cuts, new listings, brands, regions | M |
| U2 | Smart search with the 10 required filters, sort, result cards with asking, estimate, deviation, km, year, owners (with provenance) and source link | M |
| U3 | Vehicle analysis page (all required sections) | M |
| U4 | Compare up to 5 vehicles, including operating cost and resale | M |
| U5 | AI assistant with tool-grounded answers; URL analysis only for authorised sources | M (basic) |
| U6 | Alerts by budget, model, year, km, deviation and minimum score | M (email) / P2 (push) |
| U7 | Dealer dashboard (inventory, competitors, aging, recommended prices, acquisitions, margins, turnover, exports) | P2 |
| U8 | Admin: connector health, data-quality checks, dedup review, valuation model metrics | M |
| U9 | Plans, checkout (Flow / Mercado Pago), usage limits | P2 |
| U10 | PDF valuation report | P2 |

### Accounts & monetisation
| ID | Requirement | Pri |
|---|---|---|
| A1 | Email / Google login (Supabase Auth); anonymous use for free search | M |
| A2 | Organisations with roles owner/admin/analyst/viewer; staff roles | M |
| A3 | Plan limits enforced in the API (per day/month counters in Redis, persisted to `usage_events`) | P2 |
| A4 | API keys with scopes and per-key metering | P3 |
| A5 | Electronic tax document (boleta / factura) for every payment | P2 |

## 2.5 Non-functional requirements

- **Performance:** search p95 < 400 ms; vehicle page p95 < 800 ms; valuation on demand < 1.5 s.
- **Freshness:** active listings re-checked at least every 24 h; price changes reflected within 6 h for API sources.
- **Availability:** 99.5 % (MVP), 99.9 % (Enterprise SLA).
- **Accessibility:** WCAG 2.1 AA; 44 px touch targets; works at 360 px.
- **Privacy:** Ley 19.628 → Ley 21.719 compliance; plates and VINs hashed outside the vault; data minimisation.
- **Explainability:** every number on screen traceable to its source, method version and date.
- **Cost:** infrastructure under USD 400/month until 10k MAU.

## 2.6 Out of scope (MVP)

Native mobile apps (responsive web/PWA first), advanced ML, enterprise SSO, multi-country, financing marketplace, vehicle inspections marketplace.

## 2.7 Content rules

- Never present an asking-price estimate as a confirmed sale price.
- Never fabricate data. Unknown is shown as **No disponible**, never filled with a guess.
- Synthetic/demo data is always labelled.
- Opportunity labels say "potential". Every high-score listing links to the risk checklist.
