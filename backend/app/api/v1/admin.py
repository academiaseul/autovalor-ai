from fastapi import APIRouter, Depends

from app.api.deps import staff
from app.core.db import get_conn

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(staff)])


@router.get("/sources")
def sources(conn=Depends(get_conn)):
    return {"items": conn.execute("""
        SELECT s.code, s.name, s.access::text, s.legal::text, s.enabled, s.is_synthetic,
               (SELECT count(*) FROM listings l WHERE l.source_id = s.id AND l.status = 'active') AS active_listings,
               (SELECT row_to_json(r) FROM (SELECT started_at, status, fetched, new_listings, updated, rejected
                    FROM ingestion_runs WHERE source_id = s.id ORDER BY started_at DESC LIMIT 1) r) AS last_run
        FROM sources s ORDER BY s.code""").fetchall()}


@router.get("/ingestion-runs")
def runs(conn=Depends(get_conn), limit: int = 50):
    return {"items": conn.execute("""SELECT r.id::text, s.code, r.started_at, r.finished_at, r.status, r.cursor_from,
        r.fetched, r.new_listings, r.updated, r.unchanged, r.rejected, r.error_summary
        FROM ingestion_runs r JOIN sources s ON s.id = r.source_id ORDER BY r.started_at DESC LIMIT %s""", (limit,)).fetchall()}


@router.get("/dq-checks")
def dq(conn=Depends(get_conn)):
    return {"items": conn.execute("""SELECT DISTINCT ON (q.source_id, q.check_code) s.code, q.check_code, q.value::float,
        q.threshold::float, q.passed, q.run_at FROM data_quality_checks q JOIN sources s ON s.id = q.source_id
        ORDER BY q.source_id, q.check_code, q.run_at DESC""").fetchall()}


@router.get("/dedup")
def dedup(conn=Depends(get_conn)):
    k = conn.execute("""SELECT (SELECT count(*) FROM listing_clusters) AS clusters,
        (SELECT count(*) FROM listing_cluster_members) AS clustered_listings,
        (SELECT count(*) FROM dedup_review_queue WHERE status = 'open') AS open_reviews""").fetchone()
    return k


@router.get("/valuation-health")
def valuation_health(conn=Depends(get_conn)):
    return conn.execute("""SELECT count(*) AS valued, avg(confidence)::float AS mean_confidence,
        count(*) FILTER (WHERE confidence < 40) AS low_confidence,
        count(*) FILTER (WHERE band = 'risk_review') AS risk_review
        FROM listing_current_analytics WHERE estimate IS NOT NULL""").fetchone()
