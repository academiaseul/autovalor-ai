import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import admin, alerts, catalogue, cron, dealers, listings, market, valuations
from app.core.db import connect

logging.basicConfig(level=logging.INFO, format='{"level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}')

app = FastAPI(title="AutoValor AI API", version="1.0.0-mvp",
              description="Inteligencia para comprar y vender mejor. Asking-price market values, not transaction prices.",
              openapi_url="/v1/openapi.json", docs_url="/v1/docs")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"], allow_methods=["*"], allow_headers=["*"])
for r in (listings, valuations, market, catalogue, alerts, dealers, admin, cron):
    app.include_router(r.router, prefix="/v1")


@app.get("/v1/health", tags=["ops"])
def health():
    with connect() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}
