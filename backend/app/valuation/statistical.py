"""Phase 1 statistical valuation: weighted, adjusted comparables.

The estimate is an *asking-price market value* (what comparable cars are
listed for), NOT a confirmed transaction price. A transaction-calibrated
estimate is only produced when a segment has a fitted ask→sale discount.

Pipeline for one subject vehicle:
  1. select candidate comparables (same model, year window, recent)
  2. drop outliers (robust z-score on log price, per model-year)
  3. adjust every comparable to the subject's year / mileage / version / region
  4. weight by similarity, recency and data reliability
  5. weighted median = estimate; weighted percentiles = ranges
  6. confidence score from effective sample size, dispersion and match quality
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date
from statistics import median
from typing import Iterable, Sequence


@dataclass(frozen=True)
class Car:
    id: str
    model_id: int
    model_year: int
    mileage_km: int | None
    price: float | None            # asking price (None for the "value my car" subject)
    version_id: int | None = None
    trim_level: str | None = None  # 'base' | 'mid' | 'top'
    region: str | None = None
    first_seen: date | None = None
    last_seen: date | None = None
    active: bool = True
    data_quality: float = 0.7      # 0..1 completeness / verification


@dataclass
class Params:
    year_window: int = 2
    max_age_days: int = 120             # comparables seen within this window
    km_scale: float = 30_000            # similarity decay for mileage gap
    recency_days: float = 60            # similarity decay for listing age
    annual_dep: float = 0.085           # default depreciation per model-year
    km_rate_10k: float = 0.012          # default price change per 10.000 km
    km_adj_cap: float = 0.15            # max ±15 % mileage adjustment
    outlier_z: float = 3.5
    min_comps: int = 5
    trim_premium: dict = field(default_factory=lambda: {"base": 0.94, "mid": 1.0, "top": 1.08})
    region_index: dict = field(default_factory=dict)   # {'RM':1.0,'II':1.04,...} fitted from data
    ask_to_sale_discount: float | None = None          # set only once calibrated


@dataclass
class Comparable:
    car: Car
    adjusted_price: float
    weight: float
    factors: dict


@dataclass
class Valuation:
    estimate: float
    p10: float
    p25: float
    p75: float
    p90: float
    comps_count: int
    comps_effective: float
    confidence: int
    basis: str
    comparables: list[Comparable]
    deviation_pct: float | None = None
    excluded_outliers: int = 0


# ---------------------------------------------------------------- helpers
def weighted_quantile(values: Sequence[float], weights: Sequence[float], q: float) -> float:
    """Weighted quantile with linear interpolation on the cumulative-weight midpoints."""
    pairs = sorted(zip(values, weights))
    total = sum(w for _, w in pairs)
    if total <= 0:
        raise ValueError("weights must sum to a positive number")
    cum, mids = 0.0, []
    for v, w in pairs:
        mids.append(((cum + w / 2) / total, v))
        cum += w
    if q <= mids[0][0]:
        return mids[0][1]
    if q >= mids[-1][0]:
        return mids[-1][1]
    for (q0, v0), (q1, v1) in zip(mids, mids[1:]):
        if q0 <= q <= q1:
            t = 0 if q1 == q0 else (q - q0) / (q1 - q0)
            return v0 + t * (v1 - v0)
    return mids[-1][1]


def kish_effective_n(weights: Iterable[float]) -> float:
    w = list(weights)
    s1, s2 = sum(w), sum(x * x for x in w)
    return 0.0 if s2 == 0 else s1 * s1 / s2


def remove_outliers(cars: list[Car], z: float) -> tuple[list[Car], int]:
    """Robust z on log(price) within each model-year group (MAD based)."""
    groups: dict[tuple[int, int], list[Car]] = {}
    for c in cars:
        groups.setdefault((c.model_id, c.model_year), []).append(c)
    kept, dropped = [], 0
    for grp in groups.values():
        if len(grp) < 5:                       # too few to judge: keep all
            kept.extend(grp)
            continue
        logs = [math.log(c.price) for c in grp]
        med = median(logs)
        mad = median(abs(x - med) for x in logs) or 1e-9
        for c, x in zip(grp, logs):
            if abs(0.6745 * (x - med) / mad) <= z:
                kept.append(c)
            else:
                dropped += 1
    return kept, dropped


# ---------------------------------------------------------------- engine
def select_candidates(subject: Car, pool: Iterable[Car], p: Params, today: date) -> list[Car]:
    out = []
    for c in pool:
        if c.id == subject.id or c.price is None or c.model_id != subject.model_id:
            continue
        if abs(c.model_year - subject.model_year) > p.year_window:
            continue
        seen = c.last_seen or today
        if (today - seen).days > p.max_age_days:
            continue
        out.append(c)
    return out


def adjust(subject: Car, comp: Car, p: Params) -> tuple[float, dict]:
    """Bring a comparable's asking price to the subject's characteristics."""
    f_year = (1 + p.annual_dep) ** (subject.model_year - comp.model_year)
    f_km = 1.0
    if subject.mileage_km is not None and comp.mileage_km is not None:
        delta_10k = (subject.mileage_km - comp.mileage_km) / 10_000
        f_km = math.exp(-p.km_rate_10k * delta_10k)
        f_km = min(1 + p.km_adj_cap, max(1 - p.km_adj_cap, f_km))
    f_trim = 1.0
    if subject.trim_level and comp.trim_level:
        f_trim = p.trim_premium.get(subject.trim_level, 1) / p.trim_premium.get(comp.trim_level, 1)
    f_region = 1.0
    if p.region_index and subject.region and comp.region:
        f_region = p.region_index.get(subject.region, 1) / p.region_index.get(comp.region, 1)
    factors = {"year": round(f_year, 4), "km": round(f_km, 4),
               "version": round(f_trim, 4), "region": round(f_region, 4)}
    return comp.price * f_year * f_km * f_trim * f_region, factors


def similarity_weight(subject: Car, comp: Car, p: Params, today: date) -> float:
    w = math.exp(-abs(subject.model_year - comp.model_year) / 1.0)
    if subject.mileage_km is not None and comp.mileage_km is not None:
        w *= math.exp(-abs(subject.mileage_km - comp.mileage_km) / p.km_scale)
    else:
        w *= 0.6
    if subject.version_id and comp.version_id:
        w *= 1.0 if subject.version_id == comp.version_id else 0.6
    elif subject.trim_level and comp.trim_level:
        w *= 1.0 if subject.trim_level == comp.trim_level else 0.7
    seen = comp.last_seen or today
    w *= math.exp(-max(0, (today - seen).days) / p.recency_days)
    w *= 0.5 + 0.5 * max(0.0, min(1.0, comp.data_quality))
    return w


def confidence_score(n_eff: float, rel_iqr: float, same_version_share: float,
                     subject_quality: float) -> int:
    """0-100. Each term is 0..1; weights sum to 1."""
    s_n = 1 - math.exp(-n_eff / 8)                      # ~0.7 at 10 effective comps
    s_disp = max(0.0, 1 - rel_iqr / 0.30)               # IQR ≥ 30 % of estimate → 0
    score = 0.45 * s_n + 0.30 * s_disp + 0.15 * same_version_share + 0.10 * subject_quality
    return int(round(100 * max(0.0, min(1.0, score))))


def value(subject: Car, pool: Iterable[Car], params: Params | None = None,
          today: date | None = None) -> Valuation | None:
    p = params or Params()
    today = today or date.today()
    candidates = select_candidates(subject, pool, p, today)
    candidates, dropped = remove_outliers(candidates, p.outlier_z)
    if len(candidates) < p.min_comps:
        return None                                     # → UI shows "datos insuficientes"

    comps = []
    for c in candidates:
        adj_price, factors = adjust(subject, c, p)
        comps.append(Comparable(c, adj_price, similarity_weight(subject, c, p, today), factors))

    prices = [c.adjusted_price for c in comps]
    weights = [c.weight for c in comps]
    est = weighted_quantile(prices, weights, 0.5)
    q = {k: weighted_quantile(prices, weights, v)
         for k, v in (("p10", .10), ("p25", .25), ("p75", .75), ("p90", .90))}

    basis = "asking_market"
    if p.ask_to_sale_discount is not None:
        k = 1 - p.ask_to_sale_discount
        est, q = est * k, {kk: vv * k for kk, vv in q.items()}
        basis = "transaction_calibrated"

    n_eff = kish_effective_n(weights)
    if subject.version_id:
        same = sum(1 for c in comps if c.car.version_id == subject.version_id) / len(comps)
    elif subject.trim_level:
        same = sum(1 for c in comps if c.car.trim_level == subject.trim_level) / len(comps)
    else:
        same = 0.0
    conf = confidence_score(n_eff, (q["p75"] - q["p25"]) / est, same, subject.data_quality)

    dev = None
    if subject.price:
        dev = round((subject.price - est) / est * 100, 2)

    comps.sort(key=lambda c: -c.weight)
    return Valuation(estimate=round(est, -4), comps_count=len(comps),
                     comps_effective=round(n_eff, 2), confidence=conf, basis=basis,
                     comparables=comps, deviation_pct=dev, excluded_outliers=dropped,
                     **{k: round(v, -4) for k, v in q.items()})


def negotiation_range(asking: float, v: Valuation) -> tuple[float, float]:
    """Suggested offer window: opening offer near P25, walk-away near the estimate
    (never above asking). Rounded to CLP 50.000."""
    lo = min(asking, v.p25)
    hi = min(asking, max(v.estimate, lo))
    r = lambda x: round(x / 50_000) * 50_000
    return r(lo), r(hi)
