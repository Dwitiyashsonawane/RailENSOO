"""
climate_service.py
Climate Intelligence service preserving the original RailENSO 1-6 month ENSO/IOD
climate-to-railway-corridor pipeline and linking it to coal mines, ports, and power plants.
"""

from typing import Any, Dict, List, Optional

import numpy as np

from src.db.database import DatabaseManager, get_db
from src.db.climate_sync import get_verified_climate
from src.explain import create_global_importance_chart, explain_segment
from src.predict import predict_batch, simulate_scenario


def get_climate_intelligence(db: Optional[DatabaseManager] = None) -> Dict[str, Any]:
    db = db or get_db()
    verified = get_verified_climate(db)
    observations = [dict(r, region_name=r['name'],observation_id=r['name']) for r in verified['regional_weather']] if verified else []
    segments = db.query_all("SELECT * FROM railway_segments ORDER BY risk_score DESC")
    routes = db.query_all(
        """
        SELECT tr.route_id, tr.route_name, tr.corridor_code, tr.daily_volume_tonnes,
               pp.name AS plant_name, rrs.climate_risk, rrs.composite_score, rrs.risk_category
        FROM transport_routes tr
        LEFT JOIN power_plants pp ON pp.plant_id = tr.destination_id
        LEFT JOIN route_risk_scores rrs ON rrs.route_id = tr.route_id AND rrs.is_latest = 1
        ORDER BY rrs.climate_risk DESC
        """
    )

    historical = verified['historical_series'] if verified else []
    forecast_1_6m = []
    latest_obs = verified['current_signal'] if verified else None

    # Regional climate exposure linked to mines, ports, and corridors
    mines = db.query_all("SELECT mine_id, name, state, daily_dispatch_tonnes FROM coal_mines")
    ports = db.query_all("SELECT port_id, name, state, import_volume_mtpa, congestion_index FROM ports")
    obs_by_state = {o["state"]: o for o in observations}

    regional_exposure = []
    for obs in observations:
        st_mines = [m["name"] for m in mines if obs["state"] in m["state"]]
        st_ports = [p["name"] for p in ports if obs["state"] in p["state"]]
        st_segs = [s for s in segments if obs["state"] in s["state"]]
        avg_seg_risk = round(float(np.mean([s["risk_score"] for s in st_segs])) * 100.0, 1) if st_segs else None
        regional_exposure.append({
            **obs,
            "mines_in_region": st_mines,
            "ports_in_region": st_ports,
            "corridor_segments_count": len(st_segs),
            "avg_ml_corridor_risk_pct": avg_seg_risk,
        })

    # Top ML corridor drivers using existing XGBoost + TreeSHAP
    top_corridor_shap = []
    for seg in segments[:6]:
        try:
            exp = explain_segment(seg, target_class=2)
            top_corridor_shap.append({
                "segment_id": seg["segment_id"],
                "name": seg["name"],
                "state": seg["state"],
                "corridor": seg["corridor"],
                "rainfall_anomaly": seg["rainfall_anomaly"],
                "temperature_anomaly": seg["temperature_anomaly"],
                "flood_frequency": seg["flood_frequency"],
                "landslide_frequency": seg["landslide_frequency"],
                "slope": seg["slope"],
                "ml_risk_score_pct": int(round(seg["risk_score"] * 100)),
                "ml_risk_level": seg["risk_level"],
                "top_drivers": exp["top_drivers"],
                "contributions": exp["contributions"][:6],
            })
        except Exception:
            pass

    # Global XGBoost feature importance
    global_importance = []
    try:
        fig_imp = create_global_importance_chart()
        trace = fig_imp.data[0]
        for label, val in zip(trace.y, trace.x):
            global_importance.append({"feature": str(label), "importance": round(float(val), 4)})
        global_importance.reverse()
    except Exception:
        pass

    return {
        "current_signal": latest_obs,
        "snapshot_date": verified['snapshot_date'] if verified else None,
        "outlook": verified['outlook'] if verified else None,
        "sources": verified['sources'] if verified else {},
        "regional_data_note": "Monthly ERA5 reanalysis compared with the same calendar month in 1991–2020. Flood/heat indices are analytical proxies; cyclone exposure is unavailable.",
        "model_data_note": "Railway climate features use the nearest of nine regional reanalysis points. Asset features and model training remain demonstration data; risk estimates are uncalibrated for this updated baseline.",
        "historical_series": historical[-48:],  # last 4 years monthly for crisp visualization
        "forecast_horizon_1_6m": forecast_1_6m,
        "regional_exposure": regional_exposure,
        "exposed_coal_routes": routes[:10],
        "ml_corridor_diagnostics": top_corridor_shap,
        "global_feature_importance": global_importance,
        "scientific_framing": (
            "RailENSO models ENSO (ONI), SOI, and Indian Ocean Dipole (IOD) signals as probabilistic "
            "modulators of regional rainfall/temperature anomalies and corridor hazard pressure—never as "
            "deterministic proof of an individual railway disruption."
        ),
    }


def evaluate_climate_horizon_shift(
    enso_index: float,
    iod_index: float,
    rainfall_anomaly: float,
    temperature_anomaly: float,
    db: Optional[DatabaseManager] = None,
) -> Dict[str, Any]:
    """Runs the preserved XGBoost climate model across all 36 railway segments for a given seasonal outlook."""
    db = db or get_db()
    segments = db.query_all("SELECT * FROM railway_segments")
    results = []
    for seg in segments:
        sim = simulate_scenario(
            base_segment=seg,
            enso_index_override=enso_index,
            iod_index_override=iod_index,
            rainfall_anomaly_override=rainfall_anomaly,
            temperature_anomaly_override=temperature_anomaly,
        )
        results.append({
            "segment_id": seg["segment_id"],
            "name": seg["name"],
            "state": seg["state"],
            "baseline_pct": int(round(sim["baseline"]["risk_score"] * 100)),
            "scenario_pct": int(round(sim["scenario"]["risk_score"] * 100)),
            "delta_pts": sim["delta"]["percentage_points"],
            "scenario_level": sim["scenario"]["risk_level"],
            "drivers": sim["primary_change_drivers"],
        })
    results.sort(key=lambda x: x["delta_pts"], reverse=True)
    return {
        "inputs": {
            "enso_index": enso_index,
            "iod_index": iod_index,
            "rainfall_anomaly": rainfall_anomaly,
            "temperature_anomaly": temperature_anomaly,
        },
        "avg_baseline_pct": round(float(np.mean([r["baseline_pct"] for r in results])), 1),
        "avg_scenario_pct": round(float(np.mean([r["scenario_pct"] for r in results])), 1),
        "high_risk_count": len([r for r in results if r["scenario_level"] == "HIGH"]),
        "segments": results,
    }
