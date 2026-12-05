# 10. Data licensing & integration feasibility

**Status as of December 2026, from public knowledge. Every row must be confirmed by reading the current terms and, where needed, by legal counsel before a connector is enabled.** No source below has been contacted.

| Source | What it offers | Access route | Feasibility | Notes and risks |
|---|---|---|---|---|
| **Mercado Libre (Chile)** | Large vehicle classifieds volume, structured attributes | Official developer API (OAuth app registration) | **Conditional (high priority)** | Verify that public item search for the vehicles category is available to third-party apps, the rate limits, and whether the terms allow storing price history and showing derived analytics. Access policies have tightened over time. Link back to the original listing. |
| **Chileautos** | Largest dedicated automotive portal; dealer-heavy | No public API known. Commercial data licence or partnership | **Negotiation required** | Highest-value source. Pitch: analytics partner (licence fee or revenue share, traffic sent back via link-outs, valuation widget for their listings). Scraping is excluded. |
| **Yapo.cl** | General classifieds with a significant private-seller volume | No public API known. Partnership | **Negotiation required** | Private-seller prices fill a gap that dealer feeds leave. |
| **Facebook Marketplace** | Very large private-seller volume | No third-party API for listing search; Meta's terms prohibit automated collection | **Not available** | Excluded. Users may paste the listing text themselves (`/listings/analyze-text`). The URL is not fetched. |
| **Autocosmos** | New-car prices, specs, editorial; some used listings | Partnership / licence | **Medium** | Most useful for the **catalogue** (versions, specs, new-car list prices) rather than for used listings. |
| **Independent dealers** | Inventory with asking prices, and with opt-in, **real sale prices** | Direct feed: DMS export, CSV/XLSX upload, or their website feed with written permission | **High (best early source)** | Value exchange: free or discounted Automotora Pro. Contracts specify data use, aggregation and anonymisation. |
| **SII tasación fiscal** | Annual fiscal values by make/model/version/year (used for permiso de circulación) | Public downloadable tables | **High** | A reference, not a market value. Useful as an ML feature and to detect absurd prices. Matching SII version names to the catalogue needs fuzzy matching and review. |
| **Registro Civil (CAV)** | Certificate per plate: current and past owners, liens, prohibitions | Per-plate paid certificate online; no bulk API | **Per request only** | Personal data. Obtain only on the user's explicit request for a specific car, ideally through a licensed provider. Never bulk-collected. |
| **Autofact or equivalent** | Vehicle history report per plate (owners, accidents, fines, inspections, odometer readings) | Commercial B2B API / reseller agreement | **Medium–High** | Cost per report → priced into the CLP 2.990 report. Licence defines how long results may be stored (`history_reports.expires_at`). |
| **Outstanding fines** | Unpaid fines (multas impagas) | Via the Registro Civil certificate or history providers, per plate | **Per request only** | Not available in bulk. Shown only inside a paid or consented report. |
| **Plantas de revisión técnica** | Inspection status and odometer at inspection | Usually through history providers | **Medium** | Odometer readings are a strong anti-rollback signal. |
| **Banco Central de Chile** | UF and USD exchange rates | Public statistics API (free registration) | **High** | For `fx_rates`; listings priced in UF are converted. |
| **Brand importers' sites** | New-car prices and versions | Public pages; use with permission or manually curated | **Medium** | For the catalogue and `versions.msrp_new`. |

## Coverage scenarios for the MVP

| Scenario | Sources | Estimated share of active used-car supply | Product implication |
|---|---|---|---|
| A · Minimum | Mercado Libre API + 15 dealers | ~25–40 % (assumption) | Valuations solid for popular models; label coverage honestly ("basado en N avisos de X fuentes") |
| B · Target | A + one licensed portal | ~60–80 % | Market-wide indices credible; B2B pitch strong |
| C · Dealer-only | Dealer feeds only | ~10–20 % | Run as a dealer pricing tool first; consumer launch later |

## Rules built into the platform

1. `sources.legal` must be `approved` before `enabled` (database constraint).
2. `license_notes`, `retention_days`, `may_store_photos` and `may_link_out` are enforced by the connector runner and by the API serializers.
3. Synthetic sources carry `is_synthetic = true`, and the UI labels them everywhere.
4. A quarterly terms review is logged in `sources.terms_reviewed_at`.
