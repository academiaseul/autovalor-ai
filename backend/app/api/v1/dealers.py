from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.api.deps import current_user
from app.core.db import get_conn
from app.ingestion import runner
from app.ingestion.connectors.dealer_csv import DealerCsvConnector
from app.valuation import service

router = APIRouter(prefix="/dealers", tags=["dealers"])


def _member(conn, user, org_id, admin=False):
    m = conn.execute("SELECT role FROM memberships WHERE user_id = %s AND org_id = %s::uuid", (user["id"], org_id)).fetchone()
    if not m or (admin and m["role"] not in ("owner", "admin")):
        raise HTTPException(403, "not allowed for this organisation")


@router.post("/{org_id}/inventory/upload")
def upload_inventory(org_id: str, file: UploadFile = File(...), user=Depends(current_user), conn=Depends(get_conn)):
    """CSV upload = full sync of this dealer's stock (units missing from the file are marked removed)."""
    _member(conn, user, org_id, admin=True)
    raw = file.file.read(5_000_001)
    if len(raw) > 5_000_000:
        raise HTTPException(413, "file larger than 5 MB")
    try:
        conn_ = DealerCsvConnector(raw.decode("utf-8-sig"), f"org:{org_id}")
        res = runner.run(conn, conn_)
    except ValueError as e:
        raise HTTPException(422, str(e))
    conn.execute("UPDATE listings SET dealer_org_id = %s::uuid WHERE seller_ref = %s", (org_id, f"org:{org_id}"))
    val = service.recompute(conn, res.dirty_models) if res.dirty_models else {}
    return {"fetched": res.fetched, "new": res.new, "updated": res.updated, "removed": res.removed,
            "rejected": res.rejected, "rejections": res.rejections, "valuation": val}


@router.get("/{org_id}/inventory")
def inventory(org_id: str, user=Depends(current_user), conn=Depends(get_conn)):
    _member(conn, user, org_id)
    rows = conn.execute("""
        SELECT l.id::text, l.external_id, mo.name AS model, l.model_year, l.mileage_km, l.price_current::float AS price,
               a.estimate::float, a.deviation_pct::float, a.confidence, a.opportunity_score, a.band,
               (current_date - l.first_seen_at::date) AS days_in_stock,
               round(a.estimate * 1.02, -4)::float AS recommended_price,
               (SELECT count(*) FROM listings x WHERE x.status = 'active' AND x.model_id = l.model_id
                  AND abs(x.model_year - l.model_year) <= 1 AND x.seller_ref IS DISTINCT FROM l.seller_ref) AS competitors
        FROM listings l JOIN models mo ON mo.id = l.model_id
        LEFT JOIN listing_current_analytics a ON a.listing_id = l.id
        WHERE l.dealer_org_id = %s::uuid AND l.status = 'active' ORDER BY days_in_stock DESC""", (org_id,)).fetchall()
    return {"items": rows, "over_market": sum(1 for r in rows if (r["deviation_pct"] or 0) > 5)}
