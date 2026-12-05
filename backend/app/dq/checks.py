"""Data-quality checks per source → data_quality_checks (admin dashboard + alerting)."""
from __future__ import annotations

CHECKS = [
    # code, SQL returning value per source, threshold, pass if value <= threshold (True) or >= (False)
    ("price_out_of_range_rate", """SELECT avg((parse_errors ? 'price_out_of_range')::int)::float * 100
        FROM raw_records WHERE source_id = %(s)s AND fetched_at > now() - interval '1 day'""", 1.0, True),
    ("rejection_rate", """SELECT avg((parse_status = 'rejected')::int)::float * 100 FROM raw_records
        WHERE source_id = %(s)s AND fetched_at > now() - interval '1 day'""", 3.0, True),
    ("version_match_rate", """SELECT avg((version_id IS NOT NULL)::int)::float * 100 FROM listings
        WHERE source_id = %(s)s AND status = 'active'""", 92.0, False),
    ("owners_coverage", """SELECT avg((owners_prov <> 'unavailable')::int)::float * 100 FROM listings
        WHERE source_id = %(s)s AND status = 'active'""", 40.0, False),
    ("stale_listing_rate", """SELECT avg((last_seen_at < now() - interval '48 hours')::int)::float * 100
        FROM listings WHERE source_id = %(s)s AND status = 'active'""", 2.0, True),
]


def run_checks(conn) -> list[dict]:
    out = []
    for s in conn.execute("SELECT id, code FROM sources WHERE enabled").fetchall():
        for code, sql, thr, le in CHECKS:
            v = conn.execute(sql, {"s": s["id"]}).fetchone()
            val = list(v.values())[0] if v else None
            if val is None:
                continue
            ok = val <= thr if le else val >= thr
            conn.execute("""INSERT INTO data_quality_checks (source_id, check_code, value, threshold, passed)
                            VALUES (%s, %s, %s, %s, %s)""", (s["id"], code, round(val, 3), thr, ok))
            out.append({"source": s["code"], "check": code, "value": round(val, 2), "threshold": thr, "passed": ok})
    return out
