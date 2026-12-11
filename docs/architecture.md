# RailENSO: System Architecture

## 1. Executive Summary

**RailENSO** is an end-to-end decision-support platform designed to transform large-scale climate signals (such as El Niño–Southern Oscillation [ENSO] and the Indian Ocean Dipole [IOD]) into segment-level railway infrastructure vulnerability assessments.

---

## 2. Scientific Framing & Causal Flow

RailENSO strictly observes physical teleconnection causality:

```mermaid
flowchart TD
    A["Large-Scale Ocean-Atmosphere Indices<br>(ENSO Niño 3.4 / ONI, IOD DMI)"] --> B["Regional Atmospheric Forcing<br>(Monsoon Circulation, Convective Regimes)"]
    B --> C["Local Meteorological Anomalies<br>(Rainfall Anomaly σ, Temperature Anomaly °C)"]
    C --> D["Hazard Pressures<br>(Flash Inundation, Slope Instability, Track Buckling Heat)"]
    D --> E["Infrastructure Exposure & Topography<br>(Gradient, River Basins, Traffic Criticality, Span)"]
    E --> F["Extreme Gradient Boosting (XGBoost)<br>Multi-Class Risk Model"]
    F --> G["Segment Risk Assessment<br>(Continuous Calibrated Score & Discrete Level)"]
    G --> H["Explainable AI (SHAP TreeExplainer)<br>Local & Global Attributions"]
    H --> I["Decision Support & Scenario Simulator<br>(Operational Advisory & Horizon Planning)"]
```

---

## 3. Hackathon Prototype Architecture

For the 8-hour hackathon MVP, the system runs locally with zero external API dependencies, sub-10 second cold start, and full offline caching:

```mermaid
flowchart LR
    subgraph Data Layer
        A1["data/raw/enso.csv"]
        A2["data/raw/climate.csv"]
        A3["data/raw/hazards.csv"]
        A4["data/raw/railway_segments.geojson"]
    end

    subgraph Feature & ML Pipeline
        B1["src/data_loader.py"]
        B2["src/preprocessing.py"]
        B3["src/feature_engineering.py"]
        B4["src/train.py"]
        B5["models/risk_model.pkl"]
    end

    subgraph Inference & Explainability
        C1["src/predict.py"]
        C2["src/explain.py (SHAP)"]
    end

    subgraph Presentation Layer
        D1["src/map_builder.py (Folium)"]
        D2["app/app.py (Streamlit UI)"]
        D3["Plotly Analytics & Scenario Simulator"]
    end

    A1 & A2 & A3 & A4 --> B1
    B1 --> B2 --> B3 --> B4 --> B5
    B5 --> C1 & C2
    C1 & C2 --> D2
    D1 --> D2
    D2 --> D3
```

### Prototype Component Matrix

| Component | Technology | Responsibility |
| :--- | :--- | :--- |
| **Data Generator** | `src/generate_demo_data.py` | Generates reproducible (seed 42) physics-grounded dataset for 36 Central India segments |
| **Spatial Engine** | `geopandas`, `shapely`, `folium` | Renders LineString railway geometry with risk color encoding and interactive popups |
| **ML Engine** | `xgboost.XGBClassifier` | 14-feature multi-class risk classifier with `multi:softprob` probability output |
| **Explainability** | `shap.TreeExplainer` | Local Shapley additive feature attributions for risk diagnosis |
| **Dashboard** | `Streamlit 1.56` + `streamlit-folium` | Executive KPI dashboard, full GIS map, deep-dive profiles, and scenario simulator |

---

## 4. Production Target Architecture

In an operational deployment across the 68,000+ route km of the Indian Railways network, RailENSO would scale into an event-driven, cloud-native architecture:

```mermaid
flowchart TD
    subgraph Ingestion Layer
        I1["NOAA Climate Prediction Center<br>(Monthly ONI / ENSO Forecasts)"]
        I2["IMD Gridded Rainfall (0.25°)<br>& AWS Ground Stations"]
        I3["Copernicus ERA5 / GFS Reanalysis<br>& Seasonal Multi-Model Ensembles"]
        I4["ISRO Bhuvan / SRTM 30m DEM<br>(Topography & Slope)"]
        I5["CRIS / Indian Railways Asset DB<br>(Track GIS, Bridges, Signaling, Traffic)"]
    end

    subgraph Orchestration & Data Platform
        O1["Apache Airflow / Cloud Composer<br>(Scheduled Ingestion DAGs)"]
        O2["Cloud Storage (GCS / S3)<br>(Raw Gridded NetCDF / GRIB2 / GeoTIFF)"]
        O3["Dataform / dbt Core<br>(ELT Transformations & Feature Store)"]
        O4["PostgreSQL + PostGIS<br>(Spatial Railway Asset Data Warehouse)"]
    end

    subgraph Machine Learning Platform
        M1["Model Registry (MLflow / Vertex AI)"]
        M2["Distributed Training (XGBoost / LightGBM)"]
        M3["Automated Drift Detection & Retraining"]
        M4["Pre-computed SHAP Tree Baselines"]
    end

    subgraph API & Services
        S1["FastAPI Microservices Cluster"]
        S2["Asynchronous Task Queue (Celery / Redis)"]
        S3["Vector Tile Server (pg_tileserv / Tegola)"]
    end

    subgraph Presentation & Operations
        U1["React Full-Stack Frontend"]
        U2["MapLibre GL / Deck.gl GPU Map"]
        U3["Operations Control Room Dashboard"]
        U4["SMS / WhatsApp / Rail-Madad Automated Alerts"]
    end

    I1 & I2 & I3 & I4 & I5 --> O1
    O1 --> O2 --> O3 --> O4
    O4 --> M2 --> M1
    M1 --> S1
    O4 --> S3
    S1 & S3 --> U1 --> U2 & U3 & U4
```

---

## 5. Security, Reliability & Latency SLAs

* **Cold Start:** Under 2 seconds with cached serialized tree models (`joblib`).
* **Inference Latency:** < 15ms per segment prediction; < 60ms for full-batch 36-segment pilot recalculation during scenario slider interaction.
* **SHAP Computation:** Instantaneous local attributions utilizing tree-path caching in `shap.TreeExplainer`.
* **Resilience:** Graceful fallback to static historical averages if upstream meteorological gridded feeds experience latency or dropouts.
