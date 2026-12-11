"""
feature_engineering.py
Extracts and scales the 14 core features used by the RailENSO risk model.
"""

from typing import List, Tuple
import pandas as pd
from sklearn.preprocessing import StandardScaler

FEATURE_COLUMNS: List[str] = [
    "rainfall",
    "rainfall_anomaly",
    "temperature",
    "temperature_anomaly",
    "enso_index",
    "iod_index",
    "elevation",
    "slope",
    "flood_frequency",
    "landslide_frequency",
    "heat_exposure",
    "population_exposure",
    "track_length",
    "asset_criticality"
]

def get_feature_columns() -> List[str]:
    """Returns the ordered list of feature column names."""
    return list(FEATURE_COLUMNS)

def extract_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Extracts the feature subset from a DataFrame in the canonical order.
    Validates presence of required columns.
    """
    missing = [c for c in FEATURE_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"DataFrame is missing required feature columns: {missing}")
    return df[FEATURE_COLUMNS].copy()

def fit_scaler(X: pd.DataFrame) -> StandardScaler:
    """Fits and returns a StandardScaler on the feature matrix."""
    scaler = StandardScaler()
    scaler.fit(X)
    return scaler

def transform_features(X: pd.DataFrame, scaler: StandardScaler) -> pd.DataFrame:
    """Scales feature DataFrame using fitted StandardScaler, retaining column names."""
    scaled_arr = scaler.transform(X)
    return pd.DataFrame(scaled_arr, columns=FEATURE_COLUMNS, index=X.index)
