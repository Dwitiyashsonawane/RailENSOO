# RailENSO: Scientific Methodology & Mathematical Formulations

## 1. Causal Framing & Physical Foundations

RailENSO operates on a strict **decision-support causal framing**. It does not assume that large-scale planetary oscillations directly damage steel rails. Instead, it models the cascading chain of physical teleconnections:

$$\text{Planetary Ocean-Atmosphere Oscillations} \xrightarrow{\text{Atmospheric Teleconnection}} \text{Regional Meteorological Anomalies} \xrightarrow{\text{Surface Hydrology \& Thermal Dynamics}} \text{Localized Hazard Pressures} \xrightarrow{\text{Asset Topography \& Network Exposure}} \text{Operational Infrastructure Vulnerability}$$

### 1.1 ENSO & IOD Teleconnections to Central India

* **El Niño–Southern Oscillation (ENSO):** Quantified using the Oceanic Niño Index (ONI) / Niño 3.4 Sea Surface Temperature (SST) anomaly.
  * *La Niña ($\le -0.5\sigma$):* Intensifies Walker circulation and low-level monsoon trough convergence, producing above-average precipitation anomalies and heightened risk of persistent multi-day rain in Central India (Vidarbha, Satpura range, Narmada basin).
  * *El Niño ($\ge +0.5\sigma$):* Weakens monsoon moisture fluxes, elevating ambient summer temperature anomalies, aggravating severe pre-monsoon heatwaves, and raising thermal rail stress.
* **Indian Ocean Dipole (IOD):** Quantified by the Dipole Mode Index (DMI).
  * *Positive IOD ($> +0.4$):* Warms the western Indian Ocean relative to the east, supplying enhanced moisture across peninsular and Central India and frequently counterbalancing or compounding ENSO anomalies.

---

## 2. Feature Definitions & Physical Dimensions

The model consumes 14 physical, climatic, topographic, and exposure features:

| Feature Name | Dimension / Unit | Physical Role & Causal Mechanism |
| :--- | :--- | :--- |
| `rainfall` | mm | Total baseline seasonal precipitation volume over the corridor catchment. |
| `rainfall_anomaly` | Standard deviations ($\sigma$) | Standardized departure from 30-year climatological normal; triggers surface runoff and saturation. |
| `temperature` | °C | Ambient 2-meter air temperature influencing track thermal equilibrium. |
| `temperature_anomaly` | °C | Thermal excursion above seasonal mean; correlates with track buckling hazard during heat spells. |
| `enso_index` | Dimensionless ($\sigma$) | Oceanic Niño Index in the tropical Pacific (Niño 3.4 region). |
| `iod_index` | Dimensionless ($\sigma$) | Indian Ocean Dipole Mode Index (DMI SST gradient). |
| `elevation` | meters ASL | Topographic altitude; low elevations in river basins aggregate floodwaters. |
| `slope` | degrees (°) | Terrain steepness; slopes $>5^\circ$ in Ghat sections escalate mass wasting and cutting collapse risk. |
| `flood_frequency` | events / decade | Historical frequency of track submergence, ballast washout, or bridge scour. |
| `landslide_frequency`| incidents / decade | Historical frequency of boulder falls, mudslides, or embankment slips. |
| `heat_exposure` | Index ($0.0 - 1.0$) | Cumulative duration of track temperatures exceeding the continuous welded rail (CWR) stress-free threshold ($T_d + 25^\circ\text{C}$). |
| `population_exposure`| Index ($0.0 - 1.0$) | Density of urban/semi-urban settlements adjacent to the railway line. |
| `track_length` | kilometers | Spatial length of the railway corridor segment. |
| `asset_criticality` | Index ($0.0 - 1.0$) | Network centrality, freight throughput (e.g. coal/steel corridors), and passenger density. |

---

## 3. Machine Learning Formulation

### 3.1 Objective & Model Choice
The primary risk engine uses **Extreme Gradient Boosting (XGBoost)** via `XGBClassifier`:
* **Objective Function:** Multi-class log-loss with soft probability estimation:
  $$\mathcal{L} = -\sum_{i=1}^N \sum_{k=0}^{K-1} y_{ik} \log p_{ik}$$
  where $K = 3$ corresponding to classes:
  $$\text{Class 0: LOW} \quad (0.00 \le \text{Risk} \le 0.33)$$
  $$\text{Class 1: MEDIUM} \quad (0.34 \le \text{Risk} \le 0.66)$$
  $$\text{Class 2: HIGH} \quad (0.67 \le \text{Risk} \le 1.00)$$

### 3.2 Continuous Risk Score Formulation
To provide actionable granularity for railway engineers, a continuous decision-support index $R \in [0.05, 0.98]$ is derived from the predicted class probability distribution $\mathbf{p} = [p_0, p_1, p_2]$:
$$R = 0.16 \cdot p_0 + 0.50 \cdot p_1 + 0.85 \cdot p_2$$
This ensures smooth behavioral transitions during scenario simulation while remaining strictly aligned with discrete risk thresholds.

---

## 4. Explainable AI with SHAP (Shapley Additive exPlanations)

To eliminate black-box risk assignments in safety-critical rail environments, RailENSO integrates **TreeSHAP**:

$$f(x) = \phi_0 + \sum_{j=1}^{M} \phi_j(x)$$

Where:
* $\phi_0$ is the base expected value across the training distribution.
* $\phi_j(x)$ is the local Shapley marginal attribution for feature $j$ on segment $x$.
* For target class $k = 2$ (HIGH RISK), $\phi_j > 0$ indicates a vulnerability escalater (e.g., severe rainfall anomaly or high asset criticality), whereas $\phi_j < 0$ denotes a mitigating factor (e.g., flat terrain or low historical flood incidence).

---

## 5. Model Validation & Performance

The model was validated on an independent test partition using stratified and chronological splitting:

* **Overall Test Accuracy:** $91.0\%$
* **Weighted Precision:** $91.1\%$
* **Weighted Recall:** $91.0\%$
* **Weighted F1 Score:** $90.8\%$

```
             Precision    Recall    F1-Score    Support
LOW             0.94       0.91       0.93        34
MEDIUM          0.90       0.94       0.92       115
HIGH            0.93       0.79       0.85        29
```

---

## 6. Official Methodology Disclaimer

> **Notice:** RailENSO is a hackathon prototype demonstrating a climate-to-risk decision-support workflow. Prototype data and model outputs should not be interpreted as operational railway safety forecasts. Production deployment would require validated historical railway incident data, official climate datasets, formal seasonal forecasts, domain validation, and operational integration with Indian Railways zonal control systems.
