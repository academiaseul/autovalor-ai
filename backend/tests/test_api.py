from conftest import token, uid


def test_health(client):
    assert client.get("/v1/health").json() == {"status": "ok"}


def test_search_filters_and_shape(client):
    r = client.get("/v1/listings", params={"model": "RAV4", "year_min": 2019, "price_max": 25_000_000, "sort": "price"}).json()
    assert r["total"] > 0
    prices = [i["price"]["amount"] for i in r["items"]]
    assert prices == sorted(prices) and max(prices) <= 25_000_000
    it = r["items"][0]
    assert it["model"] == "RAV4" and it["model_year"] >= 2019 and it["synthetic"] is True
    assert it["valuation"]["basis"] == "asking_market" and it["opportunity"]["label"]


def test_search_counts_each_car_once(client, conn):
    total = client.get("/v1/listings", params={"limit": 1}).json()["total"]
    active = conn.execute("SELECT count(*) AS n FROM listings WHERE status = 'active' AND seller_ref NOT LIKE 'org:%'").fetchone()["n"]
    assert total < active                                          # duplicates collapsed into one car


def test_detail_history_comparables(client):
    lid = client.get("/v1/listings", params={"sort": "score", "limit": 1}).json()["items"][0]["id"]
    d = client.get(f"/v1/listings/{lid}").json()
    assert d["opportunity"]["components"]["price"] >= 0 and d["history_status"] and d["first_seen_at"] and len(d["opportunity"]["negotiation"]) == 2
    assert client.get(f"/v1/listings/{lid}/price-history").json()["prices"]
    comps = client.get(f"/v1/listings/{lid}/comparables").json()["items"]
    assert 5 <= len(comps) <= 20 and {"year", "km", "version", "region"} <= set(comps[0]["adjustments"])
    assert client.get("/v1/listings/not-a-uuid").status_code == 404


def test_value_my_car(client):
    r = client.post("/v1/valuations", json={"make": "Mazda", "model": "CX-5", "model_year": 2019, "mileage_km": 80000})
    assert r.status_code == 200
    v = r.json()
    assert v["p25"]["amount"] <= v["estimate"]["amount"] <= v["p75"]["amount"] and v["comparables"] >= 5
    low = client.post("/v1/valuations", json={"make": "Mazda", "model": "CX-5", "model_year": 2019, "mileage_km": 30000}).json()
    assert low["estimate"]["amount"] > v["estimate"]["amount"]
    assert client.post("/v1/valuations", json={"make": "Toyota", "model": "RAV4", "model_year": 2001}).status_code == 422
    assert client.post("/v1/valuations", json={"make": "Fiat", "model": "Uno", "model_year": 2015}).status_code == 422


def test_market_endpoints(client):
    o = client.get("/v1/market/overview").json()
    assert o["kpis"]["active_cars"] > 700 and o["kpis"]["includes_synthetic"] is True
    opp = client.get("/v1/market/opportunities", params={"since_days": 365}).json()["items"]
    assert all(i["opportunity"]["band"] in ("exceptional", "attractive") for i in opp)
    dep = client.get("/v1/market/depreciation").json()["items"]
    assert len(dep) == 6 and all(0.02 <= d["annual_rate"] <= 0.2 for d in dep)
    assert client.get("/v1/market/trends", params={"model_id": 1}).json()["series"]
    seg = client.get("/v1/market/segments", params={"model_id": 1}).json()
    assert len(seg["years"]) >= 8 and all(y["p25"] <= y["median"] <= y["p75"] for y in seg["years"])


def test_alerts_auth_limits_and_matching(client, conn):
    assert client.get("/v1/alerts").status_code == 401
    h = {"Authorization": f"Bearer {token()}"}
    r = client.post("/v1/alerts", headers=h, json={"name": "SUV barato", "criteria": {"price_max": 16000000, "min_score": 70}})
    assert r.status_code == 201
    assert client.post("/v1/alerts", headers=h, json={"name": "otra", "criteria": {}}).status_code == 402   # free plan: 1
    assert client.post("/v1/alerts", headers={"Authorization": f"Bearer {token('u2', 'otro@example.cl')}"},
                       json={"name": "x", "criteria": {"colour": "red"}}).status_code == 422
    from app.alerts.matcher import match_and_notify
    n = match_and_notify(conn)
    assert n > 0 and match_and_notify(conn) == 0                  # never notified twice
    assert client.get("/v1/alerts", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client.get("/v1/alerts", headers={"Authorization": f"Bearer {token('not-a-uuid')}"}).status_code == 401


def test_admin_requires_staff(client):
    assert client.get("/v1/admin/sources").status_code == 403
    r = client.get("/v1/admin/sources", headers={"X-Admin-Token": "dev-admin-token"}).json()["items"]
    codes = {s["code"]: s for s in r}
    assert codes["mercadolibre_cl"]["enabled"] is False and codes["demo_a"]["active_listings"] > 0


def test_dealer_upload_endpoint(client, conn):
    h = {"Authorization": f"Bearer {token('dealer-1', 'ventas@automotora.cl')}"}
    client.get("/v1/alerts", headers=h)                           # provisions the user
    user_id = conn.execute("SELECT id FROM users WHERE auth_user_id = %s", (uid('dealer-1'),)).fetchone()["id"]
    org = conn.execute("INSERT INTO organizations (name, kind, country_code) VALUES ('Automotora Test','dealer','CL') RETURNING id").fetchone()["id"]
    conn.execute("INSERT INTO memberships VALUES (%s, %s, 'owner')", (user_id, org)); conn.commit()
    csv = "stock,marca,modelo,anio,km,precio\nA1,Hyundai,Tucson,2020,50000,16990000\n"
    r = client.post(f"/v1/dealers/{org}/inventory/upload", headers=h, files={"file": ("stock.csv", csv, "text/csv")})
    assert r.status_code == 200 and r.json()["new"] == 1
    inv = client.get(f"/v1/dealers/{org}/inventory", headers=h).json()["items"]
    assert inv[0]["recommended_price"] and inv[0]["competitors"] > 0
    other = {"Authorization": f"Bearer {token('intruder', 'intruso@example.cl')}"}
    assert client.get(f"/v1/dealers/{org}/inventory", headers=other).status_code == 403


def test_opportunity_map_deals_are_safe_and_consistent(client):
    d = client.get("/v1/market/opportunity-map", params={"limit": 50}).json()
    assert d["basis"] == "asking_market" and len(d["points"]) == client.get("/v1/listings", params={"limit": 1}).json()["total"]
    assert d["top"], "the synthetic market should contain some deals"
    scores = [t["score"] for t in d["top"]]
    assert scores == sorted(scores, reverse=True)
    for t in d["top"]:
        deal = t["deal"]
        assert t["band"] in ("exceptional", "attractive") and t["confidence"] >= 60
        assert t["fraud_risk"] < 30 and t["deviation_pct"] >= -30          # never a "too good to be true" price
        assert deal["buy_low"] <= deal["buy_high"] <= t["price"] + 25_000   # never advise paying over asking
        assert deal["sell_asking"] - deal["buy_high"] == deal["gross_margin"] > 0
    one = client.get("/v1/market/opportunity-map", params={"model_id": 1}).json()
    assert all(p["model"] == one["points"][0]["model"] for p in one["points"])
