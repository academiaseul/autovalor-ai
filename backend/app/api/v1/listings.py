from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.db import get_conn
from app.valuation.scoring import BAND_LABEL_ES

from .schemas import ListingDetail, ListingPage, ListingSummary

router = APIRouter(prefix="/listings", tags=["listings"])

BASE = """
FROM listings l
JOIN makes mk ON mk.id = l.make_id
JOIN models mo ON mo.id = l.model_id
JOIN sources s ON s.id = l.source_id
LEFT JOIN versions v ON v.id = l.version_id
LEFT JOIN regions r ON r.id = l.region_id
LEFT JOIN communes cm ON cm.id = l.commune_id
LEFT JOIN listing_clusters c ON c.id = l.cluster_id
LEFT JOIN listing_current_analytics a ON a.listing_id = l.id
LEFT JOIN LATERAL (SELECT o.components FROM opportunity_scores o WHERE o.listing_id = l.id
                   ORDER BY o.computed_at DESC LIMIT 1) oc ON true
"""
COLS = """
SELECT l.id::text, mk.name AS make, mo.name AS model, coalesce(v.name, l.version_raw) AS version, l.model_year,
       l.price_current::float AS price, l.currency_code, l.mileage_km, l.mileage_prov::text, l.owners_count,
       l.owners_prov::text, l.fuel::text, l.transmission::text, l.seller_kind::text, r.code AS region, cm.name AS commune,
       (current_date - coalesce(l.published_at, l.first_seen_at)::date) AS dom, l.url, s.is_synthetic,
       CASE WHEN l.cluster_id IS NULL THEN ARRAY[s.name]
            ELSE (SELECT array_agg(s2.name ORDER BY s2.name) FROM listings l2 JOIN sources s2 ON s2.id = l2.source_id
                  WHERE l2.cluster_id = l.cluster_id AND l2.status = 'active') END AS sources,
       a.basis, a.estimate::float, a.p10::float, a.p25::float, a.p75::float, a.p90::float, a.confidence,
       a.comps_count, a.deviation_pct::float, a.valued_at, a.opportunity_score, a.band, a.fraud_risk, a.fraud_signals,
       oc.components, l.color, l.drivetrain::text, l.history_status, l.accident_reported, l.photo_count,
       l.price_original::float AS price_original, l.first_seen_at, l.engine_cc, v.trim_level,
       CASE WHEN l.seller_kind = 'dealer' THEN l.seller_ref END AS dealer_name, r.name AS region_name, mo.body::text AS body
"""
SORTS = {"score": "a.opportunity_score DESC NULLS LAST", "deviation": "a.deviation_pct ASC NULLS LAST",
         "price": "l.price_current ASC", "km": "l.mileage_km ASC NULLS LAST", "newest": "l.first_seen_at DESC"}


def to_summary(r, components=False) -> dict:
    m = lambda x: None if x is None else {"amount": x, "currency": r["currency_code"]}
    val = None if r["estimate"] is None else {
        "basis": r["basis"], "estimate": m(r["estimate"]), "p10": m(r["p10"]), "p25": m(r["p25"]), "p75": m(r["p75"]),
        "p90": m(r["p90"]), "confidence": r["confidence"], "comparables": r["comps_count"],
        "deviation_pct": r["deviation_pct"], "computed_at": r["valued_at"]}
    comp = r["components"] or {}
    opp = None if r["opportunity_score"] is None else {
        "score": r["opportunity_score"], "band": r["band"], "label": BAND_LABEL_ES[r["band"]], "fraud_risk": r["fraud_risk"],
        "signals": r["fraud_signals"] or [], "negotiation": comp.get("negotiation"),
        "components": {k: v for k, v in comp.items() if k != "negotiation"} if components else None}
    return {"id": r["id"], "make": r["make"], "model": r["model"], "version": r["version"], "model_year": r["model_year"],
            "price": m(r["price"]), "mileage_km": r["mileage_km"], "mileage_provenance": r["mileage_prov"],
            "owners": r["owners_count"], "owners_provenance": r["owners_prov"], "fuel": r["fuel"],
            "transmission": r["transmission"], "seller_kind": r["seller_kind"], "region": r["region"],
            "commune": r["commune"], "days_on_market": r["dom"], "sources": r["sources"], "url": r["url"],
            "synthetic": r["is_synthetic"], "body": r["body"], "valuation": val, "opportunity": opp}


@router.get("", response_model=ListingPage)
def search(conn=Depends(get_conn),
           make: str | None = None, model: str | None = None, model_id: int | None = None,
           year_min: int | None = None, year_max: int | None = None, price_max: float | None = None,
           km_max: int | None = None, owners_max: int | None = None, fuel: str | None = None,
           transmission: str | None = None, region: str | None = None, seller_kind: str | None = None,
           score_min: int | None = Query(None, ge=0, le=100), deviation_max: float | None = None,
           q: str | None = Query(None, max_length=100),
           sort: Literal["score", "deviation", "price", "km", "newest"] = "score",
           offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=50)):
    where = ["l.status = 'active'", "(l.cluster_id IS NULL OR c.canonical_listing = l.id)"]
    p: dict = {}
    def add(cond, key, val):
        if val is not None:
            where.append(cond); p[key] = val
    add("lower(mk.name) = lower(%(make)s)", "make", make)
    add("lower(mo.name) = lower(%(model)s)", "model", model)
    add("l.model_id = %(model_id)s", "model_id", model_id)
    add("l.model_year >= %(year_min)s", "year_min", year_min)
    add("l.model_year <= %(year_max)s", "year_max", year_max)
    add("l.price_current <= %(price_max)s", "price_max", price_max)
    add("l.mileage_km <= %(km_max)s", "km_max", km_max)
    add("l.owners_count <= %(owners_max)s", "owners_max", owners_max)
    add("l.fuel::text = %(fuel)s", "fuel", fuel)
    add("l.transmission::text = %(transmission)s", "transmission", transmission)
    add("r.code = %(region)s", "region", region)
    add("l.seller_kind::text = %(seller_kind)s", "seller_kind", seller_kind)
    add("a.opportunity_score >= %(score_min)s", "score_min", score_min)
    add("a.deviation_pct <= %(deviation_max)s", "deviation_max", deviation_max)
    add("l.search_vector @@ plainto_tsquery('spanish', %(q)s)", "q", q)
    w = " AND ".join(where)
    total = conn.execute(f"SELECT count(*) AS n {BASE} WHERE {w}", p).fetchone()["n"]
    rows = conn.execute(f"{COLS} {BASE} WHERE {w} ORDER BY {SORTS[sort]}, l.id LIMIT %(lim)s OFFSET %(off)s",
                        {**p, "lim": limit, "off": offset}).fetchall()
    nxt = offset + limit if offset + limit < total else None
    return {"total": total, "items": [to_summary(r) for r in rows], "next_offset": nxt}


def _get(conn, listing_id: str):
    try:
        r = conn.execute(f"{COLS} {BASE} WHERE l.id = %s::uuid", (listing_id,)).fetchone()
    except Exception:
        conn.rollback(); r = None
    if not r:
        raise HTTPException(404, "listing not found")
    return r


@router.get("/{listing_id}", response_model=ListingDetail)
def detail(listing_id: str, conn=Depends(get_conn)):
    r = _get(conn, listing_id)
    m = lambda x: None if x is None else {"amount": x, "currency": r["currency_code"]}
    return dict(to_summary(r, components=True), color=r["color"], drivetrain=r["drivetrain"],
                history_status=r["history_status"], accident_reported=r["accident_reported"],
                photo_count=r["photo_count"], price_original=m(r["price_original"]), first_seen_at=r["first_seen_at"],
                engine_cc=r["engine_cc"], trim_level=r["trim_level"], dealer_name=r["dealer_name"],
                region_name=r["region_name"])


@router.get("/{listing_id}/price-history")
def price_history(listing_id: str, conn=Depends(get_conn)):
    _get(conn, listing_id)
    prices = conn.execute("""SELECT observed_at, price::float AS price, currency_code FROM listing_price_history
                             WHERE listing_id = %s ORDER BY observed_at""", (listing_id,)).fetchall()
    status = conn.execute("""SELECT observed_at, status::text FROM listing_status_history
                             WHERE listing_id = %s ORDER BY observed_at""", (listing_id,)).fetchall()
    return {"prices": prices, "status": status}


@router.get("/{listing_id}/comparables")
def comparables(listing_id: str, conn=Depends(get_conn)):
    _get(conn, listing_id)
    rows = conn.execute("""
        SELECT vc.listing_id::text AS id, mo.name AS model, l.model_year, coalesce(v.name, l.version_raw) AS version,
               l.mileage_km, vc.raw_price::float, vc.adjusted_price::float, vc.weight::float, vc.adjustments
        FROM valuation_comparables vc
        JOIN listings l ON l.id = vc.listing_id JOIN models mo ON mo.id = l.model_id
        LEFT JOIN versions v ON v.id = l.version_id
        WHERE vc.valuation_id = (SELECT id FROM valuations WHERE listing_id = %s ORDER BY computed_at DESC LIMIT 1)
        ORDER BY vc.weight DESC""", (listing_id,)).fetchall()
    return {"items": rows}
