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
