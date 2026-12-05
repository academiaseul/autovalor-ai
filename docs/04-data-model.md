# 4. Database design: ERD, schema and provenance

The full DDL is in `db/migrations/0001_core.sql` and `0002_analytics_accounts.sql` (52 tables and views). Reference seeds are in `db/seeds/0001_reference.sql`. Both migrations and the seed were applied successfully to PostgreSQL 16.

## 4.1 Entity-relationship diagram (core)

```mermaid
erDiagram
  COUNTRIES ||--o{ REGIONS : has
  REGIONS ||--o{ COMMUNES : has
  COUNTRIES }o--|| CURRENCIES : uses
  MAKES ||--o{ MODELS : has
  MODELS ||--o{ MODEL_GENERATIONS : has
  MODELS ||--o{ VERSIONS : "has (per country)"
  SOURCES ||--o{ INGESTION_RUNS : runs
  INGESTION_RUNS ||--o{ RAW_RECORDS : stores
  SOURCES ||--o{ LISTINGS : publishes
  VEHICLES ||--o{ LISTINGS : "advertised as"
  VERSIONS ||--o{ LISTINGS : "matched to"
  LISTINGS ||--o{ LISTING_PRICE_HISTORY : "price changes"
  LISTINGS ||--o{ LISTING_STATUS_HISTORY : "status changes"
  LISTINGS ||--o{ ATTRIBUTE_FACTS : "facts with provenance"
  LISTING_CLUSTERS ||--|{ LISTING_CLUSTER_MEMBERS : groups
  LISTINGS ||--o| LISTING_CLUSTER_MEMBERS : "member of"
  VEHICLES ||--o{ HISTORY_REPORTS : "verified history"
  VEHICLES ||--o| VAULT_IDENTIFIERS : "clear VIN/plate (restricted)"
  LISTINGS ||--o{ VALUATIONS : valued
  VALUATION_MODELS ||--o{ VALUATIONS : produces
  VALUATIONS ||--o{ VALUATION_COMPARABLES : uses
  VALUATIONS ||--o{ OPPORTUNITY_SCORES : scored
  VERSIONS ||--o{ FISCAL_VALUATIONS : "SII reference"
  VEHICLES ||--o{ TRANSACTION_PRICES : "sold at"
```

```mermaid
erDiagram
  USERS ||--o{ MEMBERSHIPS : has
  ORGANIZATIONS ||--o{ MEMBERSHIPS : has
  PLANS ||--o{ SUBSCRIPTIONS : "billed as"
  USERS ||--o{ SUBSCRIPTIONS : "individual"
  ORGANIZATIONS ||--o{ SUBSCRIPTIONS : "organisation"
  SUBSCRIPTIONS ||--o{ PAYMENTS : charges
  ORGANIZATIONS ||--o{ API_KEYS : owns
  USERS ||--o{ USAGE_EVENTS : generates
  USERS ||--o{ ALERTS : creates
  ALERTS ||--o{ ALERT_MATCHES : matches
  USERS ||--o{ SAVED_LISTINGS : saves
  USERS ||--o{ REPORTS : buys
  ORGANIZATIONS ||--o{ DEALER_INVENTORY : stocks
  USERS ||--o{ ASSISTANT_CONVERSATIONS : chats
  ASSISTANT_CONVERSATIONS ||--o{ ASSISTANT_MESSAGES : contains
  SOURCES ||--o{ DATA_QUALITY_CHECKS : monitored
```

## 4.2 Table groups

| Group | Tables | Purpose |
|---|---|---|
| Geography & money | `currencies`, `countries`, `regions`, `communes`, `fx_rates` | Multi-country and multi-currency from day one (CLP, CLF/UF, USD, PEN, COP, MXN seeded) |
| Catalogue | `makes`, `make_aliases`, `models`, `model_aliases`, `model_generations`, `versions` | Versions are per **country** (regional specs differ); equipment stored as JSONB |
| Sources | `sources`, `ingestion_runs`, `raw_records` | Legal status, licence limits, retention, synthetic flag; DB constraint blocks enabling unapproved sources |
| Identity | `vehicles`, `vault.vehicle_identifiers` | Physical car; only HMAC hashes of VIN and plate in the main schema |
| Listings | `listings`, `listing_price_history`, `listing_status_history`, `attribute_facts`, view `listing_days_on_market` | Commercial, condition and history data with provenance columns |
| Dedup | `listing_clusters`, `listing_cluster_members`, `dedup_review_queue` | One cluster = one real car on the market |
| Verified data | `history_reports`, `fiscal_valuations`, `transaction_prices` | Third-party history, SII reference, gold labels for ML |
| Analytics | `valuation_models`, `valuations`, `valuation_comparables`, `opportunity_scores`, `market_stats_daily`, `depreciation_curves`, view `listing_current_analytics` | Versioned, append-only, explainable |
| Accounts & billing | `users`, `organizations`, `memberships`, `staff_roles`, `plans`, `subscriptions`, `payments`, `api_keys`, `usage_events` | RBAC, plans, metering, webhook idempotency |
| Product | `alerts`, `alert_matches`, `saved_listings`, `reports`, `dealer_inventory` | Row-level security for tenant data |
| AI & admin | `assistant_conversations`, `assistant_messages`, `data_quality_checks`, `audit_log` | Grounding audit, retention, quality monitoring |

## 4.3 Information provenance

Required: clearly distinguish verified, declared, inferred and unavailable information.

- Enum `provenance` = `verified | seller_declared | inferred | unavailable`.
- Denormalised pairs on `listings` for fast filtering: `mileage_km` + `mileage_prov`, `owners_count` + `owners_prov`, `accident_reported` + `accident_prov`, inspection, restrictions, fines, maintenance.
- Full trail in `attribute_facts` (value, provenance, origin such as `llm_extraction:v3` or `autofact`, confidence, `superseded_at`).
- **Precedence:** verified > seller_declared > inferred. A verified fact never gets overwritten by a lower one. Conflicts (e.g. declared 1 owner, verified 3) are kept and raised as a risk flag.
- In the UI, every such field carries a badge: **Verificado**, **Declarado por vendedor**, **Inferido** or **No disponible**.

## 4.4 Analytical fields required by the brief, and where they live

| Required field | Location |
|---|---|
| Estimated market value, range | `valuations.estimate`, `p10…p90` |
| Market price deviation | `valuations.deviation_pct` |
| Depreciation rate | `depreciation_curves.annual_rate`, `km_rate_10k` |
| Market demand indicators | `market_stats_daily` (active, new, removed, median days on market, price cuts) |
| Opportunity score | `opportunity_scores.score`, `band`, `components` |
| Valuation confidence | `valuations.confidence` |
| Last updated | `valuations.computed_at`, `listings.updated_at` |
| Days on market | view `listing_days_on_market` (computed, never stale) |
| Historical price changes | `listing_price_history` |

## 4.5 Scaling notes

- Partition `listing_price_history`, `usage_events` and `assistant_messages` by month once they pass about 50M rows.
- `market_stats_daily` is the only source for dashboards (no full scans on page load).
- A read replica serves search and dashboards from Phase 2.
- PostGIS can be added for radius search; the MVP uses commune and region.
