from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Provenance = Literal["verified", "seller_declared", "inferred", "unavailable"]


class Money(BaseModel):
    amount: float
    currency: str = "CLP"


class Valuation(BaseModel):
    basis: Literal["asking_market", "transaction_calibrated"]
    estimate: Money
    p10: Money | None = None
    p25: Money | None = None
    p75: Money | None = None
    p90: Money | None = None
    confidence: int
    comparables: int
    deviation_pct: float | None = None
    computed_at: datetime | None = None
    model: str = "stat-comps-v1"


class Opportunity(BaseModel):
    score: int
    band: str
    label: str
    fraud_risk: int
    signals: list[str]
    negotiation: list[float] | None = None
    components: dict | None = None


class ListingSummary(BaseModel):
    id: str
    make: str
    model: str
    version: str | None
    model_year: int
    price: Money
    mileage_km: int | None
    mileage_provenance: Provenance
    owners: int | None
    owners_provenance: Provenance
    fuel: str | None
    transmission: str | None
    seller_kind: str
    region: str | None
    commune: str | None
    days_on_market: int
    sources: list[str]
    url: str | None
    synthetic: bool
    body: str | None = None
    valuation: Valuation | None
    opportunity: Opportunity | None


class ListingDetail(ListingSummary):
    color: str | None
    drivetrain: str | None
    history_status: str
    accident_reported: bool | None
    photo_count: int
    price_original: Money | None
    first_seen_at: datetime
    engine_cc: int | None
    trim_level: str | None
    dealer_name: str | None
    region_name: str | None


class ListingPage(BaseModel):
    total: int
    items: list[ListingSummary]
    next_offset: int | None


class ValuationRequest(BaseModel):
    make: str
    model: str
    model_year: int = Field(ge=1980, le=2100)
    mileage_km: int | None = Field(None, ge=0, le=1_000_000)
    version: str | None = None
    region: str | None = Field(None, description="Region code, e.g. RM, V, VIII")


class AlertIn(BaseModel):
    name: str = Field(max_length=80)
    criteria: dict = Field(description="model_ids, year_min, year_max, price_max, km_max, deviation_max_pct, min_score")
    channels: list[Literal["email", "push"]] = ["email"]
    frequency: Literal["instant", "daily", "weekly"] = "instant"
