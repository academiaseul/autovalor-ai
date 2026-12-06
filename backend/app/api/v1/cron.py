"""Scheduled jobs for hosted demo deployments. Vercel Cron calls these with
`Authorization: Bearer $CRON_SECRET`; without CRON_SECRET configured they are disabled."""
import hmac
import os

from fastapi import APIRouter, Header, HTTPException

from app.bootstrap import simulate_day

router = APIRouter(prefix="/cron", tags=["ops"])


@router.get("/daily")
def daily(authorization: str | None = Header(None)):
    secret = os.environ.get("CRON_SECRET")
    if not secret or not hmac.compare_digest(authorization or "", f"Bearer {secret}"):
        raise HTTPException(403, "cron disabled or unauthorised")
    runs = simulate_day()
    return {"simulated_day": True, "synthetic": True,
            "new": sum(r["new"] for r in runs), "removed": sum(r["removed"] for r in runs)}
