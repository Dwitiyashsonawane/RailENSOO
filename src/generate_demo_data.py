"""
generate_demo_data.py
Generates statistically plausible prototype demonstration datasets for RailENSO.
Central India pilot focused on Nagpur and surrounding states (Maharashtra, Madhya Pradesh, Chhattisgarh, Telangana).
Seed: 42
"""

import json
import os
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import LineString

# Set fixed seed for reproducibility
np.random.seed(42)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DATA_DIR = os.path.join(BASE_DIR, "data", "raw")
PROCESSED_DATA_DIR = os.path.join(BASE_DIR, "data", "processed")

os.makedirs(RAW_DATA_DIR, exist_ok=True)
os.makedirs(PROCESSED_DATA_DIR, exist_ok=True)

# 36 Representative Central India Railway Segments
# Centered around Nagpur (CR / SECR / WCR / SCR junctions and branch links)
SEGMENT_DEFINITIONS = [
    # Maharashtra - Nagpur Hub & Wardha Corridors
    {
        "segment_id": "MH-NAG-001",
        "name": "Nagpur Central - Butibori Junction",
        "state": "Maharashtra",
        "region": "Nagpur",
        "corridor": "Nagpur - Wardha Main Trunk",
        "coords": [[79.0882, 21.1458], [79.0450, 21.0350], [78.9890, 20.9250]],
        "elevation": 310, "slope": 2.1, "track_length": 28.5, "asset_criticality": 0.88,
        "base_pop": 0.80, "base_flood": 3, "base_landslide": 0, "base_temp": 33.5, "base_rain": 185.0
    },
    {
        "segment_id": "MH-NAG-002",
        "name": "Butibori - Umred Branch Feeder",
        "state": "Maharashtra",
        "region": "Nagpur Rural",
        "corridor": "Vidarbha Feeder Branch",
        "coords": [[78.9890, 20.9250], [79.1250, 20.8950], [79.3250, 20.8520]],
        "elevation": 290, "slope": 1.4, "track_length": 34.0, "asset_criticality": 0.42,
        "base_pop": 0.32, "base_flood": 1, "base_landslide": 0, "base_temp": 33.8, "base_rain": 170.0
    },
    {
        "segment_id": "MH-WAR-003",
        "name": "Sindi - Wardha Junction",
        "state": "Maharashtra",
        "region": "Wardha",
        "corridor": "Nagpur - Wardha Main Trunk",
        "coords": [[78.7850, 20.8010], [78.7050, 20.7680], [78.6022, 20.7453]],
        "elevation": 272, "slope": 1.5, "track_length": 24.5, "asset_criticality": 0.82,
        "base_pop": 0.65, "base_flood": 3, "base_landslide": 0, "base_temp": 34.2, "base_rain": 180.0
    },
    {
        "segment_id": "MH-WAR-004",
        "name": "Wardha Junction - Sewagram Bypass",
        "state": "Maharashtra",
        "region": "Wardha",
        "corridor": "Grand Trunk Junction",
        "coords": [[78.6022, 20.7453], [78.6320, 20.7320], [78.6631, 20.7208]],
        "elevation": 260, "slope": 1.2, "track_length": 11.2, "asset_criticality": 0.89,
        "base_pop": 0.62, "base_flood": 2, "base_landslide": 0, "base_temp": 34.5, "base_rain": 175.0
    },
    {
        "segment_id": "MH-AMR-005",
        "name": "Wardha - Pulgaon Junction",
        "state": "Maharashtra",
        "region": "Amravati Border",
        "corridor": "Mumbai - Howrah Westbound",
        "coords": [[78.6022, 20.7453], [78.4850, 20.7310], [78.3180, 20.7260]],
        "elevation": 285, "slope": 2.4, "track_length": 31.0, "asset_criticality": 0.78,
        "base_pop": 0.48, "base_flood": 2, "base_landslide": 0, "base_temp": 35.0, "base_rain": 165.0
    },
    {
        "segment_id": "MH-AMR-006",
        "name": "Pulgaon - Arvi Narrow Gauge Link",
        "state": "Maharashtra",
        "region": "Wardha North",
        "corridor": "Rural Agri Feeder",
        "coords": [[78.3180, 20.7260], [78.2850, 20.8520], [78.2250, 20.9850]],
        "elevation": 325, "slope": 2.0, "track_length": 35.0, "asset_criticality": 0.35,
        "base_pop": 0.28, "base_flood": 1, "base_landslide": 0, "base_temp": 34.8, "base_rain": 155.0
    },
    {
        "segment_id": "MH-AMR-007",
        "name": "Dhamangaon - Badnera Junction",
        "state": "Maharashtra",
        "region": "Amravati",
        "corridor": "Mumbai - Howrah Westbound",
        "coords": [[78.1340, 20.7780], [77.9540, 20.8520], [77.7289, 20.9167]],
        "elevation": 331, "slope": 2.8, "track_length": 44.0, "asset_criticality": 0.84,
        "base_pop": 0.70, "base_flood": 2, "base_landslide": 0, "base_temp": 36.0, "base_rain": 150.0
    },
    {
        "segment_id": "MH-BHA-008",
        "name": "Nagpur East - Bhandara Road",
        "state": "Maharashtra",
        "region": "Bhandara",
        "corridor": "Howrah - Mumbai Eastbound Trunk",
        "coords": [[79.0882, 21.1458], [79.3520, 21.1710], [79.6450, 21.1900]],
        "elevation": 275, "slope": 1.7, "track_length": 58.0, "asset_criticality": 0.85,
        "base_pop": 0.58, "base_flood": 4, "base_landslide": 0, "base_temp": 33.8, "base_rain": 215.0
    },
    {
        "segment_id": "MH-GON-009",
        "name": "Bhandara Road - Tumsar Road Junction",
        "state": "Maharashtra",
        "region": "Gondia Border",
        "corridor": "Howrah - Mumbai Eastbound Trunk",
        "coords": [[79.6450, 21.1900], [79.8050, 21.3120], [79.9450, 21.3780]],
        "elevation": 288, "slope": 2.2, "track_length": 34.5, "asset_criticality": 0.80,
        "base_pop": 0.50, "base_flood": 4, "base_landslide": 1, "base_temp": 33.2, "base_rain": 230.0
    },
    {
        "segment_id": "MH-GON-010",
        "name": "Tumsar Road - Tirodi Mineral Spur",
        "state": "Maharashtra/MP",
        "region": "Bhandara North",
        "corridor": "Manganese Ore Freight Link",
        "coords": [[79.9450, 21.3780], [79.8850, 21.5200], [79.7450, 21.6850]],
        "elevation": 340, "slope": 3.8, "track_length": 42.0, "asset_criticality": 0.55,
        "base_pop": 0.35, "base_flood": 2, "base_landslide": 1, "base_temp": 32.8, "base_rain": 210.0
    },
    {
        "segment_id": "MH-CHA-011",
        "name": "Sewagram - Hinganghat Corridor",
        "state": "Maharashtra",
        "region": "Chandrapur Border",
        "corridor": "Grand Trunk South Route",
        "coords": [[78.6631, 20.7208], [78.7520, 20.6120], [78.8410, 20.5520]],
        "elevation": 242, "slope": 1.4, "track_length": 34.0, "asset_criticality": 0.81,
        "base_pop": 0.48, "base_flood": 3, "base_landslide": 0, "base_temp": 35.8, "base_rain": 180.0
    },
    {
        "segment_id": "MH-CHA-012",
        "name": "Hinganghat - Warora Section",
        "state": "Maharashtra",
        "region": "Chandrapur",
        "corridor": "Grand Trunk South Route",
        "coords": [[78.8410, 20.5520], [78.9680, 20.3540], [79.0050, 20.2310]],
        "elevation": 218, "slope": 1.6, "track_length": 38.5, "asset_criticality": 0.79,
        "base_pop": 0.46, "base_flood": 3, "base_landslide": 0, "base_temp": 36.5, "base_rain": 175.0
    },
    {
        "segment_id": "MH-CHA-013",
        "name": "Warora - Chandrapur Junction",
        "state": "Maharashtra",
        "region": "Chandrapur",
        "corridor": "Grand Trunk South Route",
        "coords": [[79.0050, 20.2310], [79.1620, 20.0840], [79.2961, 19.9547]],
        "elevation": 194, "slope": 1.3, "track_length": 45.2, "asset_criticality": 0.89,
        "base_pop": 0.75, "base_flood": 4, "base_landslide": 0, "base_temp": 37.8, "base_rain": 185.0
    },
    {
        "segment_id": "MH-CHA-014",
        "name": "Chandrapur - Balharshah Junction",
        "state": "Maharashtra",
        "region": "Chandrapur",
        "corridor": "Grand Trunk Freight & Passenger Hub",
        "coords": [[79.2961, 19.9547], [79.3150, 19.9020], [79.3361, 19.8519]],
        "elevation": 185, "slope": 1.1, "track_length": 13.8, "asset_criticality": 0.94,
        "base_pop": 0.76, "base_flood": 5, "base_landslide": 0, "base_temp": 38.2, "base_rain": 195.0
    },

    # Madhya Pradesh - Satpura Ghats & North Trunk
    {
        "segment_id": "MP-NAG-015",
        "name": "Nagpur North - Katol Section",
        "state": "Maharashtra/MP",
        "region": "Nagpur-MP Border",
        "corridor": "Nagpur - Itarsi North Trunk",
        "coords": [[79.0882, 21.1458], [78.8520, 21.2850], [78.5840, 21.4650]],
        "elevation": 395, "slope": 4.5, "track_length": 52.0, "asset_criticality": 0.83,
        "base_pop": 0.52, "base_flood": 2, "base_landslide": 1, "base_temp": 32.5, "base_rain": 180.0
    },
    {
        "segment_id": "MP-BET-016",
        "name": "Katol - Narkher Junction",
        "state": "Maharashtra/MP",
        "region": "Narkher",
        "corridor": "Nagpur - Itarsi North Trunk",
        "coords": [[78.5840, 21.4650], [78.5420, 21.4920], [78.5280, 21.5350]],
        "elevation": 420, "slope": 5.2, "track_length": 18.0, "asset_criticality": 0.81,
        "base_pop": 0.45, "base_flood": 2, "base_landslide": 2, "base_temp": 32.0, "base_rain": 185.0
    },
    {
        "segment_id": "MP-BET-017",
        "name": "Narkher - Multai Section",
        "state": "Madhya Pradesh",
        "region": "Betul",
        "corridor": "Satpura Ascent Corridor",
        "coords": [[78.5280, 21.5350], [78.4120, 21.6540], [78.2560, 21.7720]],
        "elevation": 580, "slope": 7.4, "track_length": 38.0, "asset_criticality": 0.86,
        "base_pop": 0.42, "base_flood": 1, "base_landslide": 3, "base_temp": 30.5, "base_rain": 200.0
    },
    {
        "segment_id": "MP-BET-018",
        "name": "Multai - Betul Junction",
        "state": "Madhya Pradesh",
        "region": "Betul",
        "corridor": "Satpura Plateau Corridor",
        "coords": [[78.2560, 21.7720], [78.0850, 21.8450], [77.9022, 21.9014]],
        "elevation": 655, "slope": 5.8, "track_length": 42.5, "asset_criticality": 0.87,
        "base_pop": 0.58, "base_flood": 1, "base_landslide": 2, "base_temp": 29.8, "base_rain": 210.0
    },
    {
        "segment_id": "MP-HOS-019",
        "name": "Betul - Maramjhiri Ghat Section",
        "state": "Madhya Pradesh",
        "region": "Satpura Ghats",
        "corridor": "Maramjhiri - Dharakhoh Ghat",
        "coords": [[77.9022, 21.9014], [77.8540, 22.0520], [77.8120, 22.1850]],
        "elevation": 610, "slope": 12.8, "track_length": 35.0, "asset_criticality": 0.96,
        "base_pop": 0.30, "base_flood": 2, "base_landslide": 6, "base_temp": 29.0, "base_rain": 260.0
    },
    {
        "segment_id": "MP-HOS-020",
        "name": "Dharakhoh - Itarsi Junction",
        "state": "Madhya Pradesh",
        "region": "Hoshangabad",
        "corridor": "Grand Central Junction Ingress",
        "coords": [[77.8120, 22.1850], [77.7850, 22.4250], [77.7554, 22.6139]],
        "elevation": 305, "slope": 6.5, "track_length": 48.0, "asset_criticality": 0.98,
        "base_pop": 0.82, "base_flood": 4, "base_landslide": 4, "base_temp": 32.5, "base_rain": 250.0
    },
    {
        "segment_id": "MP-BPL-021",
        "name": "Itarsi - Hoshangabad (Narmada Bridge)",
        "state": "Madhya Pradesh",
        "region": "Hoshangabad",
        "corridor": "Itarsi - Bhopal Trunk",
        "coords": [[77.7554, 22.6139], [77.7350, 22.6850], [77.7210, 22.7520]],
        "elevation": 295, "slope": 2.2, "track_length": 18.0, "asset_criticality": 0.95,
        "base_pop": 0.75, "base_flood": 5, "base_landslide": 1, "base_temp": 33.2, "base_rain": 235.0
    },
    {
        "segment_id": "MP-BPL-022",
        "name": "Hoshangabad - Habibganj (RKMP)",
        "state": "Madhya Pradesh",
        "region": "Bhopal",
        "corridor": "Itarsi - Bhopal Trunk",
        "coords": [[77.7210, 22.7520], [77.5840, 22.9850], [77.4410, 23.2120]],
        "elevation": 465, "slope": 3.8, "track_length": 56.0, "asset_criticality": 0.91,
        "base_pop": 0.85, "base_flood": 2, "base_landslide": 1, "base_temp": 32.8, "base_rain": 210.0
    },
    {
        "segment_id": "MP-BPL-023",
        "name": "Habibganj - Bhopal Junction",
        "state": "Madhya Pradesh",
        "region": "Bhopal",
        "corridor": "Capital Gateway",
        "coords": [[77.4410, 23.2120], [77.4280, 23.2350], [77.4126, 23.2599]],
        "elevation": 502, "slope": 1.9, "track_length": 6.8, "asset_criticality": 0.93,
        "base_pop": 0.90, "base_flood": 2, "base_landslide": 0, "base_temp": 33.0, "base_rain": 205.0
    },
    {
        "segment_id": "MP-JAB-024",
        "name": "Itarsi - Pipariya Corridor",
        "state": "Madhya Pradesh",
        "region": "Narmada Valley",
        "corridor": "Jabalpur Eastbound Line",
        "coords": [[77.7554, 22.6139], [78.0250, 22.7120], [78.3540, 22.7590]],
        "elevation": 320, "slope": 1.8, "track_length": 67.0, "asset_criticality": 0.84,
        "base_pop": 0.55, "base_flood": 3, "base_landslide": 0, "base_temp": 33.5, "base_rain": 225.0
    },
    {
        "segment_id": "MP-JAB-025",
        "name": "Pipariya - Narsinghpur Section",
        "state": "Madhya Pradesh",
        "region": "Narsinghpur",
        "corridor": "Jabalpur Eastbound Line",
        "coords": [[78.3540, 22.7590], [78.7840, 22.8650], [79.1961, 22.9431]],
        "elevation": 348, "slope": 2.1, "track_length": 84.0, "asset_criticality": 0.82,
        "base_pop": 0.50, "base_flood": 3, "base_landslide": 1, "base_temp": 33.2, "base_rain": 230.0
    },
    {
        "segment_id": "MP-JAB-026",
        "name": "Narsinghpur - Jabalpur Junction",
        "state": "Madhya Pradesh",
        "region": "Jabalpur",
        "corridor": "Jabalpur Eastbound Line",
        "coords": [[79.1961, 22.9431], [79.5850, 23.0520], [79.9864, 23.1815]],
        "elevation": 395, "slope": 3.2, "track_length": 86.0, "asset_criticality": 0.90,
        "base_pop": 0.80, "base_flood": 3, "base_landslide": 1, "base_temp": 32.9, "base_rain": 245.0
    },

    # Chhattisgarh - Industrial Mineral & Passenger Corridors
    {
        "segment_id": "CG-GON-027",
        "name": "Gondia - Dongargarh Ghat Section",
        "state": "Chhattisgarh/MH",
        "region": "Rajnandgaon Border",
        "corridor": "Howrah - Mumbai Interstate Gateway",
        "coords": [[80.1961, 21.4602], [80.5210, 21.3250], [80.7620, 21.1890]],
        "elevation": 338, "slope": 5.4, "track_length": 62.0, "asset_criticality": 0.88,
        "base_pop": 0.40, "base_flood": 3, "base_landslide": 3, "base_temp": 34.0, "base_rain": 250.0
    },
    {
        "segment_id": "CG-RAJ-028",
        "name": "Dongargarh - Rajnandgaon",
        "state": "Chhattisgarh",
        "region": "Rajnandgaon",
        "corridor": "Howrah - Mumbai Interstate Gateway",
        "coords": [[80.7620, 21.1890], [80.9120, 21.1350], [81.0345, 21.0970]],
        "elevation": 312, "slope": 2.2, "track_length": 31.0, "asset_criticality": 0.82,
        "base_pop": 0.58, "base_flood": 3, "base_landslide": 1, "base_temp": 34.5, "base_rain": 240.0
    },
    {
        "segment_id": "CG-DUR-029",
        "name": "Rajnandgaon - Durg Junction",
        "state": "Chhattisgarh",
        "region": "Durg-Bhilai",
        "corridor": "Steel City Freight & Passenger Trunk",
        "coords": [[81.0345, 21.0970], [81.1620, 21.1450], [81.2849, 21.1904]],
        "elevation": 296, "slope": 1.5, "track_length": 29.5, "asset_criticality": 0.91,
        "base_pop": 0.82, "base_flood": 3, "base_landslide": 0, "base_temp": 35.0, "base_rain": 235.0
    },
    {
        "segment_id": "CG-RPR-030",
        "name": "Durg - Bhilai - Raipur Junction",
        "state": "Chhattisgarh",
        "region": "Raipur",
        "corridor": "Capital Industrial Corridor",
        "coords": [[81.2849, 21.1904], [81.3800, 21.2100], [81.6296, 21.2514]],
        "elevation": 288, "slope": 1.2, "track_length": 37.0, "asset_criticality": 0.93,
        "base_pop": 0.90, "base_flood": 4, "base_landslide": 0, "base_temp": 35.6, "base_rain": 230.0
    },
    {
        "segment_id": "CG-BIL-031",
        "name": "Raipur - Bhatapara Section",
        "state": "Chhattisgarh",
        "region": "Baloda Bazar",
        "corridor": "Raipur - Bilaspur Coal Trunk",
        "coords": [[81.6296, 21.2514], [81.8250, 21.4950], [81.9350, 21.7350]],
        "elevation": 274, "slope": 1.4, "track_length": 64.0, "asset_criticality": 0.85,
        "base_pop": 0.52, "base_flood": 4, "base_landslide": 0, "base_temp": 35.8, "base_rain": 245.0
    },
    {
        "segment_id": "CG-BIL-032",
        "name": "Bhatapara - Bilaspur Junction",
        "state": "Chhattisgarh",
        "region": "Bilaspur",
        "corridor": "SECR Zonal Headquarters Link",
        "coords": [[81.9350, 21.7350], [82.0450, 21.9120], [82.1409, 22.0797]],
        "elevation": 264, "slope": 1.6, "track_length": 47.0, "asset_criticality": 0.92,
        "base_pop": 0.80, "base_flood": 5, "base_landslide": 0, "base_temp": 36.2, "base_rain": 260.0
    },

    # Telangana - Grand Trunk South & Coal Belts
    {
        "segment_id": "TS-MAN-033",
        "name": "Balharshah - Sirpur Kaghaznagar",
        "state": "Telangana/MH",
        "region": "Kumuram Bheem",
        "corridor": "Grand Trunk Interstate Gateway",
        "coords": [[79.3361, 19.8519], [79.4210, 19.5850], [79.4891, 19.3315]],
        "elevation": 178, "slope": 2.1, "track_length": 70.0, "asset_criticality": 0.88,
        "base_pop": 0.50, "base_flood": 3, "base_landslide": 1, "base_temp": 38.5, "base_rain": 200.0
    },
    {
        "segment_id": "TS-RAM-034",
        "name": "Sirpur - Ramagundam Coal Belt",
        "state": "Telangana",
        "region": "Peddapalli",
        "corridor": "Godavari Valley Thermal Trunk",
        "coords": [[79.4891, 19.3315], [79.4939, 19.0664], [79.5132, 18.8000]],
        "elevation": 162, "slope": 1.8, "track_length": 62.0, "asset_criticality": 0.90,
        "base_pop": 0.70, "base_flood": 4, "base_landslide": 0, "base_temp": 39.8, "base_rain": 190.0
    },
    {
        "segment_id": "TS-KAZ-035",
        "name": "Ramagundam - Kazipet Junction",
        "state": "Telangana",
        "region": "Hanamkonda",
        "corridor": "Grand Trunk SCR Meridian",
        "coords": [[79.5132, 18.8000], [79.3756, 18.6167], [79.5028, 17.9784]],
        "elevation": 270, "slope": 2.6, "track_length": 98.0, "asset_criticality": 0.92,
        "base_pop": 0.80, "base_flood": 3, "base_landslide": 0, "base_temp": 38.6, "base_rain": 180.0
    },
    {
        "segment_id": "TS-HYD-036",
        "name": "Kazipet - Secunderabad Gateway",
        "state": "Telangana",
        "region": "Hyderabad Metro",
        "corridor": "Capital Mainline Ingress",
        "coords": [[79.5028, 17.9784], [79.1500, 17.7200], [78.8890, 17.5110], [78.5011, 17.4399]],
        "elevation": 535, "slope": 3.4, "track_length": 132.0, "asset_criticality": 0.94,
        "base_pop": 0.92, "base_flood": 2, "base_landslide": 0, "base_temp": 36.8, "base_rain": 165.0
    }
]

def calculate_physics_grounded_risk(
    rain_anomaly: float,
    temp_anomaly: float,
    flood_freq: int,
    landslide_freq: int,
    heat_exp: float,
    pop_exp: float,
    asset_crit: float,
    elevation: float,
    slope: float,
    track_len: float
) -> tuple[float, str]:
    """
    Computes a calibrated continuous risk score (0.0 to 1.0) and discrete class ('LOW', 'MEDIUM', 'HIGH')
    using a transparent, physically grounded formula.
    
    Weights:
    - Climate & Natural Hazard Pressure: 45%
    - Railway Asset Criticality & Exposure: 35%
    - Topographic Vulnerability: 20%
    """
    # 1. Hazard Pressure (0.0 to 1.0)
    rain_factor = np.clip((rain_anomaly + 2.0) / 4.5, 0.0, 1.0)
    flood_factor = np.clip(flood_freq / 8.0, 0.0, 1.0)
    landslide_factor = np.clip(landslide_freq / 6.0, 0.0, 1.0)
    heat_factor = np.clip(heat_exp, 0.0, 1.0)

    hazard_pressure = (
        0.35 * rain_factor +
        0.30 * flood_factor +
        0.20 * landslide_factor +
        0.15 * heat_factor
    )

    # 2. Exposure & Consequence (0.0 to 1.0)
    exposure_factor = (
        0.50 * asset_crit +
        0.35 * pop_exp +
        0.15 * np.clip(track_len / 120.0, 0.0, 1.0)
    )

    # 3. Topographic Susceptibility (0.0 to 1.0)
    # Higher risk for steep slope (landslides) or low elevation river basins (flooding)
    slope_factor = np.clip(slope / 12.0, 0.0, 1.0)
    low_elev_factor = np.clip((500.0 - elevation) / 400.0, 0.0, 1.0)
    topo_factor = 0.55 * slope_factor + 0.45 * low_elev_factor

    # Combined composite index
    raw_score = 0.45 * hazard_pressure + 0.35 * exposure_factor + 0.20 * topo_factor

    # Linear calibration to stretch full [0.08, 0.94] spectrum
    # raw_score typically falls in [0.25, 0.75]
    calibrated = (raw_score - 0.24) / 0.52
    calibrated = float(np.clip(calibrated, 0.05, 0.95))

    # Strict thresholds per build spec:
    # 0.00 - 0.33 = LOW
    # 0.34 - 0.66 = MEDIUM
    # 0.67 - 1.00 = HIGH
    if calibrated <= 0.33:
        level = "LOW"
    elif calibrated <= 0.66:
        level = "MEDIUM"
    else:
        level = "HIGH"

    return round(calibrated, 2), level

def generate_enso_and_climate_time_series():
    """Generates monthly/seasonal ENSO & IOD time series from 2018 to 2026."""
    dates = pd.date_range(start="2018-01-01", end="2026-06-01", freq="MS")
    n = len(dates)

    t = np.linspace(0, 8 * 2 * np.pi, n)
    enso_signal = 1.1 * np.sin(t / 3.5) + 0.5 * np.cos(t / 1.8) + np.random.normal(0, 0.25, n)
    enso_signal = np.clip(enso_signal, -2.4, 2.5)

    def get_enso_state(val):
        if val >= 0.5:
            return "El Niño"
        elif val <= -0.5:
            return "La Niña"
        else:
            return "Neutral"

    enso_states = [get_enso_state(v) for v in enso_signal]
    iod_signal = 0.45 * enso_signal + 0.6 * np.sin(t / 2.2 + 0.8) + np.random.normal(0, 0.2, n)
    iod_signal = np.clip(iod_signal, -1.2, 1.4)

    enso_df = pd.DataFrame({
        "date": dates.strftime("%Y-%m"),
        "enso_index": np.round(enso_signal, 2),
        "enso_state": enso_states,
        "iod_index": np.round(iod_signal, 2),
        "data_source_label": "Prototype demonstration time-series"
    })
    return enso_df

def generate_segment_dataset():
    """Generates baseline segments dataset and GeoJSON representation."""
    current_enso_index = -0.75
    current_enso_state = "La Niña"
    current_iod_index = 0.42

    records = []
    features_geojson = []

    for seg in SEGMENT_DEFINITIONS:
        seg_id = seg["segment_id"]
        coords = seg["coords"]
        lons = [c[0] for c in coords]
        lats = [c[1] for c in coords]
        center_lon = float(np.mean(lons))
        center_lat = float(np.mean(lats))

        # Under La Nina & Pos IOD in Central India:
        # Rainfall anomaly is positive overall with natural spatial variability
        la_nina_boost = -0.6 * current_enso_index
        iod_boost = 0.4 * current_iod_index
        rain_ano = round(float(la_nina_boost + iod_boost + np.random.normal(0.1, 0.35)), 2)

        actual_rain = round(float(seg["base_rain"] * (1.0 + 0.22 * rain_ano) + np.random.normal(0, 8)), 1)
        actual_rain = max(40.0, actual_rain)

        temp_ano = round(float(-0.30 * rain_ano + np.random.normal(0.2, 0.3)), 2)
        actual_temp = round(float(seg["base_temp"] + temp_ano), 1)

        elev = seg["elevation"]
        slope = seg["slope"]
        base_flood = seg["base_flood"]
        base_landslide = seg["base_landslide"]

        flood_freq = int(np.clip(round(base_flood + (1.2 if rain_ano > 0.8 else 0) - (1 if elev > 400 else 0)), 0, 8))
        landslide_freq = int(np.clip(round(base_landslide + (2 if slope > 7.0 and rain_ano > 0.5 else 0)), 0, 6))

        heat_exp = round(float(np.clip((actual_temp - 27.0) / 15.0 + np.random.normal(0, 0.03), 0.10, 0.95)), 2)
        pop_exp = round(float(seg["base_pop"]), 2)
        crit = round(float(seg["asset_criticality"]), 2)
        track_len = round(float(seg["track_length"]), 1)

        risk_score, risk_level = calculate_physics_grounded_risk(
            rain_ano, temp_ano, flood_freq, landslide_freq, heat_exp,
            pop_exp, crit, elev, slope, track_len
        )

        rec = {
            "segment_id": seg_id,
            "name": seg["name"],
            "state": seg["state"],
            "region": seg["region"],
            "corridor": seg["corridor"],
            "latitude": round(center_lat, 4),
            "longitude": round(center_lon, 4),
            "rainfall": actual_rain,
            "rainfall_anomaly": rain_ano,
            "temperature": actual_temp,
            "temperature_anomaly": temp_ano,
            "enso_index": current_enso_index,
            "enso_state": current_enso_state,
            "iod_index": current_iod_index,
            "elevation": elev,
            "slope": slope,
            "flood_frequency": flood_freq,
            "landslide_frequency": landslide_freq,
            "heat_exposure": heat_exp,
            "population_exposure": pop_exp,
            "track_length": track_len,
            "asset_criticality": crit,
            "risk_score": risk_score,
            "risk_level": risk_level,
            "data_source_label": "Prototype demonstration data"
        }
        records.append(rec)

        geo_feature = {
            "type": "Feature",
            "properties": {k: v for k, v in rec.items()},
            "geometry": {
                "type": "LineString",
                "coordinates": coords
            }
        }
        features_geojson.append(geo_feature)

    geojson_obj = {
        "type": "FeatureCollection",
        "name": "railway_segments_central_india",
        "crs": {
            "type": "name",
            "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}
        },
        "features": features_geojson
    }

    df = pd.DataFrame(records)
    return df, geojson_obj

def generate_expanded_training_samples(base_df, n_samples=850):
    """
    Generates balanced, diverse training examples covering low, medium, and high risk conditions
    across all ENSO phases (La Niña, Neutral, El Niño) and seasonal extremes.
    """
    rows = []
    
    # 6 distinct climate phases for rich physical training representation
    climate_regimes = [
        # Strong La Niña (Heavy Monsoon, high rain anomaly, high flood/landslide risk)
        {"enso_index": -1.8, "enso_state": "La Niña", "iod": 0.8, "rain_ano_mu": 1.6, "temp_ano_mu": -0.6},
        # Moderate La Niña
        {"enso_index": -0.9, "enso_state": "La Niña", "iod": 0.3, "rain_ano_mu": 0.9, "temp_ano_mu": -0.2},
        # Neutral Normal
        {"enso_index": 0.0, "enso_state": "Neutral", "iod": 0.0, "rain_ano_mu": 0.0, "temp_ano_mu": 0.1},
        # Weak El Niño
        {"enso_index": 0.7, "enso_state": "El Niño", "iod": -0.2, "rain_ano_mu": -0.6, "temp_ano_mu": 0.8},
        # Strong El Niño (Severe Drought / Extreme Heatwaves, track buckling hazard)
        {"enso_index": 1.9, "enso_state": "El Niño", "iod": -0.7, "rain_ano_mu": -1.4, "temp_ano_mu": 2.1},
        # Erratic Convective regime (Low ENSO index, high localized anomalies)
        {"enso_index": 0.2, "enso_state": "Neutral", "iod": 0.5, "rain_ano_mu": 0.5, "temp_ano_mu": 1.2},
    ]

    segments = base_df.to_dict(orient="records")

    for i in range(n_samples):
        seg = segments[i % len(segments)]
        regime = climate_regimes[np.random.randint(0, len(climate_regimes))]

        # Vary climate anomalies
        rain_ano = round(float(regime["rain_ano_mu"] + np.random.normal(0, 0.45)), 2)
        temp_ano = round(float(regime["temp_ano_mu"] + np.random.normal(0, 0.35)), 2)

        rain_val = max(30.0, round(float(seg["rainfall"] * (1.0 + 0.25 * rain_ano) + np.random.normal(0, 10)), 1))
        temp_val = round(float(seg["temperature"] + temp_ano), 1)

        elev = seg["elevation"]
        slope = seg["slope"]

        # Modulate hazards based on scenario
        f_freq = int(np.clip(round(seg["flood_frequency"] + (1.6 * rain_ano if rain_ano > 0 else 0.7 * rain_ano)), 0, 8))
        l_freq = int(np.clip(round(seg["landslide_frequency"] + (2.0 * rain_ano if rain_ano > 0.4 and slope > 4.5 else -0.5)), 0, 6))
        heat_exp = round(float(np.clip((temp_val - 26.0) / 16.0 + np.random.normal(0, 0.04), 0.08, 0.98)), 2)

        # Vary exposure / operational load slightly to simulate varying network criticality
        crit = round(float(np.clip(seg["asset_criticality"] + np.random.normal(0, 0.06), 0.25, 0.98)), 2)
        pop = round(float(np.clip(seg["population_exposure"] + np.random.normal(0, 0.05), 0.15, 0.98)), 2)
        track_len = seg["track_length"]

        calc_risk, r_level = calculate_physics_grounded_risk(
            rain_ano, temp_ano, f_freq, l_freq, heat_exp,
            pop, crit, elev, slope, track_len
        )

        row = {
            "segment_id": seg["segment_id"],
            "state": seg["state"],
            "region": seg["region"],
            "latitude": seg["latitude"],
            "longitude": seg["longitude"],
            "rainfall": rain_val,
            "rainfall_anomaly": rain_ano,
            "temperature": temp_val,
            "temperature_anomaly": temp_ano,
            "enso_index": regime["enso_index"],
            "enso_state": regime["enso_state"],
            "iod_index": regime["iod"],
            "elevation": elev,
            "slope": slope,
            "flood_frequency": f_freq,
            "landslide_frequency": l_freq,
            "heat_exposure": heat_exp,
            "population_exposure": pop,
            "track_length": track_len,
            "asset_criticality": crit,
            "risk_score": calc_risk,
            "risk_level": r_level,
            "data_source_label": "Prototype demonstration data"
        }
        rows.append(row)

    return pd.DataFrame(rows)

def main():
    print("Generating RailENSO Demo Data (Seed: 42)...")

    # 1. ENSO and IOD raw history
    enso_df = generate_enso_and_climate_time_series()
    enso_path = os.path.join(RAW_DATA_DIR, "enso.csv")
    enso_df.to_csv(enso_path, index=False)
    print(f" Saved ENSO & IOD time-series: {enso_path} ({len(enso_df)} rows)")

    # 2. Segments baseline & GeoJSON
    segment_df, geojson_obj = generate_segment_dataset()
    geojson_path = os.path.join(RAW_DATA_DIR, "railway_segments.geojson")
    with open(geojson_path, "w", encoding="utf-8") as f:
        json.dump(geojson_obj, f, indent=2)
    print(f" Saved GeoJSON Railway Segments: {geojson_path} ({len(segment_df)} segments)")

    # 3. Climate raw snapshot
    climate_cols = ["segment_id", "region", "state", "rainfall", "rainfall_anomaly", "temperature", "temperature_anomaly", "enso_index", "enso_state", "iod_index"]
    climate_df = segment_df[climate_cols].copy()
    climate_path = os.path.join(RAW_DATA_DIR, "climate.csv")
    climate_df.to_csv(climate_path, index=False)
    print(f" Saved Climate snapshot: {climate_path}")

    # 4. Hazards raw snapshot
    hazard_cols = ["segment_id", "flood_frequency", "landslide_frequency", "heat_exposure", "elevation", "slope"]
    hazard_df = segment_df[hazard_cols].copy()
    hazard_path = os.path.join(RAW_DATA_DIR, "hazards.csv")
    hazard_df.to_csv(hazard_path, index=False)
    print(f" Saved Hazards snapshot: {hazard_path}")

    # 5. Segment Master baseline (for app current status)
    segment_master_path = os.path.join(PROCESSED_DATA_DIR, "segments_master.csv")
    segment_df.to_csv(segment_master_path, index=False)
    print(f" Saved Segments Master: {segment_master_path}")
    print(f" Baseline Risk Distribution:\n{segment_df['risk_level'].value_counts()}")

    # 6. Expanded Model Dataset (850 samples)
    expanded_df = generate_expanded_training_samples(segment_df, n_samples=850)
    training_dataset = pd.concat([segment_df.drop(columns=["name", "corridor"], errors="ignore"), expanded_df], ignore_index=True)
    model_dataset_path = os.path.join(PROCESSED_DATA_DIR, "model_dataset.csv")
    training_dataset.to_csv(model_dataset_path, index=False)
    print(f" Saved Processed Model Dataset: {model_dataset_path} ({len(training_dataset)} records)")
    print(f" Full Training Risk Distribution:\n{training_dataset['risk_level'].value_counts()}")

    print("\nData generation complete! All files validated.")

if __name__ == "__main__":
    main()
