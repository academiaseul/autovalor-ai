"""Synthetic Chilean used-car market (development only, never real data)."""
from __future__ import annotations

import math
import random
from datetime import date, timedelta

TODAY = date(2026, 12, 5)
SEED = 20261205

# model: (make, name, body, synthetic new price CLP for a 'mid' trim in 2026, annual dep, versions)
MODELS = {
    1: ("Toyota", "RAV4", "SUV", 31_500_000, 0.070,
        [("2.0 LE CVT", "base", "gasoline", "cvt", "fwd", 1987), ("2.5 Hybrid XLE AWD", "mid", "hybrid", "cvt", "awd", 2487),
         ("2.5 Hybrid Limited AWD", "top", "hybrid", "cvt", "awd", 2487)]),
    2: ("Mazda", "CX-5", "SUV", 27_000_000, 0.085,
        [("2.0 R 2WD 6MT", "base", "gasoline", "manual", "fwd", 1998), ("2.0 R 2WD 6AT", "mid", "gasoline", "automatic", "fwd", 1998),
         ("2.5 GT AWD 6AT", "top", "gasoline", "automatic", "awd", 2488)]),
    3: ("Hyundai", "Tucson", "SUV", 25_500_000, 0.095,
        [("2.0 GL 6MT", "base", "gasoline", "manual", "fwd", 1999), ("2.0 GLS 6AT", "mid", "gasoline", "automatic", "fwd", 1999),
         ("1.6T Limited 4WD 7DCT", "top", "gasoline", "dct", "awd", 1598)]),
    4: ("Suzuki", "Swift", "Hatchback", 13_200_000, 0.080,
        [("1.2 GA 5MT", "base", "gasoline", "manual", "fwd", 1197), ("1.2 GLX 5MT", "mid", "gasoline", "manual", "fwd", 1197),
         ("1.2 GLX CVT Hybrid", "top", "hybrid", "cvt", "fwd", 1197)]),
    5: ("Kia", "Sportage", "SUV", 25_900_000, 0.095,
        [("2.0 LX 6MT", "base", "gasoline", "manual", "fwd", 1999), ("2.0 EX 6AT", "mid", "gasoline", "automatic", "fwd", 1999),
         ("1.6T GT-Line AWD 7DCT", "top", "gasoline", "dct", "awd", 1598)]),
    6: ("Toyota", "Hilux", "Pickup", 33_500_000, 0.060,
        [("2.4 DX 4x2 6MT", "base", "diesel", "manual", "4x2", 2393), ("2.4 SR 4x4 6MT", "mid", "diesel", "manual", "4x4", 2393),
         ("2.8 SRX 4x4 6AT", "top", "diesel", "automatic", "4x4", 2755)]),
}
TRIM = {"base": 0.90, "mid": 1.0, "top": 1.13}
REGIONS = [("RM", "Metropolitana", 0.46, 1.00), ("V", "Valparaíso", 0.11, 0.99), ("VIII", "Biobío", 0.10, 0.985),
           ("II", "Antofagasta", 0.06, 1.04), ("IV", "Coquimbo", 0.06, 1.01), ("X", "Los Lagos", 0.06, 1.02),
           ("VII", "Maule", 0.05, 0.98), ("IX", "Araucanía", 0.05, 0.985), ("VI", "O'Higgins", 0.05, 0.98)]
COMMUNES = {"RM": ["Las Condes", "Providencia", "Maipú", "Ñuñoa", "La Florida", "Vitacura", "Puente Alto"],
            "V": ["Viña del Mar", "Valparaíso", "Quilpué"], "VIII": ["Concepción", "Talcahuano", "Los Ángeles"],
            "II": ["Antofagasta", "Calama"], "IV": ["La Serena", "Coquimbo"], "X": ["Puerto Montt", "Osorno"],
            "VII": ["Talca", "Curicó"], "IX": ["Temuco"], "VI": ["Rancagua"]}
COLORS = ["Blanco", "Gris plata", "Negro", "Gris oscuro", "Rojo", "Azul"]
SOURCES = ["Fuente demo A", "Fuente demo B", "Fuente demo C"]
RISKY_TEXT = "Estoy fuera del país, envío el auto tras un depósito de reserva."


def true_value(model_id: int, trim: str, year: int, km: int, region_factor: float) -> float:
    _, _, _, new, dep, _ = MODELS[model_id]
    age = TODAY.year - year
    v = new * TRIM[trim] * 0.88 * (1 - dep) ** max(0, age - 1)     # first-year drop then yearly
    expected_km = 14_000 * max(age, 0.5)
    v *= math.exp(-0.012 * (km - expected_km) / 10_000)
    return v * region_factor


def generate(n_per_model: int = 130, seed: int = SEED) -> dict:
    rnd = random.Random(seed)
    listings = []
    lid = 0
    for mid, (make, name, body, _, _, versions) in MODELS.items():
        for _ in range(n_per_model):
            lid += 1
            year = rnd.choices(range(2015, 2026), weights=[3, 4, 5, 6, 7, 8, 9, 9, 9, 8, 5])[0]
            vname, trim, fuel, trans, drive, cc = rnd.choice(versions)
            age = TODAY.year - year
            km = max(3_000, int(rnd.gauss(14_000 * max(age, 0.6), 5_500 * max(age, 1) ** 0.6)))
            km = round(km, -2)
            reg = rnd.choices(REGIONS, weights=[r[2] for r in REGIONS])[0]
            tv = true_value(mid, trim, year, km, reg[3])
            dealer = rnd.random() < 0.42
            markup = 1.06 if dealer else 1.03
            ask = tv * markup * math.exp(rnd.gauss(0, 0.065))
            risky = False
            if rnd.random() < 0.018:                                  # planted scam pattern
                ask, risky = tv * rnd.uniform(0.55, 0.68), True
            elif rnd.random() < 0.05:                                  # genuinely motivated seller
                ask = tv * rnd.uniform(0.80, 0.88)
            dom = int(rnd.expovariate(1 / 32))
            first_seen = TODAY - timedelta(days=min(dom, 150))
            original = ask
            history = [(first_seen.isoformat(), round(ask, -4))]
            if dom > 20 and rnd.random() < 0.45:
                cuts = rnd.randint(1, 3)
                for k in range(cuts):
                    ask *= 1 - rnd.uniform(0.02, 0.05)
                    d = first_seen + timedelta(days=int(dom * (k + 1) / (cuts + 1)))
                    history.append((d.isoformat(), round(ask, -4)))
            ask = round(ask, -4)
            owners = rnd.choices([1, 2, 3, 4], weights=[45, 33, 15, 7])[0] if age > 1 else 1
            owners_prov = rnd.choices(["verified", "seller_declared", "unavailable"], weights=[25, 45, 30])[0]
            hist = "verified_clean" if owners_prov == "verified" else "not_checked"
            accident = None
            if owners_prov == "verified" and rnd.random() < 0.12:
                hist, accident = "verified_issues", True
            photos = 1 if risky else rnd.randint(4, 24)
            quality = round(min(1, 0.45 + 0.1 * (owners_prov != "unavailable") + 0.15 * (owners_prov == "verified")
                                + min(photos, 12) / 60 + rnd.uniform(0, 0.1)), 2)
            listings.append(dict(
                id=f"D{lid:04d}", synthetic=True, model_id=mid, make=make, model=name, body=body,
                version=vname, trim=trim, fuel=fuel, transmission=trans, drivetrain=drive, engine_cc=cc,
                year=year, km=km, km_prov="seller_declared", color=rnd.choice(COLORS),
                region=reg[0], region_name=reg[1], commune=rnd.choice(COMMUNES[reg[0]]),
                seller="dealer" if dealer else "private",
                seller_name=(f"Automotora Demo {rnd.randint(1, 40)}" if dealer else "Particular"),
                source=rnd.choice(SOURCES), price=ask, price_original=round(original, -4),
                price_history=history, first_seen=first_seen.isoformat(), dom=dom,
                owners=None if owners_prov == "unavailable" else owners, owners_prov=owners_prov,
                history_status=hist, accident=accident,
                inspection="vigente" if rnd.random() < 0.85 else "vencida",
                photos=photos, data_quality=quality, risky_text=risky,
                true_value=round(tv, -4),            # ground truth of the generator (dev only)
                sources=[], url=None))
    # cross-posted duplicates: same car on another source → cluster, not double counted
    for l in rnd.sample(listings, k=int(len(listings) * 0.09)):
        other = rnd.choice([s for s in SOURCES if s != l["source"]])
        l["sources"] = [other]
    for l in listings:
        l["sources"] = [l["source"]] + l["sources"]
    return {"listings": listings}


