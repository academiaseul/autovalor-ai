"""Generate a clearly-labelled SYNTHETIC Chilean used-car market for development.

Nothing here is real market data. Prices come from a hand-set generative model
(new price × depreciation × mileage × trim × region × noise) so the valuation
engine can be tested against a known ground truth.

Usage:
  python -I backend/scripts/generate_synthetic.py            # writes prototype/data.js
  python -I backend/scripts/generate_synthetic.py --json out.json
"""
from __future__ import annotations

import json
import math
import random
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.valuation import Car, Params, ListingSignals, value, score, negotiation_range  # noqa: E402

from app.synthetic.market import (  # noqa: E402
    TODAY, SEED, MODELS, REGIONS, generate)


def enrich(data: dict) -> dict:
    ls = data["listings"]
    by_model = defaultdict(list)
    for l in ls:
        by_model[l["model_id"]].append(l)
    seg_dom = {m: median(x["dom"] for x in g) for m, g in by_model.items()}
    regidx = {r[0]: r[3] for r in REGIONS}
    params = Params(region_index=regidx)
    cars = {l["id"]: Car(id=l["id"], model_id=l["model_id"], model_year=l["year"], mileage_km=l["km"],
                         price=l["price"], trim_level=l["trim"], region=l["region"],
                         first_seen=date.fromisoformat(l["first_seen"]), last_seen=TODAY,
                         data_quality=l["data_quality"]) for l in ls}
    pool = list(cars.values())
    for l in ls:
        v = value(cars[l["id"]], pool, params, TODAY)
        if v is None:
            l["valuation"] = None
            continue
        comps = v.comparables
        kms = sorted(c.car.mileage_km for c in comps if abs(c.car.model_year - l["year"]) <= 1)
        pct = sum(1 for k in kms if k < l["km"]) / len(kms) if kms else None
        cut = (l["price_original"] - l["price"]) / l["price_original"] * 100
        s = score(ListingSignals(
            deviation_pct=v.deviation_pct, valuation_confidence=v.confidence, km_percentile=pct,
            owners=l["owners"], owners_verified=l["owners_prov"] == "verified",
            history_status=l["history_status"], accident_reported=l["accident"],
            segment_median_dom=seg_dom[l["model_id"]], days_on_market=l["dom"], price_cuts_pct=cut,
            data_quality=l["data_quality"], photo_count=l["photos"], risky_text=l["risky_text"]))
        lo, hi = negotiation_range(l["price"], v)
        l["valuation"] = dict(estimate=v.estimate, p10=v.p10, p25=v.p25, p75=v.p75, p90=v.p90,
                              confidence=v.confidence, deviation=v.deviation_pct, comps=v.comps_count,
                              comps_eff=v.comps_effective, basis=v.basis, offer=[lo, hi],
                              top_comps=[dict(id=c.car.id, adj=round(c.adjusted_price, -4),
                                              w=round(c.weight, 3), f=c.factors) for c in comps[:6]])
        l["score"] = dict(score=s.score, band=s.band, label=s.label_es, comp=s.components,
                          risk=s.fraud_risk, signals=s.fraud_signals)
    # 12-month synthetic median price index per model (for trend charts)
    rnd = random.Random(SEED + 1)
    trends = {}
    for m, g in by_model.items():
        base = median(x["price"] for x in g if x["year"] in (2019, 2020, 2021)) or median(x["price"] for x in g)
        drift = rnd.uniform(-0.004, 0.006)
        series, v = [], base * (1 - 11 * drift)
        for i in range(12):
            v *= 1 + drift + rnd.gauss(0, 0.006)
            series.append(round(v, -4))
        trends[m] = series
    data["trends"] = trends
    data["models"] = {m: dict(make=x[0], name=x[1], body=x[2], dep=x[4]) for m, x in MODELS.items()}
    data["meta"] = dict(generated_for=TODAY.isoformat(), seed=SEED, synthetic=True,
                        note="Datos sintéticos de demostración. No representan el mercado real.")
    return data


def backtest(data: dict) -> dict:
    """Error of the asking-market estimate vs the generator's latent 'fair asking' value."""
    errs = []
    for l in data["listings"]:
        if l.get("valuation") and not l["risky_text"]:
            target = l["true_value"] * (1.06 * .42 + 1.03 * .58)      # expected markup
            errs.append(abs(l["valuation"]["estimate"] - target) / target * 100)
    errs.sort()
    return {"n": len(errs), "mdape": round(median(errs), 2), "p90_ape": round(errs[int(.9 * len(errs))], 2)}


if __name__ == "__main__":
    d = enrich(generate())
    bt = backtest(d)
    d["meta"]["backtest"] = bt
    for l in d["listings"]:
        l.pop("true_value", None)             # never ship ground truth to the UI
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(d, ensure_ascii=False))
    else:
        out = ROOT / "prototype" / "data.js"
        out.write_text("window.AV_DEMO=" + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + ";\n")
        print(f"wrote {out} ({out.stat().st_size // 1024} KB)")
    print("backtest:", bt)
