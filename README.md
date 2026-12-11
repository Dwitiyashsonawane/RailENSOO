# RAILENSO INTELLIGENCE
### Climate-Aware Coal Supply Chain Intelligence & Disruption Prediction System

RailENSO Intelligence upgrades the original climate-driven railway risk prototype into an end-to-end coal supply-chain analytics, geospatial logistics, inventory forecasting, risk scoring, climate teleconnection, and disruption simulation platform.

---

## Architecture Overview

- **Relational & Spatial Database (`src/db/`, `migrations/`):**
  - Zero-config **SQLite** database (`data/railenso.db`) with 17 relational coal supply-chain tables + the preserved 36 Central India railway segments (`railway_segments`) + configurable thresholds (`risk_config`) + migration tracking (`schema_migrations`).
  - Production **PostgreSQL + PostGIS** schema parity in `migrations/001_postgres_postgis_schema.sql`.
  - Strict 5-tier data provenance (`1_VERIFIED_OFFICIAL`, `2_PUBLIC_HISTORICAL`, `3_DERIVED_ANALYTICAL`, `4_SYNTHETIC_DEMONSTRATION`, `5_SCENARIO_ASSUMPTION`).
- **Preserved Climate-Railway ML Engine (`src/train.py`, `src/predict.py`, `src/explain.py`):**
  - Multi-class `XGBClassifier` (`models/risk_model.pkl`) across 14 climatic, topographic, hazard, and asset-criticality features with live `shap.TreeExplainer` attributions.
- **Modular Analytical Services (`src/services/`):**
  - `supply_chain_service.py`: Overview KPIs, Coal Origins (9 domestic basins & 8 ports), Power Plant intelligence (inventory days, supply gap, supplier dependency %), NetworkX bottleneck ranking, global search.
  - `geospatial_service.py`: Multi-filter Leaflet map payloads for mines, ports, thermal plants, hubs, railway stations, transport corridors, and climate-railway segments.
  - `risk_engine.py`: Configurable 6-dimension Risk Analysis Engine (`Climate 20% + Transport 20% + Inventory 25% + Supplier 15% + Demand 10% + Alt Route 10%`) with explicit non-zero uncertainty proxy when inputs are missing, plus TreeSHAP integration.
  - `climate_service.py`: Dated NOAA ENSO advisories and observed ONI/RONI, BOM DMI/SOI, a published qualitative outlook, regional ERA5 weather context, and a 36-corridor XGBoost what-if evaluator.
  - `forecasting_service.py`: Pre-trained offline plant demand models (`Moving Average 7d`, `Ridge Regression`, `Random Forest`) evaluated with MAE, RMSE, and MAPE (`models/inventory_forecast.pkl`).
  - `scenario_simulator.py`: Deterministic What-If simulation across Rail Disruption, Port Delay, Mine Dispatch Reduction, and Climate-Forced Disruption.
  - `reporting_service.py`: 7 analytical reports exportable as **CSV** and multi-page **PDF**.
- **REST API & Industrial Control-Room UI (`app/api.py`, `frontend/`):**
  - **FastAPI** backend exposing `/api/*` endpoints and serving the compiled **React + Vite + Leaflet** dark industrial UI (`frontend/dist`).

---

## Quick Start

### Prerequisites
- Python 3.10+ (tested on Python 3.13)
- Node.js 18+ (only needed if modifying and rebuilding `frontend/`)

### Install Python Dependencies
```bash
pip install -r requirements.txt
```

### Run the Platform (Windows / Linux / macOS)
Windows:
```cmd
run.bat
```
Linux / macOS:
```bash
chmod +x run.sh
./run.sh
```
Manual launch:
```bash
python src/db/seed_coal_network.py
python -m uvicorn app.api:app --host 0.0.0.0 --port 8000
```
Open `http://localhost:8000` in your browser.

*(The legacy Streamlit prototype remains available via `python -m streamlit run app/app.py`.)*

---

## Rebuilding Frontend (Optional)
```bash
cd frontend
npm install
npm run build
```

## Running Automated Tests
```bash
pip install -r requirements-dev.txt
python -m pytest tests -v
```

## Official India Map
The supply-chain map uses the Survey of India official boundary vector, generalized at
1:16 million, reprojected to WGS84 without manual boundary changes. It includes island
territories and is served locally from `frontend/public/data/india-outline.geojson`.
Source and archive checksum: `frontend/public/data/india-boundary-source.json`.
The map is for an overview of the demonstration network, not railway navigation.

---

## Data Provenance & Limitations
- Current climate uses the checked-in `data/climate/snapshot.json`, imported into SQLite on application startup. The latest snapshot was collected on 11 December 2026, using the NOAA advisory issued on 10 December: **El Niño**. ONI and RONI are separate three-month indices; BOM DMI and SOI retain their own observation windows.
- Regional weather uses November 2026 Copernicus ERA5 reanalysis via Open-Meteo at nine regional reference points, compared with the same calendar month in 1991–2020. Reanalysis is a sourced gridded estimate, not a direct IMD station measurement. Flood/heat exposure fields are documented analytical proxies; cyclone exposure is unavailable.
- The existing synthetic `climate_indicators` table and raw CSV are retained as archived demo/training inputs. The current-condition dashboard reads the sourced `climate_snapshots` and `climate_index_values` tables instead. Six fabricated monthly outlook points have been removed.
- Railway climate inputs are refreshed from the imported indices and nearest regional weather point. Remaining asset features and trained models are still demonstrations. Updated scores require validation; changing the source data does not establish operational accuracy.
- Coalfield, port, and thermal power station coordinates and MW capacities reflect public geographical/CEA reference profiles.
- Operational daily coal stocks, dispatch schedules, rake delays, and illustrative multi-origin supplier allocations represent demonstration datasets clearly labeled in the database and UI (`4_SYNTHETIC_DEMONSTRATION`), and should not be interpreted as live CEA or Indian Railways FOIS feeds.
- ENSO/IOD climate linkages model probabilistic regional hazard exposure rather than claiming deterministic proof of individual track failures.

### Refreshing climate sources
The app works offline using its last verified snapshot and displays its issue date and staleness. To fetch newer source data and update the database, run:
```bash
python -m src.db.climate_sync --download
```
This downloads NOAA/BOM indices and the latest complete weather month (allowing for ERA5 publication delay), validates them, and recomputes segment/route scores. It does not reseed coal stocks, dispatches or saved scenarios. Network or parse failures retain the last imported database snapshot. Weather-provider rate limits can require a later retry. To reimport the already downloaded sources without network access:
```bash
python -m src.db.climate_sync
```
Source URLs, original responses, checksums and regional reference coordinates are in `data/climate/`. No climate download occurs automatically on startup. The dashboard Refresh button reloads the imported snapshot; it does not fetch new external observations.
