"""Per-model depreciation curve and regional price index, fitted from the live pool.

Depreciation: OLS of ln(price) = a + b·age + c·(km/10 000) + trim effects removed by
dividing by the trim premium. annual_rate = 1 − e^b, km_rate = −c. Falls back to
defaults (and clamps to plausible bounds) when n < 30.
Region index: median of price / model-year median per region, shrunk toward 1.
"""
from __future__ import annotations

import math
from statistics import median

from .statistical import Params

MIN_OBS = 30


def _ols3(rows):
    """Solve normal equations for y = a + b·x1 + c·x2 (3×3, Cramer's rule)."""
    n = len(rows)
    s = lambda f: sum(f(r) for r in rows)
    sx1, sx2, sy = s(lambda r: r[0]), s(lambda r: r[1]), s(lambda r: r[2])
    s11, s22, s12 = s(lambda r: r[0] ** 2), s(lambda r: r[1] ** 2), s(lambda r: r[0] * r[1])
    s1y, s2y = s(lambda r: r[0] * r[2]), s(lambda r: r[1] * r[2])
    A = [[n, sx1, sx2], [sx1, s11, s12], [sx2, s12, s22]]
    B = [sy, s1y, s2y]

    def det(M):
        return (M[0][0] * (M[1][1] * M[2][2] - M[1][2] * M[2][1]) - M[0][1] * (M[1][0] * M[2][2] - M[1][2] * M[2][0])
                + M[0][2] * (M[1][0] * M[2][1] - M[1][1] * M[2][0]))
    d = det(A)
    if abs(d) < 1e-9:
        return None
    out = []
    for i in range(3):
        M = [row[:] for row in A]
        for j in range(3):
            M[j][i] = B[j]
        out.append(det(M) / d)
    return out


def fit_curve(cars, current_year: int, defaults: Params) -> tuple[float, float, int]:
    rows = [(current_year - c.model_year, (c.mileage_km or 0) / 10_000,
             math.log(c.price / defaults.trim_premium.get(c.trim_level or "mid", 1.0)))
            for c in cars if c.price and c.mileage_km is not None]
    if len(rows) < MIN_OBS:
        return defaults.annual_dep, defaults.km_rate_10k, len(rows)
    sol = _ols3(rows)
    if sol is None:
        return defaults.annual_dep, defaults.km_rate_10k, len(rows)
    _, b, c = sol
    annual = min(0.20, max(0.02, 1 - math.exp(b)))
    km_rate = min(0.04, max(0.002, -c))
    return round(annual, 4), round(km_rate, 4), len(rows)


def fit_region_index(cars, shrink: float = 30) -> dict:
    groups = {}
    for c in cars:
        groups.setdefault((c.model_id, c.model_year), []).append(c)
    ratios: dict[str, list[float]] = {}
    for g in groups.values():
        if len(g) < 5:
            continue
        m = median(x.price for x in g)
        for x in g:
            if x.region:
                ratios.setdefault(x.region, []).append(x.price / m)
    idx = {}
    for r, v in ratios.items():
        w = len(v) / (len(v) + shrink)
        idx[r] = round(1 + w * (median(v) - 1), 4)
    return idx
