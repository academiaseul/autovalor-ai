import pytest
import psycopg

from app.catalogue.matcher import Catalogue
from app.identity.dedup import pair_score
from app.ingestion import runner
from app.ingestion.connectors.dealer_csv import DealerCsvConnector
from app.ingestion.connectors.demo_synthetic import DemoSyntheticConnector


def test_day0_ingestion_and_dedup(market, conn):
    d0 = market["day0"]
    assert sum(r["fetched"] for r in d0) == sum(r["new"] for r in d0) > 800
    assert sum(r["rejected"] for r in d0) == 0
    merged = sum(r["merged"] for r in d0)
    assert merged >= 60                                          # 70 cross-posted cars in the synthetic market
    n = conn.execute("SELECT count(*) AS n FROM listing_clusters").fetchone()["n"]
    assert n == conn.execute("SELECT count(*) AS n FROM listing_cluster_members").fetchone()["n"] // 2


def test_day1_incremental(market, conn):
    d1 = market["day1"]
    assert sum(r["unchanged"] for r in d1) > 700                 # hash-skip: no reprocessing of unchanged ads
    assert sum(r["removed"] for r in d1) > 0 and sum(r["new"] for r in d1) > 0
    cut = conn.execute("""SELECT count(*) AS n FROM (SELECT listing_id FROM listing_price_history
                          GROUP BY listing_id HAVING count(*) > 1) x""").fetchone()["n"]
    assert cut > 0
    removed = conn.execute("""SELECT count(*) AS n FROM listing_status_history WHERE status = 'removed'""").fetchone()["n"]
    assert removed == sum(r["removed"] for r in d1)


def test_rerun_same_cursor_is_idempotent(market, conn):
    before = conn.execute("SELECT count(*) AS n FROM listing_price_history").fetchone()["n"]
    res = runner.run(conn, DemoSyntheticConnector("demo_a"), "1")
    assert res.new == 0 and res.updated == 0 and res.removed == 0 and res.unchanged == res.fetched
    assert conn.execute("SELECT count(*) AS n FROM listing_price_history").fetchone()["n"] == before


def test_every_active_listing_has_valuation_or_is_insufficient(market, conn):
    r = conn.execute("""SELECT count(*) FILTER (WHERE estimate IS NOT NULL) AS valued, count(*) AS total
                        FROM listing_current_analytics""").fetchone()
    assert r["valued"] / r["total"] > 0.98


def test_legal_gate(market, conn):
    with pytest.raises(runner.SourceNotApproved):
        runner.run(conn, type("C", (), {"code": "mercadolibre_cl"})(), None)
    with pytest.raises(psycopg.errors.CheckViolation):
        conn.execute("UPDATE sources SET enabled = true WHERE code = 'mercadolibre_cl'")


CSV = """stock;marca;modelo;version;anio;km;precio;region;comuna;duenos;patente
S1;Toyota;RAV4;2.5 Hybrid XLE AWD;2021;45.000;$24.990.000;RM;Maipú;1;ABCD12
S2;Mazda;CX5;2.0 R 2WD 6AT;2019;80000;15990000;RM;Maipú;2;
S3;Fiat;Uno;Way;2015;90000;5990000;RM;Maipú;;
S4;Kia;Sportage;2.0 EX 6AT;2020;60000;1500;RM;Maipú;;
"""


def test_dealer_csv_upload_and_scoped_removal(market, conn):
    res = runner.run(conn, DealerCsvConnector(CSV, "org:test"), None)
    assert (res.new, res.rejected) == (2, 2)
    assert res.rejections == {"model_not_in_catalogue": 1, "price_out_of_range": 1}
    rav = conn.execute("SELECT version_id, vehicle_id, owners_prov FROM listings WHERE external_id = 'org:test:S1'").fetchone()
    assert rav["version_id"] and rav["vehicle_id"] and rav["owners_prov"] == "seller_declared"
    other_before = conn.execute("SELECT count(*) AS n FROM listings WHERE status='active' AND seller_ref <> 'org:test'").fetchone()["n"]
    res2 = runner.run(conn, DealerCsvConnector(CSV.replace("S2;Mazda", "S9;Mazda"), "org:test"), None)
    assert res2.removed == 1 and res2.new == 1                    # S2 sold, S9 arrived
    after = conn.execute("SELECT count(*) AS n FROM listings WHERE status='active' AND seller_ref <> 'org:test'").fetchone()["n"]
    assert after == other_before                                  # removal scoped to this dealer only


def test_catalogue_matcher(conn):
    cat = Catalogue(conn)
    m = cat.match("MAZDA", "CX5", "2.0 R 2WD automática", transmission="automatic")
    assert m.model_id and m.version_id and m.trim_level == "mid"
    assert cat.match("Toyota", "Corolla Cross").model_id is None
    assert cat.match("Tesla", "Model 3").make_id is None


def test_pair_score():
    a = dict(vehicle_id=None, photo_phashes=[b"x"], mileage_km=50000, price_current=10e6, version_id=1, color="Rojo")
    assert pair_score(a, dict(a)) == 1.0
    b = dict(a, photo_phashes=[b"y"], mileage_km=51000, price_current=10.5e6, color="Azul")
    assert pair_score(a, b) < 0.7
