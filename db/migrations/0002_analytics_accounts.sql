-- =====================================================================
-- AutoValor AI — Migration 0002: analytics, accounts, billing, alerts,
-- dealer inventory, AI assistant, admin / data quality.
-- =====================================================================

BEGIN;

-- ---------------------------------------------------------------------
-- Valuations (versioned; never overwritten — new row per recalculation)
-- ---------------------------------------------------------------------
CREATE TABLE valuation_models (
    id            serial PRIMARY KEY,
    code          text NOT NULL UNIQUE,          -- 'stat-comps-v1', 'catboost-2027-03'
    kind          text NOT NULL CHECK (kind IN ('statistical','ml','hybrid')),
    params        jsonb NOT NULL DEFAULT '{}'::jsonb,
    metrics       jsonb,                         -- {"mae":..., "mdape":..., "coverage_p10_p90":...}
    trained_until date,
    deployed_at   timestamptz,
    retired_at    timestamptz
);

CREATE TABLE valuations (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    listing_id        uuid REFERENCES listings(id) ON DELETE CASCADE,
    request_spec      jsonb,                     -- for "¿cuánto vale mi auto?" (no listing)
    model_id          int NOT NULL REFERENCES valuation_models(id),
    computed_at       timestamptz NOT NULL DEFAULT now(),
    currency_code     char(3) NOT NULL REFERENCES currencies(code),
    -- What is estimated: asking-price market value unless calibrated with transactions
    basis             text NOT NULL DEFAULT 'asking_market'
                      CHECK (basis IN ('asking_market','transaction_calibrated')),
    estimate          numeric(16,2) NOT NULL,
    p10               numeric(16,2),
    p25               numeric(16,2),
    p75               numeric(16,2),
    p90               numeric(16,2),
    comps_count       int NOT NULL DEFAULT 0,
    comps_effective   numeric(8,2),              -- Kish effective sample size
    confidence        smallint NOT NULL CHECK (confidence BETWEEN 0 AND 100),
    deviation_pct     numeric(7,2),              -- (asking - estimate) / estimate * 100
    adjustments       jsonb NOT NULL DEFAULT '{}'::jsonb,  -- explainability payload
    CHECK (listing_id IS NOT NULL OR request_spec IS NOT NULL),
    CHECK (p10 IS NULL OR p90 IS NULL OR p10 <= p90)
);
CREATE INDEX valuations_listing_latest ON valuations (listing_id, computed_at DESC);

CREATE TABLE valuation_comparables (
    valuation_id   uuid NOT NULL REFERENCES valuations(id) ON DELETE CASCADE,
    listing_id     uuid NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
    weight         numeric(8,5) NOT NULL,
    raw_price      numeric(16,2) NOT NULL,
    adjusted_price numeric(16,2) NOT NULL,
    adjustments    jsonb NOT NULL,               -- {"year":1.04,"km":0.98,"version":1.0,"region":1.0}
    PRIMARY KEY (valuation_id, listing_id)
);

CREATE TABLE opportunity_scores (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    listing_id     uuid NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
    valuation_id   uuid NOT NULL REFERENCES valuations(id) ON DELETE CASCADE,
    computed_at    timestamptz NOT NULL DEFAULT now(),
    score          smallint NOT NULL CHECK (score BETWEEN 0 AND 100),
    band           text NOT NULL CHECK (band IN ('exceptional','attractive','fair','expensive',
                                                 'poor','insufficient_data','risk_review')),
    components     jsonb NOT NULL,               -- per-factor sub-scores and weights
    fraud_risk     smallint NOT NULL CHECK (fraud_risk BETWEEN 0 AND 100),  -- kept separate
    fraud_signals  text[] NOT NULL DEFAULT '{}',
    scoring_version text NOT NULL
);
CREATE INDEX opp_latest ON opportunity_scores (listing_id, computed_at DESC);
CREATE INDEX opp_rank   ON opportunity_scores (score DESC) WHERE band IN ('exceptional','attractive');

-- Segment aggregates for dashboards and depreciation curves
CREATE TABLE market_stats_daily (
    stat_date       date NOT NULL,
    country_code    char(2) NOT NULL REFERENCES countries(code),
    model_id        int REFERENCES models(id),
    model_year      smallint,
    region_id       int REFERENCES regions(id),
    active_count    int NOT NULL,
    new_count       int NOT NULL,
    removed_count   int NOT NULL,
    median_price    numeric(16,2),
    p25_price       numeric(16,2),
    p75_price       numeric(16,2),
    median_km       int,
    median_dom      int,                         -- days on market
    price_cuts      int NOT NULL DEFAULT 0,
    currency_code   char(3) NOT NULL REFERENCES currencies(code)
);
CREATE UNIQUE INDEX market_stats_daily_uq ON market_stats_daily
    (stat_date, country_code, COALESCE(model_id,0), COALESCE(model_year,0), COALESCE(region_id,0));

CREATE TABLE depreciation_curves (
    model_id      int NOT NULL REFERENCES models(id),
    country_code  char(2) NOT NULL REFERENCES countries(code),
    fitted_at     date NOT NULL,
    annual_rate   numeric(6,4) NOT NULL,         -- e.g. 0.0850 = 8.5 %/year
    km_rate_10k   numeric(6,4) NOT NULL,         -- price change per +10.000 km
    n_obs         int NOT NULL,
    PRIMARY KEY (model_id, country_code, fitted_at)
);

-- ---------------------------------------------------------------------
-- Accounts, organisations, roles (auth handled by Supabase Auth; we map ids)
-- ---------------------------------------------------------------------
CREATE TABLE organizations (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name          text NOT NULL,
    kind          text NOT NULL CHECK (kind IN ('dealer','financial','insurer','enterprise','internal')),
    rut           text,                          -- Chilean tax id of the company
    country_code  char(2) NOT NULL REFERENCES countries(code),
    created_at    timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE listings ADD CONSTRAINT listings_dealer_fk
    FOREIGN KEY (dealer_org_id) REFERENCES organizations(id) ON DELETE SET NULL;

CREATE TABLE users (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    auth_user_id   uuid NOT NULL UNIQUE,         -- Supabase auth.users.id
    email          text NOT NULL UNIQUE,
    display_name   text,
    locale         text NOT NULL DEFAULT 'es-CL',
    country_code   char(2) NOT NULL DEFAULT 'CL' REFERENCES countries(code),
    marketing_opt_in boolean NOT NULL DEFAULT false,
    created_at     timestamptz NOT NULL DEFAULT now(),
    deleted_at     timestamptz                   -- soft delete → hard purge job after 30 days
);
ALTER TABLE history_reports ADD CONSTRAINT history_reports_user_fk
    FOREIGN KEY (requested_by) REFERENCES users(id) ON DELETE SET NULL;

CREATE TABLE memberships (
    user_id   uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    org_id    uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    role      text NOT NULL CHECK (role IN ('owner','admin','analyst','viewer')),
    PRIMARY KEY (user_id, org_id)
);

-- Platform-level roles (staff)
CREATE TABLE staff_roles (
    user_id  uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    role     text NOT NULL CHECK (role IN ('superadmin','data_ops','support','analyst'))
);

-- ---------------------------------------------------------------------
-- Plans, subscriptions, payments, usage metering
-- ---------------------------------------------------------------------
CREATE TABLE plans (
    code             text PRIMARY KEY,           -- 'free','report_single','buyer_pro','dealer_pro','enterprise','api'
    name             text NOT NULL,
    audience         text NOT NULL CHECK (audience IN ('individual','organization')),
    billing          text NOT NULL CHECK (billing IN ('free','one_off','monthly','usage','custom')),
    price            numeric(16,2) NOT NULL DEFAULT 0,
    currency_code    char(3) NOT NULL REFERENCES currencies(code),
    limits           jsonb NOT NULL,             -- {"valuations_per_day":3,"alerts":1,"assistant_msgs_per_day":5,...}
    features         text[] NOT NULL DEFAULT '{}',
    active           boolean NOT NULL DEFAULT true
);

CREATE TABLE subscriptions (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id            uuid REFERENCES users(id) ON DELETE CASCADE,
    org_id             uuid REFERENCES organizations(id) ON DELETE CASCADE,
    plan_code          text NOT NULL REFERENCES plans(code),
    status             text NOT NULL CHECK (status IN ('trialing','active','past_due','canceled','expired')),
    provider           text NOT NULL CHECK (provider IN ('flow','mercadopago','manual')),
    provider_ref       text,                     -- subscription id at Flow / Mercado Pago
    current_period_end timestamptz,
    created_at         timestamptz NOT NULL DEFAULT now(),
    canceled_at        timestamptz,
    CHECK ((user_id IS NULL) <> (org_id IS NULL))
);
CREATE INDEX subscriptions_owner ON subscriptions (COALESCE(user_id, org_id), status);

CREATE TABLE payments (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    subscription_id uuid REFERENCES subscriptions(id),
    user_id        uuid REFERENCES users(id),
    org_id         uuid REFERENCES organizations(id),
    purpose        text NOT NULL CHECK (purpose IN ('subscription','single_report','api_usage')),
    amount         numeric(16,2) NOT NULL CHECK (amount >= 0),
    currency_code  char(3) NOT NULL REFERENCES currencies(code),
    provider       text NOT NULL,
    provider_ref   text NOT NULL,
    status         text NOT NULL CHECK (status IN ('pending','paid','failed','refunded')),
    dte_folio      text,                         -- boleta/factura electrónica SII
    created_at     timestamptz NOT NULL DEFAULT now(),
    UNIQUE (provider, provider_ref)              -- webhook idempotency
);

CREATE TABLE api_keys (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id        uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    prefix        text NOT NULL UNIQUE,          -- shown to user: 'av_live_3f9a'
    key_hash      bytea NOT NULL,                -- sha256(secret); secret shown once
    scopes        text[] NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    last_used_at  timestamptz,
    revoked_at    timestamptz
);

CREATE TABLE usage_events (
    id          bigserial PRIMARY KEY,
    user_id     uuid REFERENCES users(id) ON DELETE SET NULL,
    org_id      uuid REFERENCES organizations(id) ON DELETE SET NULL,
    api_key_id  uuid REFERENCES api_keys(id) ON DELETE SET NULL,
    kind        text NOT NULL,                   -- 'valuation','report','assistant_msg','api_call','export'
    units       int NOT NULL DEFAULT 1,
    cost_usd    numeric(10,5),                   -- internal cost (LLM tokens etc.)
    occurred_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX usage_events_owner_time ON usage_events (COALESCE(org_id, user_id), kind, occurred_at);

-- ---------------------------------------------------------------------
-- Saved items, alerts, reports
-- ---------------------------------------------------------------------
CREATE TABLE saved_listings (
    user_id     uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    listing_id  uuid NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
    note        text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, listing_id)
);

CREATE TABLE alerts (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name            text NOT NULL,
    criteria        jsonb NOT NULL,              -- {"model_ids":[..],"year_min":2018,"price_max":15000000,
                                                 --  "km_max":90000,"deviation_max_pct":-8,"min_score":75}
    channels        text[] NOT NULL DEFAULT '{email}',   -- email | push | whatsapp (opt-in)
    frequency       text NOT NULL DEFAULT 'instant' CHECK (frequency IN ('instant','daily','weekly')),
    active          boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    last_sent_at    timestamptz
);

CREATE TABLE alert_matches (
    alert_id    uuid NOT NULL REFERENCES alerts(id) ON DELETE CASCADE,
    listing_id  uuid NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
    matched_at  timestamptz NOT NULL DEFAULT now(),
    notified_at timestamptz,
    PRIMARY KEY (alert_id, listing_id)           -- never notify twice for the same car
);

CREATE TABLE reports (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       uuid REFERENCES users(id) ON DELETE SET NULL,
    org_id        uuid REFERENCES organizations(id) ON DELETE SET NULL,
    listing_id    uuid REFERENCES listings(id) ON DELETE SET NULL,
    valuation_id  uuid REFERENCES valuations(id),
    payment_id    uuid REFERENCES payments(id),
    object_key    text NOT NULL,                 -- PDF in object storage
    created_at    timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- Dealer inventory (B2B)
-- ---------------------------------------------------------------------
CREATE TABLE dealer_inventory (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id           uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    listing_id       uuid REFERENCES listings(id) ON DELETE SET NULL,  -- linked public ad, if any
    stock_number     text,
    version_id       int REFERENCES versions(id),
    model_year       smallint NOT NULL,
    mileage_km       int,
    acquired_at      date NOT NULL,
    acquisition_cost numeric(16,2) NOT NULL,
    reconditioning_cost numeric(16,2) NOT NULL DEFAULT 0,
    list_price       numeric(16,2),
    sold_at          date,
    sold_price       numeric(16,2),              -- feeds transaction_prices with consent
    currency_code    char(3) NOT NULL REFERENCES currencies(code),
    share_sales_data boolean NOT NULL DEFAULT false,
    UNIQUE (org_id, stock_number)
);

-- ---------------------------------------------------------------------
-- AI assistant (conversation log with retention + grounding audit)
-- ---------------------------------------------------------------------
CREATE TABLE assistant_conversations (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     uuid REFERENCES users(id) ON DELETE CASCADE,
    started_at  timestamptz NOT NULL DEFAULT now(),
    purge_after timestamptz NOT NULL DEFAULT (now() + interval '90 days')
);

CREATE TABLE assistant_messages (
    id              bigserial PRIMARY KEY,
    conversation_id uuid NOT NULL REFERENCES assistant_conversations(id) ON DELETE CASCADE,
    role            text NOT NULL CHECK (role IN ('user','assistant','tool')),
    content         text NOT NULL,
    tool_calls      jsonb,                       -- which engine endpoints grounded the answer
    cited_ids       uuid[],                      -- listings / valuations referenced
    model           text,
    input_tokens    int,
    output_tokens   int,
    created_at      timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- Admin: data quality, connector health, audit
-- ---------------------------------------------------------------------
CREATE TABLE data_quality_checks (
    id          bigserial PRIMARY KEY,
    run_at      timestamptz NOT NULL DEFAULT now(),
    source_id   int REFERENCES sources(id),
    check_code  text NOT NULL,                   -- 'price_null_rate','version_match_rate','dup_rate'
    value       numeric NOT NULL,
    threshold   numeric,
    passed      boolean NOT NULL,
    details     jsonb
);
CREATE INDEX dq_source_time ON data_quality_checks (source_id, check_code, run_at DESC);

CREATE TABLE audit_log (
    id          bigserial PRIMARY KEY,
    at          timestamptz NOT NULL DEFAULT now(),
    actor_user  uuid REFERENCES users(id) ON DELETE SET NULL,
    actor_kind  text NOT NULL CHECK (actor_kind IN ('user','staff','system','api_key')),
    action      text NOT NULL,                   -- 'vault.read', 'dedup.merge', 'source.enable'
    target      text,
    ip          inet,
    details     jsonb
);

-- ---------------------------------------------------------------------
-- Convenience view: the "current" analytic state of each active listing
-- ---------------------------------------------------------------------
CREATE VIEW listing_current_analytics AS
SELECT l.id AS listing_id,
       v.estimate, v.p10, v.p25, v.p75, v.p90, v.confidence, v.deviation_pct, v.basis,
       v.comps_count, v.computed_at AS valued_at,
       o.score AS opportunity_score, o.band, o.fraud_risk, o.fraud_signals
FROM listings l
LEFT JOIN LATERAL (SELECT * FROM valuations x WHERE x.listing_id = l.id
                   ORDER BY x.computed_at DESC LIMIT 1) v ON true
LEFT JOIN LATERAL (SELECT * FROM opportunity_scores y WHERE y.listing_id = l.id
                   ORDER BY y.computed_at DESC LIMIT 1) o ON true
WHERE l.status = 'active';

-- ---------------------------------------------------------------------
-- Row-level security for tenant data (Supabase JWT → app.user_id setting)
-- ---------------------------------------------------------------------
ALTER TABLE dealer_inventory ENABLE ROW LEVEL SECURITY;
CREATE POLICY dealer_inventory_tenant ON dealer_inventory
    USING (org_id IN (SELECT m.org_id FROM memberships m
                      WHERE m.user_id = NULLIF(current_setting('app.user_id', true), '')::uuid));

ALTER TABLE alerts ENABLE ROW LEVEL SECURITY;
CREATE POLICY alerts_owner ON alerts
    USING (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid);

ALTER TABLE saved_listings ENABLE ROW LEVEL SECURITY;
CREATE POLICY saved_owner ON saved_listings
    USING (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid);

COMMIT;
