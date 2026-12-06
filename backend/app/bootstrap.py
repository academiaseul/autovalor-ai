"""First-start setup for hosted demo deployments (e.g. Vercel + Neon).

On an empty database: apply migrations and seeds, then ingest day 0 of the three
SYNTHETIC demo sources. Idempotent and safe under concurrency (advisory lock), so
every serverless instance can call it on its first request.
"""
import logging

from app import pipeline
from app.core.db import connect
from app.core.migrate import migrate

log = logging.getLogger(__name__)
DEMO_SOURCES = ("demo_a", "demo_b", "demo_c")
_LOCK = 72_311_001
_done = False


def _has_market(conn) -> bool:
    if conn.execute("SELECT to_regclass('public.listings') IS NOT NULL AS ok").fetchone()["ok"] is False:
        return False
    return conn.execute("SELECT EXISTS (SELECT 1 FROM listings) AS ok").fetchone()["ok"]


def ensure_ready() -> None:
    global _done
    if _done:
        return
    with connect() as probe:
        ready = _has_market(probe)
    if not ready:
        # A transaction-scoped lock held on its own connection: works behind PgBouncer-style
        # pooling too. The work itself runs on other connections from the pool.
        with connect() as lock:
            lock.execute("SELECT pg_advisory_xact_lock(%s)", (_LOCK,))
            with connect() as conn:
                ready = _has_market(conn)          # another instance may have finished meanwhile
                if not ready:
                    log.info("bootstrap: migrating %s", migrate(conn))
            if not ready:
                for s in DEMO_SOURCES:
                    log.info("bootstrap: %s", pipeline.run_source(s))
                pipeline.run_quality()
    _done = True


def simulate_day() -> list[dict]:
    """One more synthetic market day (new cars, price cuts, removals); used by the daily cron."""
    ensure_ready()
    out = [pipeline.run_source(s) for s in DEMO_SOURCES]
    pipeline.run_quality()
    return out
