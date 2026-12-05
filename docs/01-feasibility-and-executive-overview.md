# 1. Feasibility assessment & executive overview

## Verdict

**Technically feasible. Commercially feasible only if data access is solved first.**

The software is the easy part: a team of 2–3 engineers can build the MVP (ingestion, valuation, search, scoring, assistant) in about 1,700 hours. Building it is not the main risk. The main risk is **lawful, sustained access to listing data**. Chile's biggest automotive classifieds (Chileautos, Yapo.cl, Facebook Marketplace) publish no open listing APIs. Their terms generally prohibit automated extraction, and Chilean law (Ley 21.459 on computer crimes, Ley 17.336 on intellectual property) penalises unauthorised access and reuse of protected databases. This rules out a "scrape everything" Bloomberg clone. The data strategy has to rest on:

1. **Official APIs** where they exist (Mercado Libre developer API, subject to its current terms and scope).
2. **Dealer partnerships**: dealers *want* their stock seen and valued. A free inventory-valuation tool in exchange for their feed (DMS/CSV export) is the most reliable early source, and it brings **real sale prices**, which no classifieds site can provide.
3. **Commercial data licences** with one large classifieds portal. This takes months to negotiate but is the only path to market-wide coverage.
4. **Public datasets**: SII fiscal valuations (tasación fiscal), published annually.
5. **User-contributed data**: sellers valuing their own car, buyers pasting listing text, dealers reporting sales.

The product is designed so that **every module works with whatever subset of sources is legally available**. Connectors are plug-ins with a legal-approval gate built into the database (`sources.enabled` cannot be true unless `legal = 'approved'`).

## Feasibility scorecard

| Dimension | Rating | Notes |
|---|---|---|
| Core software (ingest → value → score → UI) | High | Standard stack, well-understood problems. Prototype and engine already built here. |
| Statistical valuation accuracy | Medium–High | With ≥ 15 comparables per model-year, expect ~5–8 % median error vs. asking price. Prototype backtest: 3.2 % on synthetic data (a code test, not a forecast). |
| ML valuation | Medium | Needs 12+ months of history and ideally real transaction prices. Phase 2. |
| Market-wide data coverage | **Low → Medium** | Depends on licensing. Without a portal licence, coverage tops out at about 25–45 % of active supply (Mercado Libre + dealers). |
| Ownership / history data | Medium | Only per vehicle, paid, and with user consent (Autofact-type providers, Registro Civil certificate). Never in bulk. |
| B2B willingness to pay (dealers) | Medium–High | Clear ROI: stock aging and pricing errors cost dealers more than CLP 49.990/month. |
| B2C willingness to pay | Medium | Car purchases are infrequent. One-off reports (CLP 2.990) fit better than subscriptions; Buyer Pro is a short-term pass. |
| Regulatory | Medium | Ley 21.719 (new data-protection law, in force from December 2026) raises the compliance bar; plates and VINs are treated as personal data when linked to owners. |
| LATAM expansion | Medium | Schema is multi-country from day one; each country needs its own data deals and catalogue. |

## Executive overview

**AutoValor AI** is market intelligence for used cars in Chile. Its tagline: *Inteligencia para comprar y vender mejor*. It turns scattered listings into one deduplicated, continuously updated market. For any car it answers three questions: *what is it worth, is this a good deal, and what are the risks?*

| Audience | Core job | Product |
|---|---|---|
| Private buyers | Avoid overpaying and avoid scams | Search with fair-value and deviation, opportunity score, risk flags, negotiation range, AI assistant |
| Private sellers | Price right, sell faster | "¿Cuánto vale mi auto?", market position, days-to-sell indicator |
| Dealers (automotoras) | Price stock, turn inventory, buy well | Inventory valuation, competitor pricing, aging, acquisition opportunities, exports |
| Banks, financieras, insurers | Collateral and residual value | API, bulk portfolio valuation, depreciation curves |

**The moat is the historical database.** Every observed price, price cut, removal (a proxy for a sale) and dealer-reported sale accumulates. After 12–24 months that history cannot be replicated quickly, and it powers depreciation curves, time-to-sell models and transaction-calibrated valuations that competitors relying on one-off asking prices cannot match.

### Key design decisions

1. **Modular monolith** (FastAPI + Celery + PostgreSQL) for the MVP, not microservices. The module boundaries match the 10 required layers, so modules can be split out later.
2. **Statistical engine first** (weighted, adjusted comparables). It is explainable, works with little data, and creates the baseline the ML model must beat.
3. **Asking price ≠ transaction price.** Estimates are labelled *valor de mercado de publicación* until a segment has enough real sale prices to calibrate an ask→sale discount (`valuations.basis`).
4. **Fraud risk is a separate score.** A price 35 % under market raises risk; it does not earn more opportunity points (the price component saturates at −17.5 %).
5. **Provenance on every fact:** verified / declared by seller / inferred / unavailable, stored in the schema and shown in the UI.
6. **The LLM never invents numbers.** It calls tools (search, valuation, comparables, history) and cites what they return. If there is not enough data, it says so.

### Assumptions, dependencies and unavailable integrations

- **Assumption:** at least one of these by MVP launch: (a) Mercado Libre API access with terms that allow storing price history, or (b) 15+ dealer feeds. Otherwise the MVP runs as a dealer-only tool.
- **Dependency:** catalogue of Chilean makes, models and versions. There is no free authoritative source; it is built from SII tables, brand websites and listing text, with manual curation for the 6 launch models.
- **Unavailable (by design):** Facebook Marketplace (no third-party listing API; scraping prohibited by Meta's terms). Bulk Registro Civil ownership data (personal data; available only per plate as a paid certificate). Outstanding fines in bulk.
- **Unavailable until licensed:** Chileautos, Yapo.cl, Autocosmos listings.
- **Technical risk:** version/trim matching from free-text listings. Mitigation: LLM structured extraction + fuzzy catalogue matcher + human review queue.
- **Commercial risk:** portals may see AutoValor as a competitor. Mitigation: position it as a value-added analytics partner (licence fees, lead referrals back to the portal, link-outs).
