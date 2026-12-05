-- =====================================================================
-- AutoValor AI — Migration 0001: core schema
-- PostgreSQL 15+  (tested on 16)
--
-- Conventions
--   * UUID primary keys (gen_random_uuid) except small reference tables.
--   * Money = numeric(16,2) + currency_code. CLP is stored with .00.
--   * Every vehicle attribute that can come from different places carries
--     a provenance value: verified | seller_declared | inferred | unavailable.
--   * Personal identifiers (plate, VIN) are stored ONLY as keyed hashes in
--     the main schema; clear values live in the restricted `vault` schema.
--   * Timestamps are timestamptz, UTC.
-- =====================================================================

BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS unaccent;

CREATE SCHEMA IF NOT EXISTS vault;   -- restricted: clear-text identifiers

-- ---------------------------------------------------------------------
-- Enumerations
-- ---------------------------------------------------------------------
CREATE TYPE provenance AS ENUM ('verified', 'seller_declared', 'inferred', 'unavailable');
CREATE TYPE seller_kind AS ENUM ('private', 'dealer', 'brand_dealer', 'auction', 'unknown');
CREATE TYPE listing_status AS ENUM ('active', 'paused', 'sold_reported', 'removed', 'expired', 'unknown');
CREATE TYPE fuel_kind AS ENUM ('gasoline', 'diesel', 'hybrid', 'phev', 'electric', 'lpg', 'cng', 'other');
CREATE TYPE transmission_kind AS ENUM ('manual', 'automatic', 'cvt', 'dct', 'amt', 'other');
CREATE TYPE drivetrain_kind AS ENUM ('fwd', 'rwd', 'awd', '4x4', '4x2', 'other');
CREATE TYPE body_kind AS ENUM ('hatchback', 'sedan', 'suv', 'crossover', 'pickup', 'van', 'coupe',
                               'convertible', 'wagon', 'minivan', 'truck', 'other');
CREATE TYPE access_method AS ENUM ('official_api', 'licensed_feed', 'partner_upload',
                                   'permitted_crawl', 'public_dataset', 'user_submitted', 'manual');
CREATE TYPE legal_status AS ENUM ('approved', 'pending_review', 'negotiating', 'rejected', 'suspended');

-- ---------------------------------------------------------------------
-- Geography, currency, language (multi-country from day one)
-- ---------------------------------------------------------------------
CREATE TABLE currencies (
    code        char(3) PRIMARY KEY,            -- ISO 4217
    name        text NOT NULL,
    minor_units smallint NOT NULL DEFAULT 2
);

CREATE TABLE countries (
    code            char(2) PRIMARY KEY,         -- ISO 3166-1 alpha-2
    name            text NOT NULL,
    currency_code   char(3) NOT NULL REFERENCES currencies(code),
    default_locale  text NOT NULL,               -- e.g. es-CL
    timezone        text NOT NULL,
    plate_regex     text,                        -- validation for national plates
    active          boolean NOT NULL DEFAULT false
);

CREATE TABLE regions (
    id            serial PRIMARY KEY,
    country_code  char(2) NOT NULL REFERENCES countries(code),
    code          text NOT NULL,                 -- CL: 'RM', 'V', 'VIII' ...
    name          text NOT NULL,
    sort_order    smallint,
    UNIQUE (country_code, code)
);

CREATE TABLE communes (
    id         serial PRIMARY KEY,
    region_id  int NOT NULL REFERENCES regions(id),
    code       text,                             -- CUT code in Chile
    name       text NOT NULL,
    lat        numeric(9,6),
    lon        numeric(9,6),
    UNIQUE (region_id, name)
);

CREATE TABLE fx_rates (
    rate_date      date NOT NULL,
    base_currency  char(3) NOT NULL REFERENCES currencies(code),
    quote_currency char(3) NOT NULL REFERENCES currencies(code),
    rate           numeric(20,8) NOT NULL CHECK (rate > 0),
    source         text NOT NULL,                -- e.g. 'Banco Central de Chile'
    PRIMARY KEY (rate_date, base_currency, quote_currency)
);

-- ---------------------------------------------------------------------
-- Vehicle catalogue (make → model → generation → version/trim)
-- Regional specs: a version can differ per country (engine, equipment).
-- ---------------------------------------------------------------------
CREATE TABLE makes (
    id        serial PRIMARY KEY,
    name      text NOT NULL UNIQUE,
    slug      text NOT NULL UNIQUE
);

CREATE TABLE make_aliases (
    alias     text PRIMARY KEY,                  -- lowercase, unaccented ('vw', 'volkswagen')
    make_id   int NOT NULL REFERENCES makes(id)
);

CREATE TABLE models (
    id         serial PRIMARY KEY,
    make_id    int NOT NULL REFERENCES makes(id),
    name       text NOT NULL,
    slug       text NOT NULL,
    body       body_kind NOT NULL DEFAULT 'other',
    segment    text,                             -- 'SUV-C', 'B-hatch', 'pickup-mid'
    UNIQUE (make_id, slug)
);

CREATE TABLE model_aliases (
    alias     text PRIMARY KEY,
    model_id  int NOT NULL REFERENCES models(id)
);

CREATE TABLE model_generations (
    id          serial PRIMARY KEY,
    model_id    int NOT NULL REFERENCES models(id),
    name        text NOT NULL,                   -- 'XA50', 'KF (2nd gen)'
    year_from   smallint NOT NULL,
    year_to     smallint,                        -- null = current
    CHECK (year_to IS NULL OR year_to >= year_from)
);

CREATE TABLE versions (
    id               serial PRIMARY KEY,
    model_id         int NOT NULL REFERENCES models(id),
    generation_id    int REFERENCES model_generations(id),
    country_code     char(2) NOT NULL REFERENCES countries(code),
    name             text NOT NULL,              -- 'Limited 2.5 AWD AT'
    trim_level       text,                       -- normalised trim: 'base','mid','top'
    engine_cc        int CHECK (engine_cc IS NULL OR engine_cc BETWEEN 50 AND 10000),
    power_hp         int,
    fuel             fuel_kind,
    transmission     transmission_kind,
    drivetrain       drivetrain_kind,
    doors            smallint,
    year_from        smallint,
    year_to          smallint,
    equipment        jsonb NOT NULL DEFAULT '{}'::jsonb,  -- {"sunroof":true,"adas":true,...}
    msrp_new         numeric(16,2),              -- list price new, if known
    msrp_currency    char(3) REFERENCES currencies(code),
    UNIQUE (model_id, country_code, name, year_from)
);
CREATE INDEX versions_name_trgm ON versions USING gin (name gin_trgm_ops);

-- ---------------------------------------------------------------------
-- Data sources, licensing and ingestion runs
-- ---------------------------------------------------------------------
CREATE TABLE sources (
    id                 serial PRIMARY KEY,
    code               text NOT NULL UNIQUE,     -- 'mercadolibre_cl', 'demo_synthetic'
    name               text NOT NULL,
    country_code       char(2) REFERENCES countries(code),
    access             access_method NOT NULL,
    legal              legal_status NOT NULL DEFAULT 'pending_review',
    terms_url          text,
    terms_reviewed_at  date,
    license_notes      text,                     -- what we may store / show / for how long
    may_store_photos   boolean NOT NULL DEFAULT false,
    may_link_out       boolean NOT NULL DEFAULT true,
    retention_days     int,                      -- null = no explicit limit
    rate_limit_per_min int,
    is_synthetic       boolean NOT NULL DEFAULT false,
    enabled            boolean NOT NULL DEFAULT false,
    created_at         timestamptz NOT NULL DEFAULT now(),
    -- A connector cannot be enabled unless legally approved.
    CHECK (NOT enabled OR legal = 'approved')
);

CREATE TABLE ingestion_runs (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id       int NOT NULL REFERENCES sources(id),
    started_at      timestamptz NOT NULL DEFAULT now(),
    finished_at     timestamptz,
    status          text NOT NULL DEFAULT 'running'
                    CHECK (status IN ('running','succeeded','partial','failed')),
    cursor_from     text,                        -- incremental cursor (updated_since, page token)
    cursor_to       text,
    fetched         int NOT NULL DEFAULT 0,
    new_listings    int NOT NULL DEFAULT 0,
    updated         int NOT NULL DEFAULT 0,
    unchanged       int NOT NULL DEFAULT 0,
    rejected        int NOT NULL DEFAULT 0,
    http_requests   int NOT NULL DEFAULT 0,
    error_summary   text
);
CREATE INDEX ingestion_runs_source_started ON ingestion_runs (source_id, started_at DESC);

-- Raw payloads are kept (as references to object storage) for reprocessing.
CREATE TABLE raw_records (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id          uuid NOT NULL REFERENCES ingestion_runs(id),
    source_id       int NOT NULL REFERENCES sources(id),
    external_id     text NOT NULL,
    content_hash    bytea NOT NULL,              -- sha256 of canonical payload, skips unchanged
    object_key      text NOT NULL,               -- s3://bucket/raw/<source>/<date>/<id>.json
    fetched_at      timestamptz NOT NULL DEFAULT now(),
    parse_status    text NOT NULL DEFAULT 'pending'
                    CHECK (parse_status IN ('pending','parsed','rejected','error')),
    parse_errors    jsonb
);
CREATE INDEX raw_records_source_ext ON raw_records (source_id, external_id, fetched_at DESC);

-- ---------------------------------------------------------------------
-- Physical vehicles (identity) — a vehicle can appear in many listings
-- ---------------------------------------------------------------------
CREATE TABLE vehicles (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    country_code       char(2) NOT NULL REFERENCES countries(code),
    vin_hash           bytea,                    -- HMAC-SHA256(vin, pepper); never the VIN itself
    plate_hash         bytea,                    -- HMAC-SHA256(normalised plate, pepper)
    make_id            int REFERENCES makes(id),
    model_id           int REFERENCES models(id),
    version_id         int REFERENCES versions(id),
    manufacture_year   smallint CHECK (manufacture_year BETWEEN 1950 AND 2100),
    model_year         smallint CHECK (model_year BETWEEN 1950 AND 2101),
    color              text,
    identity_confidence numeric(4,3) NOT NULL DEFAULT 0 CHECK (identity_confidence BETWEEN 0 AND 1),
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX vehicles_vin_hash_uq   ON vehicles (vin_hash)   WHERE vin_hash IS NOT NULL;
CREATE UNIQUE INDEX vehicles_plate_hash_uq ON vehicles (country_code, plate_hash) WHERE plate_hash IS NOT NULL;
CREATE INDEX vehicles_model_year ON vehicles (model_id, model_year);

-- Restricted clear-text identifiers (only the history-check worker role can read)
CREATE TABLE vault.vehicle_identifiers (
    vehicle_id   uuid PRIMARY KEY REFERENCES vehicles(id) ON DELETE CASCADE,
    vin          text,
    plate        text,
    stored_at    timestamptz NOT NULL DEFAULT now(),
    legal_basis  text NOT NULL                   -- why we hold it (e.g. user-requested report)
);

-- ---------------------------------------------------------------------
-- Listings (one row per advertisement per source)
-- ---------------------------------------------------------------------
CREATE TABLE listings (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id           int NOT NULL REFERENCES sources(id),
    external_id         text NOT NULL,
    vehicle_id          uuid REFERENCES vehicles(id),
    country_code        char(2) NOT NULL REFERENCES countries(code),
    url                 text,
    title               text,
    description         text,                    -- subject to source licence/retention
    status              listing_status NOT NULL DEFAULT 'active',

    -- normalised identification
    make_id             int REFERENCES makes(id),
    model_id            int REFERENCES models(id),
    version_id          int REFERENCES versions(id),
    version_raw         text,
    version_match_score numeric(4,3),
    manufacture_year    smallint,
    model_year          smallint,
    body                body_kind,
    engine_cc           int,
    fuel                fuel_kind,
    transmission        transmission_kind,
    drivetrain          drivetrain_kind,
    color               text,

    -- commercial
    currency_code       char(3) NOT NULL REFERENCES currencies(code),
    price_current       numeric(16,2) CHECK (price_current IS NULL OR price_current > 0),
    price_original      numeric(16,2) CHECK (price_original IS NULL OR price_original > 0),
    price_is_negotiable boolean,
    published_at        timestamptz,             -- as reported by source
    first_seen_at       timestamptz NOT NULL DEFAULT now(),
    last_seen_at        timestamptz NOT NULL DEFAULT now(),
    removed_at          timestamptz,
    seller_kind         seller_kind NOT NULL DEFAULT 'unknown',
    seller_ref          text,                    -- source-side seller id (hashed if personal)
    dealer_org_id       uuid,                    -- FK added in 0002 (organizations)
    region_id           int REFERENCES regions(id),
    commune_id          int REFERENCES communes(id),

    -- condition / history with provenance
    mileage_km          int CHECK (mileage_km IS NULL OR mileage_km BETWEEN 0 AND 2000000),
    mileage_prov        provenance NOT NULL DEFAULT 'unavailable',
    owners_count        smallint CHECK (owners_count IS NULL OR owners_count BETWEEN 0 AND 30),
    owners_prov         provenance NOT NULL DEFAULT 'unavailable',
    accident_reported   boolean,
    accident_prov       provenance NOT NULL DEFAULT 'unavailable',
    maintenance_records boolean,
    maintenance_prov    provenance NOT NULL DEFAULT 'unavailable',
    inspection_valid_until date,                 -- revisión técnica
    inspection_prov     provenance NOT NULL DEFAULT 'unavailable',
    has_legal_restrictions boolean,              -- prenda / prohibición / embargo
    restrictions_prov   provenance NOT NULL DEFAULT 'unavailable',
    has_outstanding_fines boolean,
    fines_prov          provenance NOT NULL DEFAULT 'unavailable',
    history_status      text NOT NULL DEFAULT 'not_checked'
                        CHECK (history_status IN ('not_checked','pending','verified_clean',
                                                  'verified_issues','unavailable')),

    photo_count         smallint NOT NULL DEFAULT 0,
    photo_phashes       bytea[],                 -- perceptual hashes for dedup / fraud
    data_quality        numeric(4,3) NOT NULL DEFAULT 0 CHECK (data_quality BETWEEN 0 AND 1),
    cluster_id          uuid,                    -- FK below (dedup cluster)
    search_vector       tsvector,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),

    UNIQUE (source_id, external_id),
    CHECK (removed_at IS NULL OR removed_at >= first_seen_at)
);
CREATE INDEX listings_active_model ON listings (model_id, model_year, price_current) WHERE status = 'active';
CREATE INDEX listings_region       ON listings (region_id) WHERE status = 'active';
CREATE INDEX listings_last_seen    ON listings (last_seen_at);
CREATE INDEX listings_cluster      ON listings (cluster_id);
CREATE INDEX listings_search       ON listings USING gin (search_vector);
CREATE INDEX listings_title_trgm   ON listings USING gin (title gin_trgm_ops);

-- Days on market is derived, never stored stale.
CREATE VIEW listing_days_on_market AS
SELECT l.id AS listing_id,
       GREATEST(0, EXTRACT(day FROM (COALESCE(l.removed_at, now())
                 - COALESCE(l.published_at, l.first_seen_at))))::int AS days_on_market
FROM listings l;

-- Full history of observed prices (append-only; one row per change)
CREATE TABLE listing_price_history (
    id            bigserial PRIMARY KEY,
    listing_id    uuid NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
    observed_at   timestamptz NOT NULL DEFAULT now(),
    price         numeric(16,2) NOT NULL CHECK (price > 0),
    currency_code char(3) NOT NULL REFERENCES currencies(code),
    run_id        uuid REFERENCES ingestion_runs(id)
);
CREATE INDEX lph_listing_time ON listing_price_history (listing_id, observed_at);

-- Status changes (active → removed etc.) are the main proxy for "sold"
CREATE TABLE listing_status_history (
    id           bigserial PRIMARY KEY,
    listing_id   uuid NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
    observed_at  timestamptz NOT NULL DEFAULT now(),
    status       listing_status NOT NULL
);

-- Fine-grained attribute facts with full provenance (audit trail behind the
-- denormalised columns above; the LLM extractor writes 'inferred' facts here).
CREATE TABLE attribute_facts (
    id            bigserial PRIMARY KEY,
    listing_id    uuid REFERENCES listings(id) ON DELETE CASCADE,
    vehicle_id    uuid REFERENCES vehicles(id) ON DELETE CASCADE,
    attribute     text NOT NULL,                 -- 'mileage_km', 'owners_count', 'equipment.sunroof'
    value         jsonb NOT NULL,
    prov          provenance NOT NULL,
    origin        text NOT NULL,                 -- 'source_field', 'llm_extraction:v3', 'autofact', 'cav'
    confidence    numeric(4,3) CHECK (confidence BETWEEN 0 AND 1),
    observed_at   timestamptz NOT NULL DEFAULT now(),
    superseded_at timestamptz,
    CHECK (listing_id IS NOT NULL OR vehicle_id IS NOT NULL)
);
CREATE INDEX attribute_facts_listing ON attribute_facts (listing_id, attribute) WHERE superseded_at IS NULL;

-- ---------------------------------------------------------------------
-- Deduplication: one cluster = one real car on the market
-- ---------------------------------------------------------------------
CREATE TABLE listing_clusters (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    vehicle_id         uuid REFERENCES vehicles(id),
    canonical_listing  uuid REFERENCES listings(id),
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE listing_cluster_members (
    cluster_id   uuid NOT NULL REFERENCES listing_clusters(id) ON DELETE CASCADE,
    listing_id   uuid NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
    match_method text NOT NULL CHECK (match_method IN ('vin','plate','photo_phash','attribute_blocking',
                                                       'seller_same_ad','manual')),
    match_score  numeric(4,3) NOT NULL CHECK (match_score BETWEEN 0 AND 1),
    decided_by   text NOT NULL DEFAULT 'auto',   -- 'auto' | admin user id
    created_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (cluster_id, listing_id),
    UNIQUE (listing_id)
);
ALTER TABLE listings ADD CONSTRAINT listings_cluster_fk
    FOREIGN KEY (cluster_id) REFERENCES listing_clusters(id) ON DELETE SET NULL;

-- Candidate pairs below auto-merge threshold go to a human review queue.
CREATE TABLE dedup_review_queue (
    id           bigserial PRIMARY KEY,
    listing_a    uuid NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
    listing_b    uuid NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
    score        numeric(4,3) NOT NULL,
    evidence     jsonb NOT NULL,
    status       text NOT NULL DEFAULT 'open' CHECK (status IN ('open','merged','rejected')),
    created_at   timestamptz NOT NULL DEFAULT now(),
    CHECK (listing_a < listing_b),
    UNIQUE (listing_a, listing_b)
);

-- ---------------------------------------------------------------------
-- Vehicle history (third-party verified) and fiscal valuations
-- ---------------------------------------------------------------------
CREATE TABLE history_reports (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    vehicle_id       uuid NOT NULL REFERENCES vehicles(id) ON DELETE CASCADE,
    provider         text NOT NULL,              -- 'autofact', 'registro_civil_cav'
    requested_by     uuid,                       -- user who paid/consented (FK in 0002)
    retrieved_at     timestamptz NOT NULL DEFAULT now(),
    expires_at       timestamptz,                -- per provider licence
    owners_count     smallint,
    accidents_count  smallint,
    has_restrictions boolean,                    -- prendas, prohibiciones, embargos
    has_fines        boolean,
    inspection_valid_until date,
    odometer_readings jsonb,                     -- [{"date":"2023-04-01","km":51230,"origin":"PRT"}]
    report_object_key text,                      -- full PDF/JSON in object storage
    summary          jsonb NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX history_reports_vehicle ON history_reports (vehicle_id, retrieved_at DESC);

-- SII tasación fiscal (public annual tables) — reference, not market value
CREATE TABLE fiscal_valuations (
    id             bigserial PRIMARY KEY,
    country_code   char(2) NOT NULL REFERENCES countries(code),
    tax_year       smallint NOT NULL,
    source_code    text NOT NULL,                -- SII internal code
    make_raw       text NOT NULL,
    model_raw      text NOT NULL,
    version_raw    text,
    model_year     smallint NOT NULL,
    version_id     int REFERENCES versions(id),  -- matched by catalogue matcher
    amount         numeric(16,2) NOT NULL,
    currency_code  char(3) NOT NULL REFERENCES currencies(code),
    UNIQUE (country_code, tax_year, source_code, model_year)
);

-- Real transaction prices (dealer-reported or partner) — gold labels for ML
CREATE TABLE transaction_prices (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    vehicle_id     uuid REFERENCES vehicles(id),
    listing_id     uuid REFERENCES listings(id),
    version_id     int REFERENCES versions(id),
    model_year     smallint NOT NULL,
    mileage_km     int,
    region_id      int REFERENCES regions(id),
    sold_at        date NOT NULL,
    price          numeric(16,2) NOT NULL CHECK (price > 0),
    currency_code  char(3) NOT NULL REFERENCES currencies(code),
    reported_by    text NOT NULL,                -- 'dealer:<org>', 'partner:<code>'
    verification   provenance NOT NULL
);

COMMIT;
