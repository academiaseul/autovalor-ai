import json

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import current_user
from app.core.db import get_conn

from .schemas import AlertIn

router = APIRouter(prefix="/alerts", tags=["alerts"])
FREE_LIMIT = 1


def _limit(conn, user_id) -> int:
    r = conn.execute("""SELECT (p.limits->>'alerts')::int AS n FROM subscriptions s JOIN plans p ON p.code = s.plan_code
                        WHERE s.user_id = %s AND s.status IN ('active','trialing') ORDER BY n DESC LIMIT 1""", (user_id,)).fetchone()
    return r["n"] if r and r["n"] else FREE_LIMIT


@router.get("")
def list_alerts(user=Depends(current_user), conn=Depends(get_conn)):
    return {"items": conn.execute("SELECT id::text, name, criteria, channels, frequency, active, created_at FROM alerts "
                                  "WHERE user_id = %s ORDER BY created_at", (user["id"],)).fetchall()}


@router.post("", status_code=201)
def create_alert(body: AlertIn, user=Depends(current_user), conn=Depends(get_conn)):
    n = conn.execute("SELECT count(*) AS n FROM alerts WHERE user_id = %s AND active", (user["id"],)).fetchone()["n"]
    if n >= _limit(conn, user["id"]):
        raise HTTPException(402, {"code": "plan_limit", "detail": "Límite de alertas del plan alcanzado"})
    allowed = {"model_ids", "year_min", "year_max", "price_max", "km_max", "deviation_max_pct", "min_score", "region"}
    if set(body.criteria) - allowed:
        raise HTTPException(422, f"unknown criteria: {sorted(set(body.criteria) - allowed)}")
    return conn.execute("""INSERT INTO alerts (user_id, name, criteria, channels, frequency)
                           VALUES (%s, %s, %s::jsonb, %s, %s) RETURNING id::text, name, criteria, channels, frequency""",
                        (user["id"], body.name, json.dumps(body.criteria), body.channels, body.frequency)).fetchone()


@router.delete("/{alert_id}", status_code=204)
def delete_alert(alert_id: str, user=Depends(current_user), conn=Depends(get_conn)):
    conn.execute("DELETE FROM alerts WHERE id = %s AND user_id = %s", (alert_id, user["id"]))
