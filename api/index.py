"""Vercel entry point for the AutoValor API (Python serverless function).

Every request is rewritten here (see vercel.json). On the first request of each
instance the database is checked and, if empty, migrated and filled with the
SYNTHETIC demo market (app/bootstrap.py).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from starlette.concurrency import run_in_threadpool  # noqa: E402

from app.bootstrap import ensure_ready  # noqa: E402
from app.main import app  # noqa: E402


@app.middleware("http")
async def _ensure_ready(request, call_next):
    if not request.url.path.startswith("/v1/cron"):
        await run_in_threadpool(ensure_ready)
    return await call_next(request)
