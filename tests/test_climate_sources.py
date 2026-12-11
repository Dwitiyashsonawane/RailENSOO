import copy
import json
import shutil
from datetime import date
from pathlib import Path

import pytest

from src.db.climate_sync import DATA, apply_snapshot, get_verified_climate, parse_seasonal, parse_advisory, build_snapshot
from src.db.database import DatabaseManager

@pytest.fixture
def climate_db(tmp_path):
    path=tmp_path/'climate.db'
    shutil.copyfile(Path(__file__).resolve().parents[1]/'data/railenso.db',path)
    db=DatabaseManager(str(path));db.run_migrations()
    return db

def test_no_future_or_missing_seasonal_observations():
    raw='SEAS YR ANOM\nSON 2026 2.15\nOND 2026 2.3\nNDJ 2026 -99.9\n'
    rows=parse_seasonal(raw,date(2026,12,11),'RONI')
    assert [(r['period'],r['value']) for r in rows]==[('2026-10',2.15)]
    assert rows[0]['period_end']=='2026-11-30'

def test_unknown_or_future_advisory_rejected():
    with pytest.raises(ValueError):
        parse_advisory('12 December 2026 ENSO Alert System Status: El Niño Advisory Synopsis: Warm.',date(2026,12,11))
    with pytest.raises(ValueError):parse_advisory('unrecognized',date(2026,12,11))
    with pytest.raises(ValueError):parse_advisory('10 December 2026 ENSO Alert System Status: Unknown Alert Synopsis: test',date(2026,12,11))

def test_snapshot_has_real_season_and_separate_current_week():
    s=json.loads((DATA/'snapshot.json').read_text(encoding='utf-8'))
    assert s['current_signal']['enso_phase']=='El Niño'
    assert s['current_signal']['oni_season']=='SON 2026'
    assert s['current_signal']['oni_enso_index']==2.73
    assert s['current_signal']['roni_index']==2.15
    assert s['current_signal']['dmi_observation']['aggregation']=='weekly mean'
    assert s['current_signal']['soi_observation']['aggregation']=='30-day mean'
    assert s['forecast_horizon_1_6m']==[]
    assert len(s['regional_weather'])==9
    assert all(r['baseline_years']==30 and r['period']=='2026-11' for r in s['regional_weather'])
    assert all(r['cyclone_port_exposure_idx'] is None for r in s['regional_weather'])

def test_import_preserves_operations_and_is_idempotent(climate_db):
    before=climate_db.query_all('SELECT * FROM coal_inventory ORDER BY inventory_id')
    apply_snapshot(climate_db)
    assert climate_db.query_all('SELECT * FROM coal_inventory ORDER BY inventory_id')==before
    counts=climate_db.query_one('SELECT COUNT(*) n FROM climate_index_values')['n']
    assert apply_snapshot(climate_db)['status']=='already_current'
    assert climate_db.query_one('SELECT COUNT(*) n FROM climate_index_values')['n']==counts
    assert {r['enso_state'] for r in climate_db.query_all('SELECT enso_state FROM railway_segments')}=={'El Niño'}

def test_stale_snapshot_is_marked_not_replaced_with_demo(climate_db):
    apply_snapshot(climate_db)
    signal=get_verified_climate(climate_db,date(2027,3,1))['current_signal']
    assert signal['stale'] is True
    assert signal['enso_phase']=='El Niño'
    assert signal['issued_date']=='2026-12-10'

def test_future_snapshot_never_becomes_current(climate_db):
    assert get_verified_climate(climate_db,date(2017,1,1)) is None
