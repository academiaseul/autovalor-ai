"""Recompute valuations and opportunity scores for dirty segments and persist them."""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timezone
from statistics import median

from app.normalization.rules import risky_text, spec_inconsistent

from .fitting import fit_curve, fit_region_index
from .scoring import SCORING_VERSION, ListingSignals, score
from .statistical import Car, Params, negotiation_range, value

log = logging.getLogger("autovalor.valuation")
MODEL_CODE = "stat-comps-v1"

POOL_SQL = """
SELECT l.id::text AS id, l.model_id, l.model_year, l.mileage_km, l.price_current::float AS price, l.version_id,
       v.trim_level, r.code AS region, l.first_seen_at, l.last_seen_at, l.data_quality::float AS dq,
       l.cluster_id::text AS cluster_id, l.price_original::float AS price_original, l.owners_count,
       l.owners_prov::text AS owners_prov, l.history_status, l.accident_reported, l.photo_count,
       l.photo_phashes, l.seller_ref, l.description, coalesce(l.published_at, l.first_seen_at) AS published_at,
       (l.cluster_id IS NULL OR c.canonical_listing = l.id) AS canonical
FROM listings l
LEFT JOIN versions v ON v.id = l.version_id
LEFT JOIN regions r ON r.id = l.region_id
LEFT JOIN listing_clusters c ON c.id = l.cluster_id
WHERE l.status = 'active' AND l.model_id = ANY(%s) AND l.currency_code = 'CLP'
"""


def _car(r) -> Car:
    return Car(id=r["id"], model_id=r["model_id"], model_year=r["model_year"], mileage_km=r["mileage_km"],
               price=r["price"], version_id=r["version_id"], trim_level=r["trim_level"], region=r["region"],
               first_seen=r["first_seen_at"].date(), last_seen=r["last_seen_at"].date(), data_quality=r["dq"])


def recompute(conn, model_ids=None, today: date | None = None) -> dict:
    today = today or date.today()
    if model_ids is None:
        model_ids = [r["model_id"] for r in conn.execute(
            "SELECT DISTINCT model_id FROM listings WHERE status = 'active' AND model_id IS NOT NULL")]
    model_ids = sorted(set(model_ids))
    vm = conn.execute("SELECT id FROM valuation_models WHERE code = %s", (MODEL_CODE,)).fetchone()["id"]
    rows = conn.execute(POOL_SQL, (model_ids,)).fetchall()
    stats = {"valued": 0, "unchanged": 0, "insufficient": 0, "models": len(model_ids)}
    latest = {str(r["listing_id"]): r for r in conn.execute("""
        SELECT DISTINCT ON (v.listing_id) v.listing_id, v.estimate::float AS estimate, v.confidence,
               v.deviation_pct::float AS dev, o.score, o.fraud_risk
        FROM valuations v JOIN opportunity_scores o ON o.valuation_id = v.id
        JOIN listings l ON l.id = v.listing_id
        WHERE l.status = 'active' AND l.model_id = ANY(%s)
        ORDER BY v.listing_id, v.computed_at DESC""", (model_ids,))}
    base = Params()
    canon_cars = [_car(r) for r in rows if r["canonical"]]
    region_idx = fit_region_index(canon_cars)
    now = datetime.now(timezone.utc)

    # photo hashes seen with more than one seller (outside the same cluster) → fraud signal
    seen: dict[bytes, set] = {}
    for r in rows:
        for h in r["photo_phashes"] or []:
            seen.setdefault(h, set()).add((r["seller_ref"], r["cluster_id"] or r["id"]))
    dup_photo = {h for h, s in seen.items() if len({x[0] for x in s}) > 1 and len({x[1] for x in s}) > 1}

    for mid in model_ids:
        mrows = [r for r in rows if r["model_id"] == mid]
        canon = [_car(r) for r in mrows if r["canonical"]]
        annual, km_rate, n = fit_curve(canon, today.year, base)
        conn.execute("""INSERT INTO depreciation_curves (model_id, country_code, fitted_at, annual_rate, km_rate_10k, n_obs)
                        VALUES (%s, 'CL', %s, %s, %s, %s)
                        ON CONFLICT (model_id, country_code, fitted_at) DO UPDATE
                        SET annual_rate = EXCLUDED.annual_rate, km_rate_10k = EXCLUDED.km_rate_10k, n_obs = EXCLUDED.n_obs""",
                     (mid, today, annual, km_rate, n))
        params = Params(annual_dep=annual, km_rate_10k=km_rate, region_index=region_idx)
        seg_dom = median([(now - r["published_at"]).days for r in mrows]) if mrows else None
        for r in mrows:
            subject = _car(r)
            pool = [c for c, cr in zip(canon, (x for x in mrows if x["canonical"]))
                    if not (r["cluster_id"] and cr["cluster_id"] == r["cluster_id"])]
            v = value(subject, pool, params, today)
            if v is None:
                stats["insufficient"] += 1
                continue
            prev = latest.get(r["id"])
            if prev and abs(prev["estimate"] - v.estimate) <= 0.005 * v.estimate and prev["confidence"] == v.confidence \
                    and prev["dev"] is not None and abs(prev["dev"] - v.deviation_pct) < 0.5:
                # unchanged within tolerance: keep the existing row (append-only history stays compact)
                stats["unchanged"] += 1
                continue
            adj = {"params": {"annual_dep": annual, "km_rate_10k": km_rate, "region_index": region_idx.get(subject.region, 1.0)},
                   "comps_excluded_outliers": v.excluded_outliers}
            val_id = conn.execute("""
                INSERT INTO valuations (listing_id, model_id, currency_code, basis, estimate, p10, p25, p75, p90,
                    comps_count, comps_effective, confidence, deviation_pct, adjustments)
                VALUES (%s, %s, 'CLP', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb) RETURNING id""",
                (r["id"], vm, v.basis, v.estimate, v.p10, v.p25, v.p75, v.p90, v.comps_count, v.comps_effective,
                 v.confidence, v.deviation_pct, json.dumps(adj))).fetchone()["id"]
            with conn.cursor() as cur:
                cur.executemany("""INSERT INTO valuation_comparables (valuation_id, listing_id, weight, raw_price,
                                   adjusted_price, adjustments) VALUES (%s, %s, %s, %s, %s, %s::jsonb)""",
                                [(val_id, c.car.id, round(c.weight, 5), c.car.price, round(c.adjusted_price, 2),
                                  json.dumps(c.factors)) for c in v.comparables[:20]])
            kms = sorted(c.car.mileage_km for c in v.comparables
                         if c.car.mileage_km is not None and abs(c.car.model_year - subject.model_year) <= 1)
            pct = (sum(1 for k in kms if k < subject.mileage_km) / len(kms)) if kms and subject.mileage_km is not None else None
            cut = max(0.0, (r["price_original"] - r["price"]) / r["price_original"] * 100) if r["price_original"] else 0.0
            sig = ListingSignals(
                deviation_pct=v.deviation_pct, valuation_confidence=v.confidence, km_percentile=pct,
                owners=r["owners_count"], owners_verified=r["owners_prov"] == "verified",
                history_status=r["history_status"], accident_reported=r["accident_reported"],
                segment_median_dom=seg_dom, days_on_market=(now - r["published_at"]).days, price_cuts_pct=cut,
                data_quality=r["dq"], photo_count=r["photo_count"],
                duplicate_photos_other_seller=bool(set(r["photo_phashes"] or []) & dup_photo),
                spec_inconsistency=spec_inconsistent(subject.model_year, subject.mileage_km, today),
                risky_text=risky_text(r["description"]))
            s = score(sig)
            lo, hi = negotiation_range(r["price"], v)
            comps = dict(s.components, negotiation=[lo, hi])
            conn.execute("""INSERT INTO opportunity_scores (listing_id, valuation_id, score, band, components,
                            fraud_risk, fraud_signals, scoring_version)
                            VALUES (%s, %s, %s, %s, %s::jsonb, %s, %s, %s)""",
                         (r["id"], val_id, s.score, s.band, json.dumps(comps), s.fraud_risk, s.fraud_signals, SCORING_VERSION))
            stats["valued"] += 1
    log.info("valuation recompute: %s", stats)
    return stats


def value_request(conn, spec: dict, today: date | None = None):
    """'¿Cuánto vale mi auto?': value a car that is not a listing. Returns (Valuation|None, params)."""
    today = today or date.today()
    rows = conn.execute(POOL_SQL, ([spec["model_id"]],)).fetchall()
    canon = [_car(r) for r in rows if r["canonical"]]
    curve = conn.execute("""SELECT annual_rate::float, km_rate_10k::float FROM depreciation_curves
                            WHERE model_id = %s ORDER BY fitted_at DESC LIMIT 1""", (spec["model_id"],)).fetchone()
    params = Params(region_index=fit_region_index(canon))
    if curve:
        params.annual_dep, params.km_rate_10k = curve["annual_rate"], curve["km_rate_10k"]
    subject = Car(id="request", model_id=spec["model_id"], model_year=spec["model_year"],
                  mileage_km=spec.get("mileage_km"), price=None, version_id=spec.get("version_id"),
                  trim_level=spec.get("trim_level"), region=spec.get("region"), data_quality=0.6)
    return value(subject, canon, params, today), params
