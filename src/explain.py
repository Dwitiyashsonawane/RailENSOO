"""
explain.py
SHAP explainability engine for RailENSO.
Provides segment-level local feature attributions and global model interpretations.
"""

import os
import sys
from typing import Any, Dict, List, Tuple

# Ensure project root in sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import shap

from src.feature_engineering import get_feature_columns
from src.predict import load_inference_artifacts

_EXPLAINER = None
_BACKGROUND_DATA = None

FEATURE_LABELS = {
    "rainfall": "Total Seasonal Rainfall (mm)",
    "rainfall_anomaly": "Rainfall Anomaly (std dev)",
    "temperature": "Ambient Temperature (deg C)",
    "temperature_anomaly": "Temperature Anomaly (deg C)",
    "enso_index": "ENSO Index (Niño 3.4)",
    "iod_index": "Indian Ocean Dipole (DMI)",
    "elevation": "Topographic Elevation (m)",
    "slope": "Terrain Slope / Gradient (deg)",
    "flood_frequency": "Historical Flood Events (decade)",
    "landslide_frequency": "Historical Slope Failures (decade)",
    "heat_exposure": "Heat Stress Exposure Index",
    "population_exposure": "Surrounding Population Density",
    "track_length": "Segment Track Length (km)",
    "asset_criticality": "Railway Network Criticality"
}

def get_explainer():
    """Initializes and caches the shap.TreeExplainer."""
    global _EXPLAINER
    if _EXPLAINER is None:
        model, _, _ = load_inference_artifacts()
        _EXPLAINER = shap.TreeExplainer(model)
    return _EXPLAINER

def explain_segment(features_dict: Dict[str, Any], target_class: int = 2) -> Dict[str, Any]:
    """
    Computes local SHAP attributions for a given segment.
    By default target_class=2 corresponds to 'HIGH' risk, answering:
    'What features increase or decrease the segment's vulnerability to high risk?'
    """
    model, _, feature_cols = load_inference_artifacts()
    explainer = get_explainer()

    row_data = {col: [float(features_dict.get(col, 0.0))] for col in feature_cols}
    df_row = pd.DataFrame(row_data)

    # shap_values shape for multi-class: (n_samples, n_features, n_classes) or list of arrays
    shap_vals = explainer.shap_values(df_row)

    if isinstance(shap_vals, list):
        # List of [ (1, n_features) for each class ]
        class_shap = shap_vals[target_class][0]
        expected_val = float(explainer.expected_value[target_class])
    elif len(shap_vals.shape) == 3:
        # Array of shape (1, n_features, n_classes)
        class_shap = shap_vals[0, :, target_class]
        expected_val = float(explainer.expected_value[target_class])
    else:
        class_shap = shap_vals[0]
        expected_val = float(explainer.expected_value)

    contributions = []
    for col, val, shap_val in zip(feature_cols, df_row.values[0], class_shap):
        contributions.append({
            "feature": col,
            "display_name": FEATURE_LABELS.get(col, col.replace("_", " ").title()),
            "feature_value": float(val),
            "shap_value": float(shap_val),
            "abs_shap": abs(float(shap_val)),
            "formatted_contribution": f"{shap_val:+.3f}",
            "direction": "Increases Risk" if shap_val > 0 else "Mitigates Risk"
        })

    # Sort descending by absolute contribution
    contributions.sort(key=lambda x: x["abs_shap"], reverse=True)

    top_drivers = [
        f"{c['display_name']} ({c['formatted_contribution']})"
        for c in contributions[:4]
    ]

    return {
        "expected_value": expected_val,
        "target_class": target_class,
        "target_class_name": ["LOW", "MEDIUM", "HIGH"][target_class],
        "contributions": contributions,
        "top_drivers": top_drivers
    }

def create_shap_bar_chart(explanation: Dict[str, Any], top_n: int = 8) -> go.Figure:
    """Creates a clean horizontal Plotly SHAP contribution bar chart."""
    contribs = explanation["contributions"][:top_n]
    # Reverse so top contributor appears at top of chart
    contribs = contribs[::-1]

    names = [c["display_name"] for c in contribs]
    values = [c["shap_value"] for c in contribs]
    colors = ["#d62728" if v > 0 else "#2ca02c" for v in values]
    text_labels = [f"{v:+.3f}" for v in values]

    fig = go.Figure(go.Bar(
        x=values,
        y=names,
        orientation="h",
        marker=dict(
            color=colors,
            line=dict(color="rgba(0,0,0,0.2)", width=1)
        ),
        text=text_labels,
        textposition="outside",
        cliponaxis=False
    ))

    fig.update_layout(
        title=dict(
            text=f"<b>Key Risk Drivers (SHAP Feature Contributions)</b><br>"
                 f"<sup>Red = Escalates High Risk (+), Green = Mitigates / Absorbs Risk (-)</sup>",
            font=dict(size=14)
        ),
        xaxis=dict(
            title="SHAP Marginal Impact on High-Risk Probability",
            zeroline=True,
            zerolinecolor="#888888",
            zerolinewidth=1.5,
            gridcolor="#f0f2f6"
        ),
        yaxis=dict(
            title="",
            tickfont=dict(size=11)
        ),
        margin=dict(l=10, r=40, t=50, b=40),
        height=320,
        plot_bgcolor="white"
    )

    return fig

def create_global_importance_chart() -> go.Figure:
    """Generates global feature importance chart using tree feature importances."""
    model, _, feature_cols = load_inference_artifacts()
    importances = model.feature_importances_

    sorted_idx = np.argsort(importances)
    sorted_cols = [FEATURE_LABELS.get(feature_cols[i], feature_cols[i]) for i in sorted_idx]
    sorted_vals = importances[sorted_idx]

    fig = go.Figure(go.Bar(
        x=sorted_vals,
        y=sorted_cols,
        orientation="h",
        marker=dict(color="#1f77b4", opacity=0.85),
        text=[f"{v:.3f}" for v in sorted_vals],
        textposition="outside",
        cliponaxis=False
    ))

    fig.update_layout(
        title="<b>Global Model Feature Importance (Gain)</b>",
        xaxis=dict(title="Relative Information Gain", gridcolor="#f0f2f6"),
        yaxis=dict(title=""),
        margin=dict(l=10, r=40, t=40, b=40),
        height=420,
        plot_bgcolor="white"
    )

    return fig
