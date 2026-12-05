"""Match free-text make / model / version to the catalogue.

Make and model: exact alias lookup (normalised). Version: token similarity
against the country's versions of that model, constrained by fuel/transmission
when known. Returns a score so low-confidence matches can be reviewed.
"""
from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher

from app.core.text import norm


@dataclass
class Match:
    make_id: int | None
    model_id: int | None
    version_id: int | None
    score: float
    trim_level: str | None = None


class Catalogue:
    def __init__(self, conn, country: str = "CL"):
        self.makes = {norm(r["alias"]): r["make_id"] for r in conn.execute("SELECT alias, make_id FROM make_aliases")}
        self.makes.update({norm(r["name"]): r["id"] for r in conn.execute("SELECT id, name FROM makes")})
        self.models: dict[tuple[int, str], int] = {}
        for r in conn.execute("SELECT id, make_id, name FROM models"):
            self.models[(r["make_id"], norm(r["name"]))] = r["id"]
            self.models[(r["make_id"], norm(r["name"]).replace(" ", "").replace("-", ""))] = r["id"]
        self.versions: dict[int, list[dict]] = {}
        for r in conn.execute("SELECT id, model_id, name, trim_level, fuel, transmission FROM versions "
                              "WHERE country_code = %s", (country,)):
            self.versions.setdefault(r["model_id"], []).append(r)

    def match(self, make: str, model: str, version: str | None = None,
              fuel: str | None = None, transmission: str | None = None) -> Match:
        make_id = self.makes.get(norm(make))
        if make_id is None:
            return Match(None, None, None, 0.0)
        m = norm(model)
        model_id = self.models.get((make_id, m)) or self.models.get((make_id, m.replace(" ", "").replace("-", "")))
        if model_id is None:
            return Match(make_id, None, None, 0.3)
        if not version:
            return Match(make_id, model_id, None, 0.6)
        best, best_s = None, 0.0
        q = norm(version)
        qt = set(q.split())
        for v in self.versions.get(model_id, []):
            n = norm(v["name"])
            nt = set(n.split())
            s = 0.5 * SequenceMatcher(None, q, n).ratio() + 0.5 * len(qt & nt) / max(1, len(qt | nt))
            if fuel and v["fuel"] and fuel != v["fuel"]:
                s *= 0.7
            if transmission and v["transmission"] and transmission != v["transmission"]:
                s *= 0.8
            if s > best_s:
                best, best_s = v, s
        if best is None or best_s < 0.55:
            return Match(make_id, model_id, None, 0.6)
        return Match(make_id, model_id, best["id"], round(min(1.0, 0.4 + 0.6 * best_s), 3), best["trim_level"])
