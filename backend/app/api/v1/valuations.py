from fastapi import APIRouter, Depends, HTTPException

from app.catalogue.matcher import Catalogue
from app.core.db import get_conn
from app.valuation.service import value_request

from .schemas import ValuationRequest

router = APIRouter(prefix="/valuations", tags=["valuations"])


@router.post("")
def value_my_car(req: ValuationRequest, conn=Depends(get_conn)):
    """«¿Cuánto vale mi auto?». Returns 422 instead of guessing when comparables are insufficient."""
    m = Catalogue(conn).match(req.make, req.model, req.version)
    if m.model_id is None:
        raise HTTPException(422, {"code": "model_not_in_catalogue", "detail": "Modelo aún no cubierto"})
    spec = {"model_id": m.model_id, "model_year": req.model_year, "mileage_km": req.mileage_km,
            "version_id": m.version_id, "trim_level": m.trim_level, "region": req.region}
    v, params = value_request(conn, spec)
    if v is None:
        raise HTTPException(422, {"code": "insufficient_data", "detail": "Menos de 5 comparables: no entregamos una cifra"})
    row = conn.execute("""INSERT INTO valuations (request_spec, model_id, currency_code, basis, estimate, p10, p25, p75, p90,
                              comps_count, comps_effective, confidence)
                          VALUES (%s::jsonb, (SELECT id FROM valuation_models WHERE code = 'stat-comps-v1'), 'CLP',
                                  %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id::text, computed_at""",
                       (__import__("json").dumps(spec), v.basis, v.estimate, v.p10, v.p25, v.p75, v.p90,
                        v.comps_count, v.comps_effective, v.confidence)).fetchone()
    money = lambda x: {"amount": x, "currency": "CLP"}
    return {"id": row["id"], "computed_at": row["computed_at"], "basis": v.basis, "estimate": money(v.estimate),
            "p10": money(v.p10), "p25": money(v.p25), "p75": money(v.p75), "p90": money(v.p90),
            "confidence": v.confidence, "comparables": v.comps_count, "version_matched": m.version_id is not None,
            "assumptions": {"annual_depreciation": params.annual_dep, "km_rate_per_10k": params.km_rate_10k},
            "top_comparables": [{"id": c.car.id, "model_year": c.car.model_year, "mileage_km": c.car.mileage_km,
                                 "price": c.car.price, "adjusted": round(c.adjusted_price, -3), "weight": round(c.weight, 3),
                                 "factors": c.factors} for c in v.comparables[:6]],
            "note": "Valor de mercado de publicación; no es un precio de transacción confirmado."}
