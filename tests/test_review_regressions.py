"""Regression checks for review defects; use a disposable copy of the seeded DB."""
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from app.api import app
from src.db.database import DatabaseManager
from src.services.risk_engine import get_risk_config, update_risk_config
from src.services.scenario_simulator import run_supply_chain_simulation
from src.services.forecasting_service import get_inventory_demand_analytics

@pytest.fixture
def review_db(tmp_path):
    path = tmp_path / 'review.db'
    shutil.copyfile(Path(__file__).resolve().parents[1] / 'data/railenso.db', path)
    return DatabaseManager(str(path))

@pytest.mark.parametrize('scenario', ['RAIL_DISRUPTION', 'PORT_DELAY', 'MINE_REDUCTION', 'CLIMATE_FORCING'])
def test_unknown_scenario_target_rejected(scenario, review_db):
    with pytest.raises(ValueError, match='not found'):
        run_supply_chain_simulation(scenario, 'DOES-NOT-EXIST', db=review_db)

def test_unknown_inventory_plant_rejected(review_db):
    with pytest.raises(ValueError, match='not found'):
        get_inventory_demand_analytics('DOES-NOT-EXIST', db=review_db)

@pytest.mark.parametrize('changes', [
    {'weights': {k: 0 for k in ['climate', 'transport', 'inventory', 'supplier', 'demand', 'alt_route']}},
    {'weights': {'climate': float('nan')}},
    {'thresholds': {'critical_days': 20}},
    {'thresholds': {'risk_critical': 101}},
])
def test_invalid_risk_config_is_atomic(changes, review_db):
    before = get_risk_config(review_db)
    with pytest.raises(ValueError):
        update_risk_config(**changes, db=review_db)
    assert get_risk_config(review_db) == before

def test_static_files_stay_inside_frontend():
    with TestClient(app) as client:
        response = client.get('/..%2F..%2FREADME.md')
        assert response.status_code == 404
        assert '# RAILENSO INTELLIGENCE' not in response.text
        assert client.get('/data/india-outline.geojson').status_code == 200
