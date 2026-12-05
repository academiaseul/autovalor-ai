"""Dealer inventory upload (CSV, ';' or ',' separated, Spanish headers).

Required columns: stock, marca, modelo, anio, precio
Optional: version, km, combustible, transmision, region, comuna, color, duenos, patente
Each upload is a full sync *for that dealer*: units missing from the file are marked removed.
"""
from __future__ import annotations

import csv
import io
from typing import Iterable

from app.ingestion.base import Caps, ParsedListing, RawRecord, Rejection
from app.normalization.rules import FUEL, TRANSMISSION, map_enum

REQUIRED = {"stock", "marca", "modelo", "anio", "precio"}


def _int(v):
    v = (v or "").replace(".", "").replace("$", "").replace(" ", "").strip()
    return int(v) if v else None


class DealerCsvConnector:
    code = "dealer_csv"
    caps = Caps(full_sync=True)

    def __init__(self, text: str, dealer_ref: str):
        self.text, self.scope = text, dealer_ref

    def next_cursor(self, cursor):
        return cursor

    def fetch(self, cursor) -> Iterable[RawRecord]:
        sample = self.text[:2048]
        dialect = csv.Sniffer().sniff(sample, delimiters=";,")
        reader = csv.DictReader(io.StringIO(self.text), dialect=dialect)
        cols = {c.strip().lower() for c in reader.fieldnames or []}
        if not REQUIRED <= cols:
            raise ValueError(f"missing columns: {sorted(REQUIRED - cols)}")
        for row in reader:
            row = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
            yield RawRecord(f"{self.scope}:{row['stock']}", row)

    def parse(self, raw: RawRecord) -> ParsedListing | Rejection:
        r = raw.payload
        try:
            owners = _int(r.get("duenos"))
            return ParsedListing(
                external_id=raw.external_id, make=r["marca"], model=r["modelo"], version=r.get("version") or None,
                model_year=int(r["anio"]), price=float(_int(r["precio"]) or 0), mileage_km=_int(r.get("km")),
                fuel=map_enum(r.get("combustible"), FUEL), transmission=map_enum(r.get("transmision"), TRANSMISSION),
                color=r.get("color") or None, region_code=(r.get("region") or "RM").upper(), commune=r.get("comuna") or None,
                seller_kind="dealer", seller_ref=self.scope, title=f"{r['marca']} {r['modelo']} {r.get('version', '')} {r['anio']}",
                owners=owners, owners_prov="seller_declared" if owners is not None else "unavailable",
                plate=r.get("patente") or None)
        except (KeyError, ValueError) as e:
            return Rejection(raw.external_id, [f"parse_error:{e}"])
