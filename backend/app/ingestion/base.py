"""Connector contract. A new marketplace or country = a new module implementing this."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Iterable, Protocol


@dataclass
class RawRecord:
    external_id: str
    payload: dict


@dataclass
class ParsedListing:
    external_id: str
    make: str
    model: str
    model_year: int
    price: float
    currency: str = "CLP"
    version: str | None = None
    title: str | None = None
    description: str | None = None
    url: str | None = None
    mileage_km: int | None = None
    fuel: str | None = None
    transmission: str | None = None
    drivetrain: str | None = None
    color: str | None = None
    region_code: str | None = None
    commune: str | None = None
    seller_kind: str = "unknown"
    seller_ref: str | None = None
    published_at: datetime | None = None
    owners: int | None = None
    owners_prov: str = "unavailable"
    history_status: str = "not_checked"
    accident: bool | None = None
    photo_count: int = 0
    photo_phashes: list[bytes] = field(default_factory=list)
    plate: str | None = None


@dataclass
class Rejection:
    external_id: str
    reasons: list[str]


@dataclass
class Caps:
    full_sync: bool            # each run returns the full active inventory (enables removal detection)
    has_photos: bool = False


class Connector(Protocol):
    code: str
    caps: Caps

    def fetch(self, cursor: str | None) -> Iterable[RawRecord]: ...
    def parse(self, raw: RawRecord) -> ParsedListing | Rejection: ...
    def next_cursor(self, cursor: str | None) -> str | None: ...
