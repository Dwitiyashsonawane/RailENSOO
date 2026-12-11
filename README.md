# RAILENSO INTELLIGENCE
### Predictive Analytics for Coal Supply Chain Disruptions and Thermal Power Plant Efficiency during El Niño using Time-Series

**An integrated climate-risk analytics, railway disruption prediction, geospatial logistics and coal inventory intelligence platform.**

RailENSO Intelligence is an end-to-end decision-support platform designed to analyse the impact of climate variability on India's coal supply chain and thermal power plant fuel availability.

The platform integrates ENSO and IOD climate indicators, railway disruption prediction using Machine Learning, explainable AI, coal inventory forecasting, geospatial network analysis and scenario-based disruption simulation.

It extends the original climate-driven railway risk prototype into a modular supply-chain intelligence system that supports risk assessment, operational analysis and what-if decision-making.

---

## 1. Key Capabilities

| Module | Capabilities |
|---|---|
| Climate Intelligence | ENSO, ONI, RONI, IOD, DMI, SOI and regional weather context |
| Railway Risk Prediction | Multi-class XGBoost classification across 36 railway segments |
| Explainable AI | SHAP-based feature attribution and risk interpretation |
| Coal Supply Chain | Coal mines, ports, thermal plants, suppliers and transport corridors |
| Inventory Intelligence | Inventory days, supply gaps and demand forecasting |
| Geospatial Analytics | Interactive Leaflet maps and infrastructure visualization |
| Risk Assessment | Six-dimensional configurable supply-chain risk engine |
| Scenario Simulation | Rail disruption, port delays, mine dispatch reduction and climate-driven scenarios |
| Analytical Reporting | Seven reports with CSV and PDF export |

## 2. System Architecture

RailENSO follows a modular architecture consisting of a relational data layer, analytical services, machine learning components, REST API and interactive frontend.

### Architecture Components

**A. Database and Data Management**
- Zero-configuration SQLite database with 17 relational coal supply-chain tables.
- Preserved railway network containing 36 Central India railway segments.
- Configurable risk thresholds and schema migration tracking.
- PostgreSQL and PostGIS production-oriented schema parity.
- Five-tier data provenance classification.

**B. Machine Learning and Explainability**
- XGBoost multi-class railway risk classification.
- Fourteen climatic, topographic, hazard and asset-criticality input features.
- SHAP TreeExplainer for feature-level risk interpretation.
- Offline plant demand forecasting models.

**C. Analytical Services**
- `supply_chain_service.py` – Supply-chain KPIs, coal origins, supplier dependencies and network bottlenecks.
- `geospatial_service.py` – Infrastructure and railway network mapping.
- `risk_engine.py` – Configurable six-dimensional risk assessment.
- `climate_service.py` – Climate observations, advisories and railway what-if evaluation.
- `forecasting_service.py` – Coal inventory and demand forecasting.
- `scenario_simulator.py` – Disruption scenario simulation.
- `reporting_service.py` – Analytical report generation and export.

**D. Application Layer**
- FastAPI REST backend.
- React and Vite frontend.
- Leaflet-based interactive geospatial visualization.
- Industrial control-room dashboard interface.

## 3. Risk Assessment Framework

The platform implements a configurable six-dimensional risk assessment framework.

| Risk Dimension | Weight |
|---|---:|
| Climate Risk | 20% |
| Transport Risk | 20% |
| Inventory Risk | 25% |
| Supplier Risk | 15% |
| Demand Risk | 10% |
| Alternative Route Risk | 10% |
| **Total** | **100%** |

The framework combines operational and environmental indicators to generate an integrated supply-chain risk assessment. An explicit non-zero uncertainty proxy is retained when required input information is unavailable.

TreeSHAP integration provides additional insight into the contribution of individual features to railway risk predictions.

## 4. Machine Learning and Forecasting

**Railway Disruption Prediction**
- Algorithm: XGBoost Classifier.
- Model: `models/risk_model.pkl`
- Input: 14 climatic, topographic, hazard and infrastructure-related features.
- Output: Multi-class railway risk classification.
- Explainability: SHAP TreeExplainer.

**Inventory Demand Forecasting**

The platform includes three offline forecasting approaches:

1. Moving Average (7-day)
2. Ridge Regression
3. Random Forest

Model evaluation uses:
- Mean Absolute Error (MAE)
- Root Mean Squared Error (RMSE)
- Mean Absolute Percentage Error (MAPE)

Model artifact: `models/inventory_forecast.pkl`

## 5. Disruption Scenario Simulation

RailENSO supports deterministic what-if analysis across four disruption categories:

- **Rail Disruption:** Evaluates the impact of railway network interruptions.
- **Port Delay:** Analyses delays affecting imported coal movement.
- **Mine Dispatch Reduction:** Simulates reduced coal availability from mining origins.
- **Climate-Forced Disruption:** Evaluates hypothetical climate-related supply-chain disruptions.

These simulations help assess potential inventory gaps, supply availability and network-level operational consequences.

## 6. Technology Stack

| Category | Technologies |
|---|---|
| Programming | Python |
| Machine Learning | XGBoost, Scikit-learn |
| Explainable AI | SHAP |
| Data Analysis | Pandas, NumPy |
| Backend | FastAPI, Uvicorn |
| Frontend | React, Vite, JavaScript |
| Geospatial | Leaflet, GeoJSON |
| Graph Analytics | NetworkX |
| Database | SQLite, PostgreSQL, PostGIS |
| Testing | Pytest |
| Reporting | CSV, PDF |

## 7. Repository Structure

```text
RailENSO/
│
├── app/
│   ├── api.py
│   └── app.py
│
├── src/
│   ├── db/
│   ├── services/
│   ├── train.py
│   ├── predict.py
│   └── explain.py
│
├── frontend/
│   ├── src/
│   ├── public/
│   └── dist/
│
├── models/
│   ├── risk_model.pkl
│   └── inventory_forecast.pkl
│
├── data/
│   └── climate/
│
├── migrations/
├── tests/
├── Documents/
│
├── requirements.txt
├── requirements-dev.txt
├── run.bat
├── run.sh
└── README.md
```

*The structure above represents the major project components; additional configuration, data and supporting files are maintained in their respective directories.*

## 8. Installation and Execution

### Prerequisites

- Python 3.10 or later.
- Node.js 18 or later (only required when rebuilding the frontend).
- Git (for repository management).

### Step 1: Clone the Repository

```bash
git clone https://github.com/Dwitiyashsonawane/RailENSOO.git
cd RailENSOO
```

### Step 2: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 3: Launch the Platform

**Windows**

```powershell
run.bat
```

**Linux / macOS**

```bash
chmod +x run.sh
./run.sh
```

**Manual Launch**

```bash
python -m src.db.seed_coal_network
python -m uvicorn app.api:app --host 0.0.0.0 --port 8000
```

### Step 4: Access the Dashboard

Open the following address in your browser:

**http://localhost:8000**

### Optional: Legacy Streamlit Prototype

```bash
python -m streamlit run app/app.py
```

## 9. Frontend Development

To modify and rebuild the React frontend:

```bash
cd frontend
npm install
npm run build
```

The compiled application is generated in `frontend/dist/`.

## 10. Automated Testing

Install development dependencies:

```bash
pip install -r requirements-dev.txt
```

Run the test suite:

```bash
python -m pytest tests -v
```

## 11. Climate Data and Geographic Sources

The platform incorporates climate information and geographical reference data from the following sources:

- **NOAA:** ENSO advisories and Oceanic Niño Index observations.
- **Bureau of Meteorology (BOM):** Dipole Mode Index and Southern Oscillation Index observations.
- **Copernicus ERA5:** Regional historical weather reanalysis.
- **Survey of India:** Official generalized India boundary vector.
- **CEA and public reference profiles:** Thermal power station and infrastructure reference information.

The official India boundary is generalized at 1:16 million scale, reprojected to WGS84 and served locally through:

`frontend/public/data/india-outline.geojson`

The associated source metadata and archive checksum are maintained in:

`frontend/public/data/india-boundary-source.json`

The map provides an overview of the demonstration network and is not intended for railway navigation.

## 12. Data Provenance and Limitations

RailENSO maintains a five-tier data provenance framework:

| Classification | Description |
|---|---|
| 1 | Verified Official |
| 2 | Public Historical |
| 3 | Derived Analytical |
| 4 | Synthetic Demonstration |
| 5 | Scenario Assumption |

**Climate Data**
- The checked-in climate snapshot was collected on 11 December 2026, using the NOAA advisory issued on 10 December 2026.
- The snapshot indicates El Niño conditions.
- ONI and RONI are maintained as separate three-month indices.
- BOM DMI and SOI retain their respective observation periods.
- Regional weather context uses November 2026 Copernicus ERA5 reanalysis at nine regional reference points, compared with the 1991–2020 calendar-month baseline.

**Demonstration Data**
- Operational coal stocks, dispatch schedules, rake delays and illustrative supplier allocations use synthetic demonstration datasets.
- These datasets are not live CEA or Indian Railways FOIS operational feeds.
- Some infrastructure features and trained model outputs remain demonstration components and require further validation.

**Model Limitations**
- Climate-risk relationships represent probabilistic regional hazard exposure rather than deterministic proof of individual railway failures.
- Risk scores and forecasting results should not be interpreted as validated operational predictions without further testing against real-world historical operational data.
- ERA5 is a gridded reanalysis product and not a direct IMD station measurement.
- Cyclone exposure is currently unavailable.

## 13. Refreshing Climate Data

RailENSO supports offline operation using its latest imported climate snapshot.

To download and import updated climate observations:

```bash
python -m src.db.climate_sync --download
```

The process:
1. Retrieves NOAA and BOM climate indices.
2. Fetches the latest complete available weather month.
3. Validates downloaded observations.
4. Updates the local climate database.
5. Recomputes railway segment and route risk scores.

To reimport already downloaded climate sources without network access:

```bash
python -m src.db.climate_sync
```

Network or parsing failures retain the last successfully imported database snapshot. Climate synchronization does not reseed coal stocks, dispatch schedules or saved scenarios.

**Note:** The dashboard Refresh button reloads the imported snapshot; it does not independently download new external climate observations.

## 14. Project Scope and Future Enhancements

Potential future development includes:

- Integration with verified real-time coal dispatch and railway operational feeds.
- Expanded historical validation of railway disruption predictions.
- Improved forecasting using actual plant-level inventory and consumption records.
- Advanced climate-risk modelling and regional calibration.
- Production deployment using PostgreSQL and PostGIS.
- Enhanced alternative-route optimization and operational decision support.

## 15. Academic Project Information

**Project:** RailENSO Intelligence  
**Domain:** Artificial Intelligence, Machine Learning, Climate Analytics and Supply Chain Management  
**Project Type:** Problem-Based Learning (PBL)

This project demonstrates the application of Machine Learning, explainable AI, geospatial analytics and data-driven decision support to climate-aware coal supply-chain management.

---

**Repository:** [Dwitiyashsonawane/RailENSOO](https://github.com/Dwitiyashsonawane/RailENSOO)

