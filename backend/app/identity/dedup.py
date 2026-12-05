"""Cross-source deduplication: one cluster = one real car on the market.

Exact key (plate/VIN hash → same vehicle) first, then blocking on
model + year + region with km ±3 % and price ±12 %, scored by photo
hash overlap, km/price closeness, version and colour.
>= 0.90 auto-merge · 0.70–0.90 review queue · below: distinct.
"""
from __future__ import annotations

AUTO_MERGE = 0.90
REVIEW = 0.70


def pair_score(a: dict, b: dict) -> float:
    if a.get("vehicle_id") and a["vehicle_id"] == b.get("vehicle_id"):
        return 1.0
    photo = 1.0 if set(a["photo_phashes"] or []) & set(b["photo_phashes"] or []) else 0.0
    km = 0.0
    if a["mileage_km"] and b["mileage_km"]:
        km = max(0.0, 1 - abs(a["mileage_km"] - b["mileage_km"]) / max(a["mileage_km"], 1) / 0.03)
    pr = max(0.0, 1 - abs(float(a["price_current"]) / float(b["price_current"]) - 1) / 0.12)
    ver = 1.0 if a["version_id"] and a["version_id"] == b["version_id"] else 0.0
    col = 1.0 if a["color"] and a["color"] == b["color"] else 0.0
    return round(0.35 * photo + 0.25 * km + 0.20 * pr + 0.10 * ver + 0.10 * col, 3)


def _attach(conn, cluster_id, listing_id, method, score):
    conn.execute("""INSERT INTO listing_cluster_members (cluster_id, listing_id, match_method, match_score)
                    VALUES (%s, %s, %s, %s) ON CONFLICT (listing_id) DO NOTHING""",
                 (cluster_id, listing_id, method, score))
    conn.execute("UPDATE listings SET cluster_id = %s WHERE id = %s", (cluster_id, listing_id))


def _refresh_canonical(conn, cluster_id):
    conn.execute("""UPDATE listing_clusters c SET canonical_listing = (
                      SELECT l.id FROM listings l WHERE l.cluster_id = c.id AND l.status = 'active'
                      ORDER BY l.data_quality DESC, l.first_seen_at LIMIT 1), updated_at = now()
                    WHERE c.id = %s""", (cluster_id,))


def match_listing(conn, listing_id) -> str:
    """Returns 'merged', 'review', 'distinct' or 'already'."""
    me = conn.execute("""SELECT id, source_id, model_id, model_year, region_id, mileage_km, price_current,
                                version_id, color, photo_phashes, vehicle_id, cluster_id
                         FROM listings WHERE id = %s""", (listing_id,)).fetchone()
    if me is None or me["cluster_id"] or me["model_id"] is None:
        return "already" if me and me["cluster_id"] else "distinct"
    cands = conn.execute("""
        SELECT id, source_id, mileage_km, price_current, version_id, color, photo_phashes, vehicle_id, cluster_id
        FROM listings
        WHERE id <> %(id)s AND status = 'active' AND source_id <> %(src)s
          AND ((vehicle_id IS NOT NULL AND vehicle_id = %(veh)s)
               OR (model_id = %(model)s AND model_year = %(year)s
                   AND region_id IS NOT DISTINCT FROM %(region)s
                   AND (%(km)s::int IS NULL OR mileage_km BETWEEN %(km)s * 0.97 AND %(km)s * 1.03)
                   AND price_current BETWEEN %(p)s / 1.12 AND %(p)s * 1.12))
        LIMIT 50""", {"id": me["id"], "src": me["source_id"], "veh": me["vehicle_id"], "model": me["model_id"],
                      "year": me["model_year"], "region": me["region_id"], "km": me["mileage_km"],
                      "p": me["price_current"]}).fetchall()
    scored = sorted(((pair_score(me, c), c) for c in cands), key=lambda x: -x[0])
    if not scored or scored[0][0] < REVIEW:
        return "distinct"
    s, best = scored[0]
    if s >= AUTO_MERGE:
        method = "plate" if s == 1.0 and me["vehicle_id"] else ("photo_phash" if set(me["photo_phashes"] or []) & set(best["photo_phashes"] or []) else "attribute_blocking")
        cid = best["cluster_id"]
        if cid is None:
            cid = conn.execute("INSERT INTO listing_clusters DEFAULT VALUES RETURNING id").fetchone()["id"]
            _attach(conn, cid, best["id"], method, s)
        _attach(conn, cid, me["id"], method, s)
        _refresh_canonical(conn, cid)
        return "merged"
    a, b = sorted([me["id"], best["id"]])
    conn.execute("""INSERT INTO dedup_review_queue (listing_a, listing_b, score, evidence)
                    VALUES (%s, %s, %s, %s::jsonb) ON CONFLICT DO NOTHING""",
                 (a, b, s, '{"rule":"attribute_blocking"}'))
    return "review"
