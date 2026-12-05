"""Validation and normalisation rules applied to every parsed listing."""
from __future__ import annotations

import re
from datetime import date

from app.core.text import norm

FUEL = {"bencina": "gasoline", "gasolina": "gasoline", "diesel": "diesel", "petrolero": "diesel",
        "hibrido": "hybrid", "hibrida": "hybrid", "hibrido enchufable": "phev", "electrico": "electric",
        "gas": "lpg", "glp": "lpg", "gnc": "cng"}
TRANSMISSION = {"manual": "manual", "mecanica": "manual", "automatica": "automatic", "automatico": "automatic",
                "cvt": "cvt", "doble embrague": "dct", "dct": "dct", "secuencial": "amt"}
DRIVETRAIN = {"4x2": "4x2", "4x4": "4x4", "awd": "awd", "4wd": "4x4", "fwd": "fwd", "delantera": "fwd",
              "rwd": "rwd", "trasera": "rwd"}
RISK_PATTERNS = [r"fuera del pa[ií]s", r"dep[oó]sito (de reserva|previo)", r"transferencia (previa|antes)",
                 r"env[ií]o (el|del) auto", r"solo whatsapp", r"pago anticipado"]


def map_enum(value: str | None, table: dict) -> str | None:
    if not value:
        return None
    v = norm(value)
    return table.get(v) or next((t for k, t in table.items() if k in v), None)


def risky_text(text: str | None) -> bool:
    return bool(text) and any(re.search(p, text, re.I) for p in RISK_PATTERNS)


def hard_errors(price: float | None, year: int | None, km: int | None, currency: str) -> list[str]:
    errs = []
    if price is None or price <= 0:
        errs.append("price_missing")
    elif currency == "CLP" and not (500_000 <= price <= 400_000_000):
        errs.append("price_out_of_range")      # also catches UF/USD amounts typed as CLP
    if year is None or not (1980 <= year <= date.today().year + 1):
        errs.append("year_out_of_range")
    if km is not None and not (0 <= km <= 1_000_000):
        errs.append("mileage_out_of_range")
    return errs


def spec_inconsistent(year: int, km: int | None, today: date | None = None) -> bool:
    """km/year implausible (> 70.000 km per year of age, or ≥ 5.000 km on a car older than 3 years)."""
    if km is None:
        return False
    age = max(0.5, (today or date.today()).year - year)
    return km / age > 70_000 or (age > 3 and km < 5_000)
