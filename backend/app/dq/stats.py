"""Daily market aggregates (market_stats_daily) used by dashboards and trends.
Counts are over deduplicated cars (canonical listing per cluster)."""

SQL = """
WITH cars AS (
  SELECT l.*, coalesce(l.published_at, l.first_seen_at) AS pub
  FROM listings l LEFT JOIN listing_clusters c ON c.id = l.cluster_id
  WHERE l.cluster_id IS NULL OR c.canonical_listing = l.id OR l.status <> 'active'
), agg AS (
  SELECT model_id,
         count(*) FILTER (WHERE status = 'active') AS active_count,
         count(*) FILTER (WHERE first_seen_at::date = %(d)s) AS new_count,
         count(*) FILTER (WHERE removed_at::date = %(d)s) AS removed_count,
         percentile_cont(0.5) WITHIN GROUP (ORDER BY price_current) FILTER (WHERE status = 'active') AS median_price,
         percentile_cont(0.25) WITHIN GROUP (ORDER BY price_current) FILTER (WHERE status = 'active') AS p25,
         percentile_cont(0.75) WITHIN GROUP (ORDER BY price_current) FILTER (WHERE status = 'active') AS p75,
         percentile_cont(0.5) WITHIN GROUP (ORDER BY mileage_km) FILTER (WHERE status = 'active') AS median_km,
         percentile_cont(0.5) WITHIN GROUP (ORDER BY (%(d)s::date - pub::date)) FILTER (WHERE status = 'active') AS median_dom,
         count(*) FILTER (WHERE status = 'active' AND price_current < price_original) AS price_cuts
  FROM cars GROUP BY GROUPING SETS ((model_id), ())
)
INSERT INTO market_stats_daily (stat_date, country_code, model_id, active_count, new_count, removed_count,
    median_price, p25_price, p75_price, median_km, median_dom, price_cuts, currency_code)
SELECT %(d)s, 'CL', model_id, active_count, new_count, removed_count, median_price, p25, p75,
       median_km::int, median_dom::int, price_cuts, 'CLP' FROM agg
ON CONFLICT (stat_date, country_code, COALESCE(model_id,0), COALESCE(model_year,0), COALESCE(region_id,0))
DO UPDATE SET active_count = EXCLUDED.active_count, new_count = EXCLUDED.new_count,
    removed_count = EXCLUDED.removed_count, median_price = EXCLUDED.median_price, p25_price = EXCLUDED.p25_price,
    p75_price = EXCLUDED.p75_price, median_km = EXCLUDED.median_km, median_dom = EXCLUDED.median_dom,
    price_cuts = EXCLUDED.price_cuts
"""


def compute(conn, day) -> None:
    conn.execute(SQL, {"d": day})
