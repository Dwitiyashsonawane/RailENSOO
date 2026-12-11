"""
preprocessing.py
Data cleaning, label encoding, and splitting for RailENSO.
"""

from typing import Tuple, Dict, Any
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

LABEL_MAPPING = {
    "LOW": 0,
    "MEDIUM": 1,
    "HIGH": 2
}

INV_LABEL_MAPPING = {v: k for k, v in LABEL_MAPPING.items()}

def encode_target(labels: pd.Series) -> pd.Series:
    """Encodes categorical risk levels ('LOW', 'MEDIUM', 'HIGH') to integers."""
    return labels.map(LABEL_MAPPING)

def decode_target(encoded: pd.Series | np.ndarray) -> np.ndarray:
    """Decodes integer risk classes back to string labels."""
    return np.array([INV_LABEL_MAPPING.get(int(x), "UNKNOWN") for x in encoded])

def clean_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """Performs data cleaning, ensures numeric types, handles potential NaNs."""
    df_clean = df.copy()
    
    numeric_cols = [
        "rainfall", "rainfall_anomaly", "temperature", "temperature_anomaly",
        "enso_index", "iod_index", "elevation", "slope",
        "flood_frequency", "landslide_frequency", "heat_exposure",
        "population_exposure", "track_length", "asset_criticality"
    ]
    
    for col in numeric_cols:
        if col in df_clean.columns:
            df_clean[col] = pd.to_numeric(df_clean[col], errors="coerce")
            median_val = df_clean[col].median()
            df_clean[col] = df_clean[col].fillna(median_val)
            
    return df_clean

def split_data(
    X: pd.DataFrame, 
    y: pd.Series, 
    test_size: float = 0.20, 
    val_size: float = 0.15,
    random_state: int = 42,
    stratify: bool = True
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.Series, pd.Series, pd.Series]:
    """
    Splits features and target into Train, Validation, and Test sets.
    """
    strat = y if stratify else None
    X_train_val, X_test, y_train_val, y_test = train_test_split(
        X, y, test_size=test_size, random_state=random_state, stratify=strat
    )
    
    val_ratio = val_size / (1.0 - test_size)
    strat_val = y_train_val if stratify else None
    X_train, X_val, y_train, y_val = train_test_split(
        X_train_val, y_train_val, test_size=val_ratio, random_state=random_state, stratify=strat_val
    )
    
    return X_train, X_val, X_test, y_train, y_val, y_test
