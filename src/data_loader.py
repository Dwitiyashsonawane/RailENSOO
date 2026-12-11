"""
data_loader.py
Loads raw and processed datasets for RailENSO.
"""

import json
import os
import pandas as pd
import geopandas as gpd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DATA_DIR = os.path.join(BASE_DIR, "data", "raw")
PROCESSED_DATA_DIR = os.path.join(BASE_DIR, "data", "processed")

def load_enso_data() -> pd.DataFrame:
    path = os.path.join(RAW_DATA_DIR, "enso.csv")
    if not os.path.exists(path):
        raise FileNotFoundError(f"ENSO raw dataset not found at {path}")
    return pd.read_csv(path)

def load_climate_data() -> pd.DataFrame:
    path = os.path.join(RAW_DATA_DIR, "climate.csv")
    if not os.path.exists(path):
        raise FileNotFoundError(f"Climate raw dataset not found at {path}")
    return pd.read_csv(path)

def load_hazards_data() -> pd.DataFrame:
    path = os.path.join(RAW_DATA_DIR, "hazards.csv")
    if not os.path.exists(path):
        raise FileNotFoundError(f"Hazards raw dataset not found at {path}")
    return pd.read_csv(path)

def load_geojson() -> dict:
    path = os.path.join(RAW_DATA_DIR, "railway_segments.geojson")
    if not os.path.exists(path):
        raise FileNotFoundError(f"Railway GeoJSON not found at {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def load_geodataframe() -> gpd.GeoDataFrame:
    path = os.path.join(RAW_DATA_DIR, "railway_segments.geojson")
    if not os.path.exists(path):
        raise FileNotFoundError(f"Railway GeoJSON not found at {path}")
    return gpd.read_file(path)

def load_model_dataset() -> pd.DataFrame:
    path = os.path.join(PROCESSED_DATA_DIR, "model_dataset.csv")
    if not os.path.exists(path):
        raise FileNotFoundError(f"Model processed dataset not found at {path}")
    return pd.read_csv(path)

def load_segments_master() -> pd.DataFrame:
    path = os.path.join(PROCESSED_DATA_DIR, "segments_master.csv")
    if not os.path.exists(path):
        # Fallback to model dataset
        return load_model_dataset()
    return pd.read_csv(path)
