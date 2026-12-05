"""Synthetic sources 'Fuente demo A/B/C'. Development only (sources.is_synthetic = true).

The cursor is a simulated day number: day 0 is the base market; each later day
applies deterministic price cuts, removals and new listings so incremental
processing, price history and removal detection can be exercised end to end.
"""
from __future__ import annotations

import hashlib
import random
from datetime import datetime, time, timedelta, timezone
from typing import Iterable

from app.ingestion.base import Caps, ParsedListing, RawRecord, Rejection
from app.normalization.rules import DRIVETRAIN, FUEL, TRANSMISSION, map_enum
from app.synthetic.market import RISKY_TEXT, SEED, TODAY, generate

LABEL = {"demo_a": "Fuente demo A", "demo_b": "Fuente demo B", "demo_c": "Fuente demo C"}
FUEL_ES = {"gasoline": "Bencina", "diesel": "Diésel", "hybrid": "Híbrido"}
TRANS_ES = {"manual": "Manual", "automatic": "Automática", "cvt": "CVT", "dct": "Doble embrague"}
_cache: dict[int, list[dict]] = {}


def market_on_day(day: int) -> list[dict]:
    if day in _cache:
        return _cache[day]
    cars = [dict(c) for c in generate()["listings"]]
    for d in range(1, day + 1):
        rnd = random.Random(SEED * 31 + d)
        kept = []
        for c in cars:
            r = rnd.random()
            if r < 0.02:
                continue                                              # sold / removed
            if r < 0.05:
                c["price"] = round(c["price"] * (1 - rnd.uniform(0.02, 0.05)), -4)
            kept.append(c)
        fresh = [dict(x) for x in generate(n_per_model=3, seed=SEED + 1000 + d)["listings"]]
        for i, x in enumerate(fresh):
            x["id"] = f"N{d:02d}{i:03d}"
            x["first_seen"] = (TODAY + timedelta(days=d)).isoformat()
            x["dom"] = 0
        cars = kept + fresh
    _cache[day] = cars
    return cars


class DemoSyntheticConnector:
    caps = Caps(full_sync=True, has_photos=False)

    def __init__(self, code: str):
        assert code in LABEL
        self.code = code
        self.label = LABEL[code]

    def next_cursor(self, cursor: str | None) -> str:
        return str(int(cursor or 0) + 1)

    def fetch(self, cursor: str | None) -> Iterable[RawRecord]:
        day = int(cursor or 0)
        for c in market_on_day(day):
            if self.label not in c["sources"]:
                continue
            primary = c["sources"][0] == self.label
            price = c["price"] if primary else round(c["price"] * 1.01, -4)   # cross-posts differ slightly
            ph = hashlib.sha256(f"photo-{c['id']}".encode()).hexdigest()[:16]
            yield RawRecord(f"{self.code}-{c['id']}", {
                "id": f"{self.code}-{c['id']}", "titulo": f"{c['make']} {c['model']} {c['version']} {c['year']}",
                "marca": c["make"], "modelo": c["model"], "version": c["version"], "anio": c["year"],
                "precio": price, "moneda": "CLP", "kilometraje": c["km"],
                "combustible": FUEL_ES[c["fuel"]], "transmision": TRANS_ES[c["transmission"]], "traccion": c["drivetrain"],
                "color": c["color"], "region": c["region"], "comuna": c["commune"],
                "vendedor": {"tipo": "automotora" if c["seller"] == "dealer" else "particular",
                             "id": c["seller_name"] if c["seller"] == "dealer" else f"p-{c['id']}"},
                "publicado": c["first_seen"], "duenos": c["owners"], "duenos_origen": c["owners_prov"],
                "historial": c["history_status"], "siniestro": c["accident"], "fotos": c["photos"],
                "foto_hashes": [ph] if c["photos"] > 1 else [],
                "descripcion": RISKY_TEXT if c["risky_text"] else "Auto en buen estado, mantenciones al día.",
                "url": None})

    def parse(self, raw: RawRecord) -> ParsedListing | Rejection:
        p = raw.payload
        try:
            pub = datetime.combine(datetime.fromisoformat(p["publicado"]).date(), time(12), tzinfo=timezone.utc)
            return ParsedListing(
                external_id=raw.external_id, make=p["marca"], model=p["modelo"], version=p.get("version"),
                model_year=int(p["anio"]), price=float(p["precio"]), currency=p.get("moneda", "CLP"),
                title=p.get("titulo"), description=p.get("descripcion"), url=p.get("url"),
                mileage_km=p.get("kilometraje"), fuel=map_enum(p.get("combustible"), FUEL),
                transmission=map_enum(p.get("transmision"), TRANSMISSION),
                drivetrain=map_enum(p.get("traccion"), DRIVETRAIN), color=p.get("color"),
                region_code=p.get("region"), commune=p.get("comuna"),
                seller_kind="dealer" if p["vendedor"]["tipo"] == "automotora" else "private",
                seller_ref=p["vendedor"]["id"], published_at=pub,
                owners=p.get("duenos"), owners_prov=p.get("duenos_origen") or "unavailable",
                history_status=p.get("historial") or "not_checked", accident=p.get("siniestro"),
                photo_count=int(p.get("fotos") or 0),
                photo_phashes=[bytes.fromhex(h) for h in p.get("foto_hashes", [])])
        except (KeyError, TypeError, ValueError) as e:
            return Rejection(raw.external_id, [f"parse_error:{e}"])
