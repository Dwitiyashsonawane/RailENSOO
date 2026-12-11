"""
test_platform.py
Comprehensive automated test suite for RailENSO Intelligence database,
analytics, ML inference, scenario simulations, reporting exports, and FastAPI endpoints.
"""

import os
import sys

import pytest
from fastapi.testclient import TestClient

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.api import app
from src.db.database import get_db, validate_india_coordinates
from src.services.reporting_service import REPORT_TYPES, export_report_csv, export_report_pdf
from src.services.risk_engine import _compute_route_risk_record, DEFAULT_BANDS, DEFAULT_WEIGHTS


def test_coordinate_validation():
    lat, lon = validate_india_coordinates(21.1458, 79.0882)
    assert lat == 21.1458 and lon == 79.0882
    with pytest.raises(ValueError):
        validate_india_coordinates(51.5, -0.12)


def test_database_seeded_entities():
    db = get_db()
    st = db.status()
    assert st["connected"] is True
    counts = st["table_counts"]
    assert counts["coal_mines"] == 9
    assert counts["ports"] == 8
    assert counts["power_plants"] == 14
    assert counts["railway_segments"] == 36
    assert counts["transport_routes"] == 22
    assert counts["climate_indicators"] >= 108


def test_missing_input_risk_handling():
    rec = _compute_route_risk_record(
        route={"route_id": "R-TEST", "route_name": "Test Route", "corridor_code": "TST", "daily_volume_tonnes": 1000, "max_capacity_tonnes": 2000, "is_verified_corridor": 0},
        plant=None,
        inv=None,
        rel=None,
        seg_rows=[],
        clim_obs=None,
        active_events=[],
        port_row=None,
        weights=DEFAULT_WEIGHTS,
        thresholds={"moderate_days": 10.0, **DEFAULT_BANDS},
    )
    assert rec["data_completeness_pct"] == 0.0
    assert len(rec["missing_inputs"]) == 6
    assert rec["composite_score"] == 50.0  # Explicit conservative non-zero proxy


def test_api_end_to_end():
    with TestClient(app) as client:
        # 1. Health & SPA root
        assert client.get("/api/health").status_code == 200
        root_res = client.get("/")
        assert root_res.status_code == 200
        assert "RAILENSO INTELLIGENCE" in root_res.text

        # 2. Search
        sr = client.get("/api/search?q=Korba")
        assert sr.status_code == 200
        assert len(sr.json()["mines"]) >= 1

        # 3. Overview
        ov = client.get("/api/overview")
        assert ov.status_code == 200
        ov_j = ov.json()
        assert ov_j["kpis"]["total_mines"] == 9
        assert ov_j["kpis"]["total_plants"] == 14
        assert len(ov_j["top_alerts"]) == 5

        # 4. Map filtering
        mp = client.get("/api/map?coal_source_type=IMPORTED")
        assert mp.status_code == 200
        assert all(r["coal_source_type"] == "IMPORTED" for r in mp.json()["routes"])

        # 5. Origins & Plants
        assert client.get("/api/origins").status_code == 200
        pl_res = client.get("/api/plants?critical_days=3.0")
        assert pl_res.status_code == 200
        first_pid = pl_res.json()["plants"][0]["plant_id"]
        assert client.get(f"/api/plants/{first_pid}").status_code == 200

        # 6. Transportation & Inventory Forecasting
        assert client.get("/api/transportation").status_code == 200
        inv = client.get("/api/inventory?model_choice=ridge_regression")
        assert inv.status_code == 200
        assert "ridge_regression" in inv.json()["model_evaluation"]

        # 7. Risk Analysis & Climate
        risk_res = client.get("/api/risk")
        assert risk_res.status_code == 200
        assert any(r["shap_available"] for r in risk_res.json()["routes"])

        clim_res = client.get("/api/climate")
        assert clim_res.status_code == 200
        assert clim_res.json()["forecast_horizon_1_6m"] == []
        assert clim_res.json()["current_signal"]["data_classification"] == "1_VERIFIED_OFFICIAL"
        assert clim_res.json()["outlook"]["source_url"].startswith("https://www.cpc.ncep.noaa.gov/")

        shift_res = client.post(
            "/api/climate/horizon-shift",
            json={"enso_index": -1.8, "iod_index": 0.85, "rainfall_anomaly": 2.4, "temperature_anomaly": -0.4},
        )
        assert shift_res.status_code == 200
        assert len(shift_res.json()["segments"]) == 36

        # 8. All 4 Scenario Types
        for payload in [
            {"scenario_type": "RAIL_DISRUPTION", "target_id": "RTE-WAR-SAT-GHAT", "duration_days": 5, "disruption_pct": 100},
            {"scenario_type": "PORT_DELAY", "target_id": "PORT-MUN-06", "duration_days": 7, "disruption_pct": 80},
            {"scenario_type": "MINE_REDUCTION", "target_id": "MINE-KOR-06", "duration_days": 10, "disruption_pct": 20},
            {"scenario_type": "CLIMATE_FORCING", "target_id": "ALL", "duration_days": 7, "enso_index": -1.8, "iod_index": 0.85, "rainfall_anomaly": 2.4, "temperature_anomaly": -0.4},
        ]:
            sc = client.post("/api/scenarios/run", json=payload)
            assert sc.status_code == 200
            assert sc.json()["baseline"]["affected_plants_count"] >= 1


def test_reports_csv_and_pdf():
    for rtype in REPORT_TYPES:
        fname_csv, csv_txt = export_report_csv(rtype)
        assert fname_csv.endswith(".csv")
        assert "RailENSO Intelligence" in csv_txt

        fname_pdf, pdf_bytes = export_report_pdf(rtype)
        assert fname_pdf.endswith(".pdf")
        assert pdf_bytes[:4] == b"%PDF"
