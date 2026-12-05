"""Match newly scored listings against active alerts. alert_matches' primary key
guarantees a car is never notified twice for the same alert."""
from __future__ import annotations

import logging

log = logging.getLogger("autovalor.alerts")

MATCH_SQL = """
INSERT INTO alert_matches (alert_id, listing_id)
SELECT a.id, l.id
FROM alerts a
JOIN listings l ON l.status = 'active'
JOIN listing_current_analytics x ON x.listing_id = l.id
LEFT JOIN listing_clusters c ON c.id = l.cluster_id
WHERE a.active
  AND (l.cluster_id IS NULL OR c.canonical_listing = l.id)
  AND x.band NOT IN ('risk_review', 'insufficient_data')
  AND (NOT a.criteria ? 'model_ids' OR l.model_id IN (SELECT jsonb_array_elements_text(a.criteria->'model_ids')::int))
  AND (NOT a.criteria ? 'year_min' OR l.model_year >= (a.criteria->>'year_min')::int)
  AND (NOT a.criteria ? 'year_max' OR l.model_year <= (a.criteria->>'year_max')::int)
  AND (NOT a.criteria ? 'price_max' OR l.price_current <= (a.criteria->>'price_max')::numeric)
  AND (NOT a.criteria ? 'km_max' OR l.mileage_km <= (a.criteria->>'km_max')::int)
  AND (NOT a.criteria ? 'deviation_max_pct' OR x.deviation_pct <= (a.criteria->>'deviation_max_pct')::numeric)
  AND (NOT a.criteria ? 'min_score' OR x.opportunity_score >= (a.criteria->>'min_score')::int)
  AND l.updated_at > coalesce(a.last_sent_at, a.created_at) - interval '1 day'
ON CONFLICT DO NOTHING
RETURNING alert_id, listing_id
"""


def match_and_notify(conn, send=None) -> int:
    rows = conn.execute(MATCH_SQL).fetchall()
    by_alert: dict = {}
    for r in rows:
        by_alert.setdefault(r["alert_id"], []).append(r["listing_id"])
    for alert_id, ids in by_alert.items():
        (send or (lambda a, l: log.info("alert %s → %d new cars (email stub)", a, len(l))))(alert_id, ids)
        conn.execute("UPDATE alert_matches SET notified_at = now() WHERE alert_id = %s AND listing_id = ANY(%s)", (alert_id, ids))
        conn.execute("UPDATE alerts SET last_sent_at = now() WHERE id = %s", (alert_id,))
    return len(rows)
