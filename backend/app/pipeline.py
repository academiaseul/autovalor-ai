"""End-to-end incremental pipeline for one source (steps 1–10 of docs/03 §3.4)."""
from __future__ import annotations

import logging
from datetime import date

from app.alerts.matcher import match_and_notify
from app.core.db import connect
from app.dq import checks, stats
from app.ingestion import registry, runner
from app.valuation import service

log = logging.getLogger("autovalor.pipeline")


def run_source(code: str, cursor: str | None = None, connector=None) -> dict:
    with connect() as conn:
        conn_cursor = cursor if cursor is not None else runner.last_cursor(conn, code)
        res = runner.run(conn, connector or registry.get(code), conn_cursor)       # 1–5, 8
        conn.commit()
        val = service.recompute(conn, res.dirty_models) if res.dirty_models else {}  # 6–7
        stats.compute(conn, date.today())
        alerts = match_and_notify(conn)                                             # 9
        conn.commit()
    out = {"source": code, "cursor": conn_cursor, "fetched": res.fetched, "new": res.new, "updated": res.updated,
           "unchanged": res.unchanged, "rejected": res.rejected, "removed": res.removed, "merged": res.merged,
           "review": res.review, "valuation": val, "alert_matches": alerts}
    log.info("pipeline %s", out)
    return out


def run_quality() -> list[dict]:                                                     # 10
    with connect() as conn:
        out = checks.run_checks(conn)
        conn.commit()
    return out
