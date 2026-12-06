from fastapi import APIRouter, Depends, Query

from app.core.db import get_conn

from .listings import BASE, COLS, to_summary

router = APIRouter(prefix="/market", tags=["market"])
CANON = "l.status = 'active' AND (l.cluster_id IS NULL OR c.canonical_listing = l.id)"


@router.get("/overview")
def overview(conn=Depends(get_conn)):
    k = conn.execute(f"""SELECT count(*) AS active_cars,
            percentile_cont(0.5) WITHIN GROUP (ORDER BY l.price_current)::float AS median_price,
            count(*) FILTER (WHERE l.first_seen_at > now() - interval '7 days') AS new_7d,
            count(*) FILTER (WHERE l.price_current < l.price_original) AS with_price_cut,
            count(*) FILTER (WHERE a.band IN ('exceptional','attractive')) AS opportunities,
            count(*) FILTER (WHERE a.band = 'risk_review') AS risk_listings,
            bool_or(s.is_synthetic) AS includes_synthetic
        {BASE} WHERE {CANON}""").fetchone()
    k["active_listings"] = conn.execute("SELECT count(*) AS n FROM listings WHERE status = 'active'").fetchone()["n"]
    brands = conn.execute(f"SELECT mk.name, count(*) AS n {BASE} WHERE {CANON} GROUP BY 1 ORDER BY 2 DESC").fetchall()
    regions = conn.execute(f"SELECT r.name, count(*) AS n {BASE} WHERE {CANON} GROUP BY 1 ORDER BY 2 DESC").fetchall()
    return {"kpis": k, "brands": brands, "regions": regions}


@router.get("/opportunities")
def opportunities(conn=Depends(get_conn), since_days: int = Query(30, ge=1, le=365), limit: int = Query(10, le=50)):
    rows = conn.execute(f"""{COLS} {BASE} WHERE {CANON} AND a.band IN ('exceptional','attractive')
                            AND l.first_seen_at > now() - make_interval(days => %s)
                            ORDER BY a.opportunity_score DESC LIMIT %s""", (since_days, limit)).fetchall()
    return {"items": [to_summary(r) for r in rows]}


@router.get("/price-cuts")
def price_cuts(conn=Depends(get_conn), limit: int = Query(10, le=50)):
    rows = conn.execute(f"""{COLS}, l.price_original::float AS price_original {BASE}
                            WHERE {CANON} AND l.price_current < l.price_original
                            ORDER BY (l.price_original - l.price_current) / l.price_original DESC LIMIT %s""", (limit,)).fetchall()
    return {"items": [dict(to_summary(r), price_original=r["price_original"]) for r in rows]}


@router.get("/trends")
def trends(model_id: int | None = None, conn=Depends(get_conn)):
    rows = conn.execute("""SELECT stat_date, active_count, new_count, removed_count, median_price::float,
                                  p25_price::float, p75_price::float, median_km, median_dom, price_cuts
                           FROM market_stats_daily WHERE country_code = 'CL' AND model_year IS NULL AND region_id IS NULL
                             AND model_id IS NOT DISTINCT FROM %s ORDER BY stat_date""", (model_id,)).fetchall()
    return {"basis": "asking_market", "model_id": model_id, "series": rows}


@router.get("/depreciation")
def depreciation(conn=Depends(get_conn)):
    rows = conn.execute("""SELECT DISTINCT ON (d.model_id) d.model_id, mk.name AS make, mo.name AS model,
                                  d.annual_rate::float, d.km_rate_10k::float, d.n_obs, d.fitted_at
                           FROM depreciation_curves d JOIN models mo ON mo.id = d.model_id JOIN makes mk ON mk.id = mo.make_id
                           ORDER BY d.model_id, d.fitted_at DESC""").fetchall()
    return {"items": sorted(rows, key=lambda r: r["annual_rate"])}


@router.get("/segments")
def segments(model_id: int, conn=Depends(get_conn)):
    """Asking-price distribution by model year for one model (deduplicated cars)."""
    rows = conn.execute(f"""SELECT l.model_year, count(*) AS n,
            percentile_cont(0.25) WITHIN GROUP (ORDER BY l.price_current)::float AS p25,
            percentile_cont(0.5) WITHIN GROUP (ORDER BY l.price_current)::float AS median,
            percentile_cont(0.75) WITHIN GROUP (ORDER BY l.price_current)::float AS p75,
            percentile_cont(0.5) WITHIN GROUP (ORDER BY l.mileage_km)::int AS median_km
        {BASE} WHERE {CANON} AND l.model_id = %s GROUP BY l.model_year ORDER BY l.model_year""", (model_id,)).fetchall()
    curve = conn.execute("""SELECT annual_rate::float, km_rate_10k::float, n_obs FROM depreciation_curves
                            WHERE model_id = %s ORDER BY fitted_at DESC LIMIT 1""", (model_id,)).fetchone()
    return {"basis": "asking_market", "model_id": model_id, "years": rows, "depreciation": curve}


DEAL_BANDS = ("exceptional", "attractive")


@router.get("/opportunity-map")
def opportunity_map(conn=Depends(get_conn), model_id: int | None = None, limit: int = Query(12, ge=1, le=50)):
    """Every valued car as a point (asking price vs estimated market value), plus the best
    buy-to-resell opportunities. Prices are ASKING-market estimates, not confirmed sale prices;
    margins are gross, before reconditioning, transfer and commission. Cars under fraud review
    or with low valuation confidence, or priced suspiciously low, are never ranked as deals."""
    rows = conn.execute(f"""SELECT l.id::text, mk.name AS make, mo.name AS model, v.name AS version, l.model_year,
            l.mileage_km, r.code AS region, l.price_current::float AS price, a.estimate::float, a.p25::float,
            a.p75::float, a.confidence, a.deviation_pct::float, a.opportunity_score AS score, a.band, a.fraud_risk,
            oc.components -> 'negotiation' AS negotiation,
            (current_date - l.first_seen_at::date) AS dom
        {BASE} WHERE {CANON} AND a.estimate IS NOT NULL AND (%(m)s::int IS NULL OR l.model_id = %(m)s)""",
                        {"m": model_id}).fetchall()
    deals = []
    for p in rows:
        neg = p.pop("negotiation")
        p["deal"] = None
        # Not a "deal" if the price itself looks too good to be true (> 30 % under market: the
        # same threshold as the fraud signal) or if any fraud risk is material.
        if (p["band"] in DEAL_BANDS and (p["confidence"] or 0) >= 60 and neg
                and (p["fraud_risk"] or 0) < 30 and (p["deviation_pct"] or 0) >= -30):
            buy_lo, buy_hi = float(neg[0]), float(neg[1])
            sell = round(p["estimate"] / 50_000) * 50_000            # publish at the market estimate
            quick = round(p["p25"] / 50_000) * 50_000                 # price that should sell faster
            margin = sell - buy_hi                                    # conservative: assume we paid the top of the range
            if margin > 0:
                p["deal"] = {"buy_low": buy_lo, "buy_high": buy_hi, "sell_asking": sell, "sell_quick": quick,
                             "gross_margin": margin, "gross_margin_pct": round(margin / buy_hi * 100, 1)}
                deals.append(p)
    deals.sort(key=lambda p: (-(p["score"] or 0), -p["deal"]["gross_margin_pct"]))
    return {"basis": "asking_market", "model_id": model_id,
            "note": "Margen bruto estimado sobre precios de publicación; antes de preparación, transferencia y comisión.",
            "points": [{k: p[k] for k in ("id", "model", "model_year", "price", "estimate", "band", "score")} for p in rows],
            "top": deals[:limit]}
