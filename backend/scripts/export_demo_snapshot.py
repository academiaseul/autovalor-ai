"""Export a read-only snapshot of a running AutoValor API for the web app's demo mode.

The snapshot lets the Next.js app run with no backend (e.g. a Vercel preview). It only
contains what the API returned for the SYNTHETIC demo market; the valuation form is
pre-computed by the real engine on a grid (model x year x km rounded to 10.000 km,
Región Metropolitana, no version), and the web app says so.

Usage: python -I backend/scripts/export_demo_snapshot.py http://localhost:8000 <admin-token>
       -> frontend/demo/snapshot.json
"""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = sys.argv[1].rstrip("/") + "/v1" if len(sys.argv) > 1 else "http://localhost:8000/v1"
ADMIN = sys.argv[2] if len(sys.argv) > 2 else ""


def get(path, admin=False):
    req = urllib.request.Request(BASE + path, headers={"X-Admin-Token": ADMIN} if admin else {})
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def post(path, body):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"error": json.load(e).get("detail", {}).get("code", "error")}


models = get("/catalogue/models")["items"]
search, off = [], 0
while off is not None:
    page = get(f"/listings?sort=score&limit=50&offset={off}")
    search += [x["id"] for x in page["items"]]
    off = page["next_offset"]

details, history, comps = {}, {}, {}
todo = list(search)
while todo:
    i = todo.pop()
    if i in details:
        continue
    details[i] = get(f"/listings/{i}")
    history[i] = get(f"/listings/{i}/price-history")
    comps[i] = get(f"/listings/{i}/comparables")["items"][:8]       # the page shows the top 8
    if i in search:                      # comparables of listed cars must open too (one level)
        todo += [c["id"] for c in comps[i] if c["id"] not in details]

grid = {}
for m in models:
    for year in range(2010, 2027):
        for km in range(0, 260_000, 10_000):
            r = post("/valuations", {"make": m["make"], "model": m["model"], "model_year": year,
                                     "mileage_km": km, "version": None, "region": "RM"})
            if "error" not in r:
                r = {k: r[k] for k in ("basis", "estimate", "p10", "p25", "p75", "p90", "confidence",
                                       "comparables", "version_matched", "assumptions", "note")} | {
                    "top_comparables": r["top_comparables"][:3]}
            grid[f"{m['id']}|{year}|{km}"] = r

snap = {
    "meta": {"synthetic": True, "note": "Datos sintéticos de demostración exportados de la API."},
    "search_order": search,             # canonical active listings, already sorted by score
    "details": details, "history": history, "comparables": comps,
    "overview": get("/market/overview"),
    "opportunities": get("/market/opportunities?since_days=30&limit=6"),
    "price_cuts": get("/market/price-cuts?limit=6"),
    "segments": {m["id"]: get(f"/market/segments?model_id={m['id']}") for m in models},
    "depreciation": get("/market/depreciation"),
    "opportunity_map": {"all": get("/market/opportunity-map?limit=50")} | {
        str(m["id"]): get(f"/market/opportunity-map?model_id={m['id']}&limit=50") for m in models},
    "models": {"items": models},
    "admin": {p: get("/admin" + p, admin=True) for p in ("/sources", "/dq-checks", "/dedup", "/valuation-health")},
    "valuation_grid": grid,
}
out = ROOT / "frontend" / "demo" / "snapshot.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(snap, ensure_ascii=False, separators=(",", ":"), default=str))
print(f"wrote {out} ({out.stat().st_size // 1024} KB): {len(search)} listed, {len(details)} details, "
      f"{sum('error' not in v for v in grid.values())}/{len(grid)} grid valuations")
