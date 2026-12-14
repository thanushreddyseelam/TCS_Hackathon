"""FastAPI application entry point for the Production Disruption Early Warning System."""

from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.database import SessionLocal, init_db
from backend.routes import alerts, anomaly_reports, dashboard, datasets, demo, inventory, machines, predictions, production, recommendations, workforce
from backend.services.alert_initializer import seed_initial_alerts_if_empty
from backend.services.data_loader import get_datastore


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    get_datastore()
    with SessionLocal() as db:
        seed_initial_alerts_if_empty(db)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI-enabled manufacturing early warning, predictive maintenance, XAI root cause, and simulation API.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard.router)
app.include_router(machines.router)
app.include_router(production.router)
app.include_router(predictions.router)
app.include_router(alerts.router)
app.include_router(recommendations.router)
app.include_router(inventory.router)
app.include_router(workforce.router)
app.include_router(demo.router)
app.include_router(datasets.router)
app.include_router(anomaly_reports.router)


@app.get("/api/health", tags=["Health"])
def health_check():
    ds = get_datastore()
    return {
        "status": "healthy",
        "app_name": settings.app_name,
        "version": settings.app_version,
        "models_loaded": {k: v.get("algorithm") for k, v in ds.models.items()},
        "dataset_counts": {
            "microsoft_machines": int(len(ds.ms_machines)),
            "mfg005_shift_records": int(len(ds.mfg_ops)),
            "ai4i_records": int(len(ds.ai4i_features)),
            "inventory_items": int(len(ds.inventory)),
            "workforce_shifts": int(len(ds.workforce)),
        },
    }
