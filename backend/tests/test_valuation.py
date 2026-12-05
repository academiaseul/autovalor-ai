from datetime import date
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from app.valuation import Car, Params, ListingSignals, value, score, negotiation_range  # noqa: E402
from app.valuation.statistical import weighted_quantile, remove_outliers  # noqa: E402

TODAY = date(2026, 12, 5)


def car(i, year=2020, km=60_000, price=20_000_000, **kw):
    return Car(id=str(i), model_id=1, model_year=year, mileage_km=km, price=price,
               last_seen=TODAY, **kw)


def test_weighted_quantile_equal_weights_is_median():
    assert weighted_quantile([1, 2, 3, 4, 5], [1] * 5, 0.5) == 3


def test_weighted_quantile_respects_weights():
    assert weighted_quantile([10, 20], [9, 1], 0.5) < 15


def test_outlier_removed():
    cars = [car(i, price=20_000_000 + i * 100_000) for i in range(10)] + [car(99, price=4_000_000)]
    kept, dropped = remove_outliers(cars, 3.5)
    assert dropped == 1 and all(c.id != "99" for c in kept)


def test_insufficient_comps_returns_none():
    pool = [car(i) for i in range(3)]
    assert value(car("s", price=None), pool, today=TODAY) is None


def test_estimate_and_deviation_sign():
    pool = [car(i, price=20_000_000 + (i % 5 - 2) * 300_000) for i in range(20)]
    cheap = car("s", price=17_000_000)
    v = value(cheap, pool, today=TODAY)
    assert 19_500_000 <= v.estimate <= 20_500_000
    assert v.deviation_pct < -10
    assert v.p10 <= v.p25 <= v.estimate <= v.p75 <= v.p90
    assert v.basis == "asking_market"


def test_mileage_adjustment_direction():
    pool = [car(i, km=60_000) for i in range(20)]
    low = value(car("a", km=30_000, price=None), pool, today=TODAY)
    high = value(car("b", km=120_000, price=None), pool, today=TODAY)
    assert low.estimate > high.estimate


def test_transaction_calibration_changes_basis():
    pool = [car(i) for i in range(20)]
    v = value(car("s", price=None), pool, Params(ask_to_sale_discount=0.05), today=TODAY)
    assert v.basis == "transaction_calibrated" and v.estimate < 20_000_000


def test_negotiation_never_above_asking():
    pool = [car(i) for i in range(20)]
    v = value(car("s", price=18_000_000), pool, today=TODAY)
    lo, hi = negotiation_range(18_000_000, v)
    assert lo <= hi <= 18_000_000


def base_signals(**kw):
    d = dict(deviation_pct=0, valuation_confidence=80, km_percentile=0.5, owners=1,
             owners_verified=True, history_status="verified_clean", segment_median_dom=30,
             days_on_market=10, data_quality=0.9, photo_count=12)
    d.update(kw)
    return ListingSignals(**d)


def test_bands_order():
    assert score(base_signals(deviation_pct=-18)).score > score(base_signals(deviation_pct=0)).score \
        > score(base_signals(deviation_pct=15)).score


def test_very_low_price_is_risk_not_deal():
    s = score(base_signals(deviation_pct=-40, risky_text=True, photo_count=1))
    assert s.band == "risk_review" and s.fraud_risk >= 50
    assert "precio_anormalmente_bajo" in s.fraud_signals


def test_price_component_saturates():
    a = score(base_signals(deviation_pct=-20)).components["price"]
    b = score(base_signals(deviation_pct=-35)).components["price"]
    assert a == b == 100


def test_low_confidence_marks_insufficient():
    assert score(base_signals(valuation_confidence=30)).band == "insufficient_data"


def test_unknown_owners_neutral():
    assert score(base_signals(owners=None)).components["owners"] == 50


def test_backtest_on_synthetic_market():
    import generate_synthetic as g
    d = g.enrich(g.generate(n_per_model=90))
    bt = g.backtest(d)
    assert bt["n"] > 400
    assert bt["mdape"] < 6.0, bt        # median abs % error vs generator ground truth
