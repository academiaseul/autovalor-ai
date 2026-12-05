"""Opportunity score (0-100) and a SEPARATE fraud-risk score (0-100).

Design rules
  * An unusually low price is not automatically a good deal: the price
    component saturates at -20 % deviation and anything below -30 % raises
    a fraud signal instead of more opportunity points.
  * Unknown information is scored neutral (50) and lowers the reliability
    component; it is never treated as good.
  * When valuation confidence is low or fraud risk is high, the band is
    replaced by 'insufficient_data' / 'risk_review' while the raw score is
    still returned for transparency.
  * Weights and thresholds are provisional; calibrate against outcomes
    (time-to-sale, realised resale margin) once data exists.
"""
from __future__ import annotations

from dataclasses import dataclass, field

SCORING_VERSION = "opp-v1"

WEIGHTS = {
    "price": 0.40,        # asking vs estimated market value
    "mileage": 0.10,      # km vs comparables of same year
    "owners": 0.05,
    "history": 0.10,      # verified history / condition
    "demand": 0.10,       # segment liquidity → resale potential
    "dynamics": 0.10,     # price cuts, listing age
    "reliability": 0.15,  # data completeness + valuation confidence
}

BANDS = [(90, "exceptional"), (75, "attractive"), (60, "fair"), (40, "expensive"), (0, "poor")]
BAND_LABEL_ES = {
    "exceptional": "Oportunidad potencial excepcional",
    "attractive": "Oportunidad atractiva",
    "fair": "Precio justo de mercado",
    "expensive": "Relativamente caro",
    "poor": "Bajo valor o riesgos relevantes",
    "insufficient_data": "Datos insuficientes",
    "risk_review": "Revisar: señales de riesgo",
}


@dataclass
class ListingSignals:
    deviation_pct: float                 # (asking - estimate) / estimate * 100
    valuation_confidence: int            # 0..100
    km_percentile: float | None          # 0 = lowest km among comps, 1 = highest
    owners: int | None
    owners_verified: bool = False
    history_status: str = "not_checked"  # verified_clean | verified_issues | not_checked | pending
    accident_reported: bool | None = None
    segment_median_dom: float | None = None   # days on market for the segment
    days_on_market: int = 0
    price_cuts_pct: float = 0.0          # total cut from original asking, %
    data_quality: float = 0.6            # 0..1
    photo_count: int = 0
    # fraud-related raw signals
    duplicate_photos_other_seller: bool = False
    spec_inconsistency: bool = False     # e.g. year outside generation, km impossible
    risky_text: bool = False             # "depósito previo", "estoy fuera del país"...
    seller_account_days: int | None = None


@dataclass
class Score:
    score: int
    band: str
    components: dict
    fraud_risk: int
    fraud_signals: list = field(default_factory=list)
    version: str = SCORING_VERSION

    @property
    def label_es(self) -> str:
        return BAND_LABEL_ES[self.band]


def _clip(x: float, lo: float = 0, hi: float = 100) -> float:
    return max(lo, min(hi, x))


def price_component(dev: float) -> float:
    # Fair price (0 %) → 65 so an average listing lands in the 'fair' band;
    # -17.5 % or lower → 100 (saturates, extra discount adds no points);
    # +32.5 % or higher → 0.
    return _clip(65 - 2.0 * max(dev, -20))


def fraud_risk(s: ListingSignals) -> tuple[int, list[str]]:
    pts, sig = 0, []
    if s.deviation_pct <= -30:
        pts += 35; sig.append("precio_anormalmente_bajo")
    elif s.deviation_pct <= -22:
        pts += 15; sig.append("precio_muy_bajo")
    if s.duplicate_photos_other_seller:
        pts += 35; sig.append("fotos_duplicadas_otro_vendedor")
    if s.spec_inconsistency:
        pts += 20; sig.append("especificaciones_inconsistentes")
    if s.risky_text:
        pts += 25; sig.append("texto_de_riesgo")
    if s.photo_count < 3:
        pts += 10; sig.append("pocas_fotos")
    if s.seller_account_days is not None and s.seller_account_days < 7:
        pts += 15; sig.append("cuenta_vendedor_nueva")
    return int(_clip(pts)), sig


def score(s: ListingSignals) -> Score:
    c: dict[str, float] = {}
    c["price"] = price_component(s.deviation_pct)
    c["mileage"] = 50 if s.km_percentile is None else _clip(100 * (1 - s.km_percentile))
    if s.owners is None:
        c["owners"] = 50
    else:
        c["owners"] = {0: 100, 1: 90, 2: 70, 3: 50}.get(s.owners, 30)
        if not s.owners_verified:
            c["owners"] = 50 + (c["owners"] - 50) * 0.5      # seller-declared counts half
    c["history"] = {"verified_clean": 90, "verified_issues": 20}.get(s.history_status, 50)
    if s.accident_reported:
        c["history"] = min(c["history"], 25)
    if s.segment_median_dom is None:
        c["demand"] = 50
    else:  # liquid segment (≤30 days) → 90 ; slow (≥90 days) → 20
        c["demand"] = _clip(90 - (s.segment_median_dom - 30) * (70 / 60), 20, 90)
    cut = _clip(s.price_cuts_pct * 8, 0, 40)                  # 5 % cut → +40
    stale = 0 if s.days_on_market < 45 else min(20, (s.days_on_market - 45) / 3)
    c["dynamics"] = _clip(50 + cut - stale)
    c["reliability"] = _clip(100 * (0.5 * s.data_quality + 0.5 * s.valuation_confidence / 100))

    total = sum(WEIGHTS[k] * v for k, v in c.items())
    value = int(round(total))
    band = next(b for t, b in BANDS if value >= t)

    risk, signals = fraud_risk(s)
    if s.valuation_confidence < 40:
        band = "insufficient_data"
    elif risk >= 50:
        band = "risk_review"
    return Score(value, band, {k: round(v, 1) for k, v in c.items()}, risk, signals)
