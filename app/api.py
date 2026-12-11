"""
api.py
FastAPI backend for RailENSO Intelligence — Climate-Aware Coal Supply Chain Intelligence.
Exposes clean modular REST APIs and serves the compiled industrial frontend UI.
"""

import logging
import os
import sys
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from src.db.database import get_db
from src.db.seed_coal_network import seed_all
from src.db.climate_sync import apply_snapshot, get_verified_climate
from src.services.climate_service import evaluate_climate_horizon_shift, get_climate_intelligence
from src.services.forecasting_service import _load_forecast_artifact, get_inventory_demand_analytics
from src.services.geospatial_service import get_supply_chain_map_data
from src.services.reporting_service import (
    REPORT_TYPES,
    build_report_dataset,
    export_report_csv,
    export_report_pdf,
)
from src.services.risk_engine import (
    get_risk_analysis_overview,
    recompute_all_route_risks,
    update_risk_config,
)
from src.services.scenario_simulator import list_saved_scenarios, run_supply_chain_simulation
from src.services.supply_chain_service import (
    get_coal_origins_data,
    get_overview_dashboard,
    get_plant_detail,
    get_power_plants_data,
    get_transportation_analytics,
    global_search,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("railenso.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db = get_db()
    seed_info = seed_all(db=db, force=False)
    logger.info("Database initialization: %s", seed_info.get("status"))
    logger.info("Verified climate snapshot: %s", apply_snapshot(db=db).get("status"))
    _load_forecast_artifact(db=db)
    chk = db.query_one("SELECT COUNT(*) AS c FROM route_risk_scores WHERE is_latest = 1")
    if not chk or chk["c"] == 0:
        recompute_all_route_risks(db=db)
    yield


app = FastAPI(
    title="RailENSO Intelligence API",
    description="Climate-Aware Coal Supply Chain Intelligence & Disruption Prediction System",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ------------------------------------------------------------------------------
# Pydantic Request Models
# ------------------------------------------------------------------------------
class RiskConfigUpdate(BaseModel):
    weights: Optional[Dict[str, float]] = None
    thresholds: Optional[Dict[str, float]] = None


class ClimateHorizonRequest(BaseModel):
    enso_index: float = Field(ge=-4.0, le=4.0)
    iod_index: float = Field(ge=-1.5, le=1.5)
    rainfall_anomaly: float = Field(ge=-3.0, le=4.0)
    temperature_anomaly: float = Field(ge=-2.5, le=4.0)


class ScenarioRunRequest(BaseModel):
    scenario_type: str = Field(pattern="^(RAIL_DISRUPTION|PORT_DELAY|MINE_REDUCTION|CLIMATE_FORCING)$")
    target_id: str
    duration_days: float = Field(default=5.0, ge=1.0, le=60.0)
    disruption_pct: float = Field(default=100.0, ge=5.0, le=100.0)
    enso_index: Optional[float] = Field(default=None, ge=-4.0, le=4.0)
    iod_index: Optional[float] = Field(default=None, ge=-1.5, le=1.5)
    rainfall_anomaly: Optional[float] = Field(default=None, ge=-3.0, le=4.0)
    temperature_anomaly: Optional[float] = Field(default=None, ge=-2.5, le=4.0)
    scenario_name: Optional[str] = None


# ------------------------------------------------------------------------------
# System & Search Endpoints
# ------------------------------------------------------------------------------
@app.get("/api/health")
def health_check():
    db = get_db()
    st = db.status()
    return {
        "service": "RailENSO Intelligence",
        "version": "2.0.0",
        "database": st,
        "last_updated": (get_verified_climate(db) or {}).get("snapshot_date"),
        "climate_source": (get_verified_climate(db) or {}).get("current_signal"),
        "data_status": "Mixed Public Reference & Demonstration Dataset",
    }


@app.get("/api/search")
def search_entities(q: str = Query(default="", max_length=100)):
    return global_search(q)


@app.post("/api/refresh")
def refresh_analytics():
    res = recompute_all_route_risks()
    return {"status": "refreshed", "computed_routes": res["computed_count"]}


# ------------------------------------------------------------------------------
# Core Supply-Chain & Analytics Endpoints
# ------------------------------------------------------------------------------
@app.get("/api/overview")
def api_overview(
    start_month: Optional[str] = Query(default=None),
    end_month: Optional[str] = Query(default=None),
):
    return get_overview_dashboard(start_month=start_month, end_month=end_month)


@app.get("/api/map")
def api_map(
    state: Optional[str] = Query(default="ALL"),
    mine_id: Optional[str] = Query(default="ALL"),
    port_id: Optional[str] = Query(default="ALL"),
    plant_id: Optional[str] = Query(default="ALL"),
    transport_mode: Optional[str] = Query(default="ALL"),
    coal_source_type: Optional[str] = Query(default="ALL"),
    risk_category: Optional[str] = Query(default="ALL"),
    climate_risk: Optional[str] = Query(default="ALL"),
):
    return get_supply_chain_map_data(
        state=state,
        mine_id=mine_id,
        port_id=port_id,
        plant_id=plant_id,
        transport_mode=transport_mode,
        coal_source_type=coal_source_type,
        risk_category=risk_category,
        climate_risk=climate_risk,
    )


@app.get("/api/origins")
def api_origins():
    return get_coal_origins_data()


@app.get("/api/plants")
def api_plants(
    critical_days: Optional[float] = Query(default=None, ge=0.5, le=30.0),
    high_days: Optional[float] = Query(default=None, ge=1.0, le=30.0),
    moderate_days: Optional[float] = Query(default=None, ge=2.0, le=60.0),
):
    return get_power_plants_data(
        critical_days=critical_days,
        high_days=high_days,
        moderate_days=moderate_days,
    )


@app.get("/api/plants/{plant_id}")
def api_plant_detail(plant_id: str):
    detail = get_plant_detail(plant_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Power plant {plant_id} not found")
    return detail


@app.get("/api/transportation")
def api_transportation():
    return get_transportation_analytics()


@app.get("/api/inventory")
def api_inventory(
    plant_id: Optional[str] = Query(default=None),
    horizon_days: int = Query(default=14, ge=7, le=30),
    model_choice: str = Query(default="ridge_regression"),
):
    if model_choice not in ("moving_average_7d", "ridge_regression", "random_forest"):
        raise HTTPException(status_code=400, detail="Invalid forecasting model_choice")
    try:
        return get_inventory_demand_analytics(
            plant_id=plant_id, horizon_days=horizon_days, model_choice=model_choice
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/risk")
def api_risk():
    return get_risk_analysis_overview()


@app.put("/api/risk/config")
def api_update_risk_config(payload: RiskConfigUpdate):
    try:
        res = update_risk_config(weights=payload.weights, thresholds=payload.thresholds)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"status": "updated", "computed_count": res["computed_count"], "weights": res["weights"], "thresholds": res["thresholds"]}


@app.get("/api/climate")
def api_climate():
    return get_climate_intelligence()


@app.post("/api/climate/horizon-shift")
def api_climate_horizon_shift(payload: ClimateHorizonRequest):
    return evaluate_climate_horizon_shift(
        enso_index=payload.enso_index,
        iod_index=payload.iod_index,
        rainfall_anomaly=payload.rainfall_anomaly,
        temperature_anomaly=payload.temperature_anomaly,
    )


@app.get("/api/scenarios")
def api_list_scenarios():
    return {"scenarios": list_saved_scenarios()}


@app.post("/api/scenarios/run")
def api_run_scenario(payload: ScenarioRunRequest):
    try:
        return run_supply_chain_simulation(
            scenario_type=payload.scenario_type,
            target_id=payload.target_id,
            duration_days=payload.duration_days,
            disruption_pct=payload.disruption_pct,
            enso_index=payload.enso_index,
            iod_index=payload.iod_index,
            rainfall_anomaly=payload.rainfall_anomaly,
            temperature_anomaly=payload.temperature_anomaly,
            scenario_name=payload.scenario_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ------------------------------------------------------------------------------
# Reports & Exports Endpoints
# ------------------------------------------------------------------------------
@app.get("/api/reports/types")
def api_report_types():
    return {"types": [{"id": k, **v} for k, v in REPORT_TYPES.items()]}


@app.get("/api/reports/preview")
def api_report_preview(
    report_type: str = Query(default="power_plant_risk"),
    state: Optional[str] = Query(default="ALL"),
):
    try:
        return build_report_dataset(report_type=report_type, state_filter=state)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/reports/export/csv")
def api_report_csv(
    report_type: str = Query(default="power_plant_risk"),
    state: Optional[str] = Query(default="ALL"),
):
    try:
        filename, csv_text = export_report_csv(report_type=report_type, state_filter=state)
        return Response(
            content=csv_text,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/reports/export/pdf")
def api_report_pdf(
    report_type: str = Query(default="power_plant_risk"),
    state: Optional[str] = Query(default="ALL"),
):
    try:
        filename, pdf_bytes = export_report_pdf(report_type=report_type, state_filter=state)
        return StreamingResponse(
            iter([pdf_bytes]),
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ------------------------------------------------------------------------------
# Frontend Static SPA Serving
# ------------------------------------------------------------------------------
FRONTEND_DIST = os.path.join(BASE_DIR, "frontend", "dist")
if os.path.isdir(FRONTEND_DIST):
    assets_dir = os.path.join(FRONTEND_DIST, "assets")
    if os.path.isdir(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        root = Path(FRONTEND_DIST).resolve()
        candidate = (root / full_path).resolve()
        if not candidate.is_relative_to(root):
            raise HTTPException(status_code=404, detail="File not found")
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        index_html = os.path.join(FRONTEND_DIST, "index.html")
        if os.path.isfile(index_html):
            return FileResponse(index_html)
        raise HTTPException(status_code=404, detail="Frontend build not found")
