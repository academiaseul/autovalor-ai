from fastapi import APIRouter, Depends

from app.core.db import get_conn

router = APIRouter(prefix="/catalogue", tags=["catalogue"])


@router.get("/models")
def models(conn=Depends(get_conn)):
    rows = conn.execute("""SELECT mo.id, mk.name AS make, mo.name AS model, mo.body::text, mo.segment,
                                  coalesce(json_agg(json_build_object('id', v.id, 'name', v.name, 'trim', v.trim_level)
                                           ORDER BY v.name) FILTER (WHERE v.id IS NOT NULL), '[]') AS versions
                           FROM models mo JOIN makes mk ON mk.id = mo.make_id LEFT JOIN versions v ON v.model_id = mo.id
                           GROUP BY mo.id, mk.name ORDER BY mk.name, mo.name""").fetchall()
    return {"items": rows}
