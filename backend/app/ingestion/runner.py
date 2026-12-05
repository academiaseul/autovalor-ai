"""Runs one connector: legal gate → fetch → raw archive (hash-skip) → parse → validate
→ catalogue match → upsert listing + price/status history → dedup → removal detection.
Returns the set of model_ids whose valuations must be recomputed (dirty segments)."""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
from dataclasses import dataclass, field
from datetime import date

from app.catalogue.matcher import Catalogue
from app.core import objects
from app.core.config import get_settings
from app.identity.dedup import match_listing
from app.ingestion.base import ParsedListing, Rejection
from app.normalization.rules import hard_errors

log = logging.getLogger("autovalor.ingestion")


class SourceNotApproved(Exception):
    pass


@dataclass
class RunResult:
    run_id: str
    fetched: int = 0
    new: int = 0
    updated: int = 0
    unchanged: int = 0
    rejected: int = 0
    removed: int = 0
    merged: int = 0
    review: int = 0
    dirty_models: set = field(default_factory=set)
    rejections: dict = field(default_factory=dict)


def _hmac(value: str) -> bytes:
    key = get_settings().identifier_pepper.encode()
    return hmac.new(key, value.upper().replace(" ", "").replace("-", "").encode(), hashlib.sha256).digest()


def data_quality(p: ParsedListing, version_matched: bool) -> float:
    q = 0.35
    q += 0.15 if version_matched else 0
    q += 0.10 if p.mileage_km is not None else 0
    q += {"verified": 0.20, "seller_declared": 0.08}.get(p.owners_prov, 0)
    q += min(p.photo_count, 12) / 12 * 0.12
    q += 0.08 if p.region_code else 0
    return round(min(1.0, q), 3)


def run(conn, connector, cursor: str | None = None) -> RunResult:
    src = conn.execute("SELECT id, legal, enabled FROM sources WHERE code = %s", (connector.code,)).fetchone()
    if not src or not src["enabled"] or src["legal"] != "approved":
        raise SourceNotApproved(connector.code)
    run_id = conn.execute("INSERT INTO ingestion_runs (source_id, cursor_from) VALUES (%s, %s) RETURNING id, started_at",
                          (src["id"], cursor)).fetchone()
    res = RunResult(str(run_id["id"]))
    cat = Catalogue(conn, get_settings().country)
    regions = {r["code"]: r["id"] for r in conn.execute(
        "SELECT id, code FROM regions WHERE country_code = %s", (get_settings().country,))}
    scope = getattr(connector, "scope", None)
    seen: list[str] = []
    try:
        for raw in connector.fetch(cursor):
            res.fetched += 1
            seen.append(raw.external_id)
            body = json.dumps(raw.payload, sort_keys=True, ensure_ascii=False, default=str).encode()
            h = hashlib.sha256(body).digest()
            prev = conn.execute("""SELECT l.id, l.price_current, l.status, l.model_id,
                                          (SELECT content_hash FROM raw_records r WHERE r.source_id = l.source_id
                                             AND r.external_id = l.external_id ORDER BY fetched_at DESC LIMIT 1) AS h
                                   FROM listings l WHERE l.source_id = %s AND l.external_id = %s""",
                                (src["id"], raw.external_id)).fetchone()
            if prev and prev["h"] == h and prev["status"] == "active":
                conn.execute("UPDATE listings SET last_seen_at = now() WHERE id = %s", (prev["id"],))
                res.unchanged += 1
                continue
            key = f"raw/{connector.code}/{date.today():%Y-%m-%d}/{raw.external_id}.json"
            conn.execute("""INSERT INTO raw_records (run_id, source_id, external_id, content_hash, object_key)
                            VALUES (%s, %s, %s, %s, %s)""", (res.run_id, src["id"], raw.external_id, h, objects.put(key, body)))
            p = connector.parse(raw)
            reasons = p.reasons if isinstance(p, Rejection) else hard_errors(p.price, p.model_year, p.mileage_km, p.currency)
            m = None
            if not isinstance(p, Rejection):
                m = cat.match(p.make, p.model, p.version, p.fuel, p.transmission)
                if m.model_id is None:
                    reasons = reasons + ["model_not_in_catalogue"]
            if reasons:
                res.rejected += 1
                for r in reasons:
                    res.rejections[r] = res.rejections.get(r, 0) + 1
                conn.execute("UPDATE raw_records SET parse_status = 'rejected', parse_errors = %s::jsonb "
                             "WHERE source_id = %s AND external_id = %s AND content_hash = %s",
                             (json.dumps(reasons), src["id"], raw.external_id, h))
                continue
            vehicle_id = None
            if p.plate:
                vehicle_id = conn.execute("""
                    INSERT INTO vehicles (country_code, plate_hash, make_id, model_id, version_id, model_year, identity_confidence)
                    VALUES (%s, %s, %s, %s, %s, %s, 0.9)
                    ON CONFLICT (country_code, plate_hash) WHERE plate_hash IS NOT NULL
                    DO UPDATE SET updated_at = now() RETURNING id""",
                    (get_settings().country, _hmac(p.plate), m.make_id, m.model_id, m.version_id, p.model_year)).fetchone()["id"]
            region_id = regions.get(p.region_code)
            commune_id = None
            if p.commune and region_id:
                conn.execute("INSERT INTO communes (region_id, name) VALUES (%s, %s) ON CONFLICT DO NOTHING", (region_id, p.commune))
                commune_id = conn.execute("SELECT id FROM communes WHERE region_id = %s AND name = %s",
                                          (region_id, p.commune)).fetchone()["id"]
            dq = data_quality(p, m.version_id is not None)
            row = dict(source_id=src["id"], external_id=p.external_id, vehicle_id=vehicle_id, country=get_settings().country,
                       url=p.url, title=p.title, description=p.description, make_id=m.make_id, model_id=m.model_id,
                       version_id=m.version_id, version_raw=p.version, vms=m.score, year=p.model_year,
                       fuel=p.fuel, trans=p.transmission, drive=p.drivetrain, color=p.color, currency=p.currency,
                       price=p.price, published=p.published_at, seller_kind=p.seller_kind, seller_ref=p.seller_ref,
                       region_id=region_id, commune_id=commune_id, km=p.mileage_km,
                       km_prov="seller_declared" if p.mileage_km is not None else "unavailable",
                       owners=p.owners, owners_prov=p.owners_prov if p.owners is not None else "unavailable",
                       accident=p.accident, accident_prov="verified" if p.history_status.startswith("verified") else "unavailable",
                       history=p.history_status, photos=p.photo_count, phashes=p.photo_phashes or None, dq=dq)
            lid = conn.execute("""
                INSERT INTO listings (source_id, external_id, vehicle_id, country_code, url, title, description,
                    make_id, model_id, version_id, version_raw, version_match_score, model_year, fuel, transmission,
                    drivetrain, color, currency_code, price_current, price_original, published_at, seller_kind,
                    seller_ref, region_id, commune_id, mileage_km, mileage_prov, owners_count, owners_prov,
                    accident_reported, accident_prov, history_status, photo_count, photo_phashes, data_quality,
                    search_vector)
                VALUES (%(source_id)s, %(external_id)s, %(vehicle_id)s, %(country)s, %(url)s, %(title)s, %(description)s,
                    %(make_id)s, %(model_id)s, %(version_id)s, %(version_raw)s, %(vms)s, %(year)s, %(fuel)s, %(trans)s,
                    %(drive)s, %(color)s, %(currency)s, %(price)s, %(price)s, %(published)s, %(seller_kind)s,
                    %(seller_ref)s, %(region_id)s, %(commune_id)s, %(km)s, %(km_prov)s, %(owners)s, %(owners_prov)s,
                    %(accident)s, %(accident_prov)s, %(history)s, %(photos)s, %(phashes)s, %(dq)s,
                    to_tsvector('spanish', coalesce(%(title)s, '') || ' ' || coalesce(%(version_raw)s, '')))
                ON CONFLICT (source_id, external_id) DO UPDATE SET
                    price_current = EXCLUDED.price_current, mileage_km = EXCLUDED.mileage_km,
                    version_id = EXCLUDED.version_id, version_match_score = EXCLUDED.version_match_score,
                    owners_count = EXCLUDED.owners_count, owners_prov = EXCLUDED.owners_prov,
                    history_status = EXCLUDED.history_status, photo_count = EXCLUDED.photo_count,
                    description = EXCLUDED.description, data_quality = EXCLUDED.data_quality,
                    status = 'active', removed_at = NULL, last_seen_at = now(), updated_at = now()
                RETURNING id""", row).fetchone()["id"]
            if prev is None:
                res.new += 1
            else:
                res.updated += 1
                if prev["status"] != "active":
                    conn.execute("INSERT INTO listing_status_history (listing_id, status) VALUES (%s, 'active')", (lid,))
            if prev is None or float(prev["price_current"]) != p.price:
                conn.execute("""INSERT INTO listing_price_history (listing_id, price, currency_code, run_id, observed_at)
                                VALUES (%s, %s, %s, %s, coalesce(%s, now()))""",
                             (lid, p.price, p.currency, res.run_id, p.published_at if prev is None else None))
            conn.execute("UPDATE raw_records SET parse_status = 'parsed' WHERE source_id = %s AND external_id = %s "
                         "AND content_hash = %s", (src["id"], raw.external_id, h))
            res.dirty_models.add(m.model_id)
            outcome = match_listing(conn, lid)
            res.merged += outcome == "merged"
            res.review += outcome == "review"

        if connector.caps.full_sync:
            gone = conn.execute("""
                UPDATE listings SET status = 'removed', removed_at = now(), updated_at = now()
                WHERE source_id = %s AND status = 'active' AND NOT (external_id = ANY(%s))
                  AND (%s::text IS NULL OR seller_ref = %s)
                RETURNING id, model_id, cluster_id""", (src["id"], seen, scope, scope)).fetchall()
            for g in gone:
                conn.execute("INSERT INTO listing_status_history (listing_id, status) VALUES (%s, 'removed')", (g["id"],))
                res.dirty_models.add(g["model_id"])
            res.removed = len(gone)
            conn.execute("""UPDATE listing_clusters c SET canonical_listing = (
                              SELECT l.id FROM listings l WHERE l.cluster_id = c.id AND l.status = 'active'
                              ORDER BY l.data_quality DESC LIMIT 1)
                            WHERE c.id = ANY(%s)""", ([g["cluster_id"] for g in gone if g["cluster_id"]],))
        status = "succeeded" if res.rejected <= max(5, res.fetched * 0.2) else "partial"
        conn.execute("""UPDATE ingestion_runs SET finished_at = now(), status = %s, cursor_to = %s, fetched = %s,
                        new_listings = %s, updated = %s, unchanged = %s, rejected = %s, error_summary = %s
                        WHERE id = %s""",
                     (status, connector.next_cursor(cursor), res.fetched, res.new, res.updated, res.unchanged,
                      res.rejected, json.dumps(res.rejections) if res.rejections else None, res.run_id))
    except Exception as e:
        log.exception("ingestion failed for %s", connector.code)
        conn.rollback()
        conn.execute("""INSERT INTO ingestion_runs (source_id, cursor_from, status, finished_at, error_summary)
                        VALUES (%s, %s, 'failed', now(), %s)""", (src["id"], cursor, str(e)[:500]))
        conn.commit()
        raise
    res.dirty_models.discard(None)
    log.info("ingestion %s: %s", connector.code, res)
    return res


def last_cursor(conn, code: str) -> str | None:
    r = conn.execute("""SELECT r.cursor_to FROM ingestion_runs r JOIN sources s ON s.id = r.source_id
                        WHERE s.code = %s AND r.status IN ('succeeded','partial')
                        ORDER BY r.started_at DESC LIMIT 1""", (code,)).fetchone()
    return r["cursor_to"] if r else None
