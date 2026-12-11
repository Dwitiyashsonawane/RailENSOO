"""
predict.py
Inference and scenario simulation service for RailENSO.
Loads the trained XGBoost model and computes segment-level risk predictions and scenario impacts.
"""

import os
import sys
from typing import Any, Dict, List, Tuple, Union

# Ensure project root in sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import joblib
import numpy as np
import pandas as pd
from src.feature_engineering import get_feature_columns
from src.preprocessing import INV_LABEL_MAPPING

MODELS_DIR = os.path.join(BASE_DIR, "models")

_CACHED_MODEL = None
_CACHED_SCALER = None
_CACHED_FEATURES = None

def load_inference_artifacts() -> Tuple[Any, Any, List[str]]:
    """Loads and caches model, scaler, and feature columns."""
    global _CACHED_MODEL, _CACHED_SCALER, _CACHED_FEATURES
    if _CACHED_MODEL is None:
        model_path = os.path.join(MODELS_DIR, "risk_model.pkl")
        scaler_path = os.path.join(MODELS_DIR, "scaler.pkl")
        features_path = os.path.join(MODELS_DIR, "feature_columns.pkl")

        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Model file not found at {model_path}. Run src/train.py first.")

        _CACHED_MODEL = joblib.load(model_path)
        _CACHED_SCALER = joblib.load(scaler_path) if os.path.exists(scaler_path) else None
        _CACHED_FEATURES = joblib.load(features_path) if os.path.exists(features_path) else get_feature_columns()

    return _CACHED_MODEL, _CACHED_SCALER, _CACHED_FEATURES

def format_risk_percentage(score: float) -> str:
    """Formats 0.0-1.0 score as integer percentage string."""
    return f"{int(round(score * 100))}%"

def predict_single(features_dict: Dict[str, Any]) -> Dict[str, Any]:
    """
    Predicts risk for a single segment dictionary.
    Returns:
        dict with risk_score (0.0 to 1.0), risk_level ('LOW'|'MEDIUM'|'HIGH'),
        class_probabilities, and display percentage.
    """
    model, _, feature_cols = load_inference_artifacts()

    # Build single-row DataFrame
    row_data = {}
    for col in feature_cols:
        val = features_dict.get(col, 0.0)
        row_data[col] = [float(val)]
    df_row = pd.DataFrame(row_data)

    probs = model.predict_proba(df_row)[0]  # [P(LOW), P(MEDIUM), P(HIGH)]
    pred_idx = int(np.argmax(probs))
    pred_class = INV_LABEL_MAPPING.get(pred_idx, "MEDIUM")

    # Continuous calibrated risk score (0.0 to 1.0)
    # Using weighted expectation of severity: 0.16 for LOW, 0.50 for MEDIUM, 0.85 for HIGH
    # plus fine-grained probability weighting
    cont_score = float(probs[0] * 0.16 + probs[1] * 0.50 + probs[2] * 0.85)
    cont_score = round(float(np.clip(cont_score, 0.05, 0.98)), 2)

    return {
        "risk_score": cont_score,
        "risk_score_pct": format_risk_percentage(cont_score),
        "risk_level": pred_class,
        "probabilities": {
            "LOW": round(float(probs[0]), 3),
            "MEDIUM": round(float(probs[1]), 3),
            "HIGH": round(float(probs[2]), 3)
        }
    }

def predict_batch(df: pd.DataFrame) -> pd.DataFrame:
    """
    Predicts risk for an entire DataFrame of segments.
    Appends 'pred_risk_score' and 'pred_risk_level'.
    """
    model, _, feature_cols = load_inference_artifacts()
    X = df[feature_cols].copy()

    probs = model.predict_proba(X)
    pred_indices = np.argmax(probs, axis=1)

    scores = probs[:, 0] * 0.16 + probs[:, 1] * 0.50 + probs[:, 2] * 0.85
    scores = np.round(np.clip(scores, 0.05, 0.98), 2)
    levels = [INV_LABEL_MAPPING.get(i, "MEDIUM") for i in pred_indices]

    df_out = df.copy()
    df_out["pred_risk_score"] = scores
    df_out["pred_risk_level"] = levels
    df_out["prob_low"] = np.round(probs[:, 0], 3)
    df_out["prob_med"] = np.round(probs[:, 1], 3)
    df_out["prob_high"] = np.round(probs[:, 2], 3)
    return df_out

def simulate_scenario(
    base_segment: Dict[str, Any],
    rainfall_anomaly_delta: float = 0.0,
    temperature_anomaly_delta: float = 0.0,
    enso_index_override: Union[float, None] = None,
    iod_index_override: Union[float, None] = None,
    rainfall_anomaly_override: Union[float, None] = None,
    temperature_anomaly_override: Union[float, None] = None
) -> Dict[str, Any]:
    """
    Simulates a hypothetical climate scenario for a selected segment.
    Modulates climate variables and physical hazard response,
    then recalculates risk using the XGBoost model.
    """
    # 1. Compute baseline prediction
    baseline_pred = predict_single(base_segment)

    # 2. Derive scenario climate variables
    scenario_segment = dict(base_segment)

    # ENSO override
    if enso_index_override is not None:
        scenario_segment["enso_index"] = float(enso_index_override)
        if enso_index_override <= -0.5:
            scenario_segment["enso_state"] = "La Niña"
        elif enso_index_override >= 0.5:
            scenario_segment["enso_state"] = "El Niño"
        else:
            scenario_segment["enso_state"] = "Neutral"

    # IOD override
    if iod_index_override is not None:
        scenario_segment["iod_index"] = float(iod_index_override)

    # Rainfall anomaly
    if rainfall_anomaly_override is not None:
        new_rain_ano = float(rainfall_anomaly_override)
    else:
        new_rain_ano = float(base_segment.get("rainfall_anomaly", 0.0)) + float(rainfall_anomaly_delta)
    scenario_segment["rainfall_anomaly"] = round(new_rain_ano, 2)

    # Base rainfall modulated by anomaly
    base_rain = float(base_segment.get("rainfall", 180.0))
    # Adjust absolute rainfall estimate
    scenario_segment["rainfall"] = max(20.0, round(base_rain * (1.0 + 0.22 * (new_rain_ano - base_segment.get("rainfall_anomaly", 0.0))), 1))

    # Temperature anomaly
    if temperature_anomaly_override is not None:
        new_temp_ano = float(temperature_anomaly_override)
    else:
        new_temp_ano = float(base_segment.get("temperature_anomaly", 0.0)) + float(temperature_anomaly_delta)
    scenario_segment["temperature_anomaly"] = round(new_temp_ano, 2)

    base_temp = float(base_segment.get("temperature", 34.0))
    scenario_segment["temperature"] = round(base_temp + (new_temp_ano - base_segment.get("temperature_anomaly", 0.0)), 1)

    # 3. Dynamic Hazard Adjustments
    # Enhanced rainfall raises flood and landslide probability in susceptible terrain
    base_flood = int(base_segment.get("flood_frequency", 3))
    base_landslide = int(base_segment.get("landslide_frequency", 1))
    slope = float(base_segment.get("slope", 2.0))
    elevation = float(base_segment.get("elevation", 300.0))

    rain_shift = new_rain_ano - float(base_segment.get("rainfall_anomaly", 0.0))

    # Hazard response functions
    scenario_flood = int(np.clip(round(base_flood + (1.5 * rain_shift if rain_shift > 0 else 0.8 * rain_shift)), 0, 8))
    scenario_landslide = int(np.clip(round(base_landslide + (2.0 * rain_shift if rain_shift > 0 and slope > 4.0 else 0)), 0, 6))

    # Extreme heat exposure response
    scenario_heat_exp = round(float(np.clip((scenario_segment["temperature"] - 27.0) / 15.0, 0.08, 0.98)), 2)

    scenario_segment["flood_frequency"] = scenario_flood
    scenario_segment["landslide_frequency"] = scenario_landslide
    scenario_segment["heat_exposure"] = scenario_heat_exp

    # 4. Scenario prediction
    scenario_pred = predict_single(scenario_segment)

    # 5. Delta calculations
    base_score = baseline_pred["risk_score"]
    scen_score = scenario_pred["risk_score"]
    delta_score = round(scen_score - base_score, 2)
    delta_percentage_pts = int(round(delta_score * 100))

    # 6. Change drivers analysis
    drivers = []
    if abs(new_rain_ano - base_segment.get("rainfall_anomaly", 0.0)) >= 0.3:
        direction = "increased" if new_rain_ano > base_segment.get("rainfall_anomaly", 0.0) else "decreased"
        drivers.append(f"Rainfall anomaly {direction} by {abs(round(new_rain_ano - base_segment.get('rainfall_anomaly', 0.0), 2)):.2f} std dev")

    if scenario_flood != base_flood:
        direction = "increased" if scenario_flood > base_flood else "reduced"
        drivers.append(f"Inundation / flood hazard pressure {direction} ({base_flood} -> {scenario_flood})")

    if scenario_landslide != base_landslide:
        direction = "heightened" if scenario_landslide > base_landslide else "lowered"
        drivers.append(f"Slope instability risk {direction} in Ghat terrain ({base_landslide} -> {scenario_landslide})")

    if abs(scenario_segment["temperature"] - base_temp) >= 1.0:
        direction = "higher" if scenario_segment["temperature"] > base_temp else "lower"
        drivers.append(f"Track thermal expansion / heat stress is {direction} ({scenario_segment['temperature']} deg C)")

    if enso_index_override is not None:
        drivers.append(f"ENSO state shifted to {scenario_segment['enso_state']} ({enso_index_override:+.2f})")

    if not drivers:
        drivers.append("Minor climate perturbations within baseline operational tolerance.")

    return {
        "baseline": {
            "risk_score": base_score,
            "risk_score_pct": baseline_pred["risk_score_pct"],
            "risk_level": baseline_pred["risk_level"],
            "probabilities": baseline_pred["probabilities"],
            "rainfall_anomaly": base_segment.get("rainfall_anomaly", 0.0),
            "temperature_anomaly": base_segment.get("temperature_anomaly", 0.0),
            "enso_index": base_segment.get("enso_index", 0.0),
            "enso_state": base_segment.get("enso_state", "Neutral"),
            "iod_index": base_segment.get("iod_index", 0.0),
            "flood_frequency": base_flood,
            "landslide_frequency": base_landslide
        },
        "scenario": {
            "risk_score": scen_score,
            "risk_score_pct": scenario_pred["risk_score_pct"],
            "risk_level": scenario_pred["risk_level"],
            "probabilities": scenario_pred["probabilities"],
            "rainfall_anomaly": scenario_segment["rainfall_anomaly"],
            "temperature_anomaly": scenario_segment["temperature_anomaly"],
            "enso_index": scenario_segment.get("enso_index", 0.0),
            "enso_state": scenario_segment.get("enso_state", "Neutral"),
            "iod_index": scenario_segment.get("iod_index", 0.0),
            "flood_frequency": scenario_flood,
            "landslide_frequency": scenario_landslide
        },
        "delta": {
            "score_diff": delta_score,
            "percentage_points": delta_percentage_pts,
            "formatted_change": f"{delta_percentage_pts:+d} percentage points"
        },
        "primary_change_drivers": drivers,
        "scenario_features": scenario_segment
    }
