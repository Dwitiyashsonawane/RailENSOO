"""
seed_coal_network.py
Idempotent data ingestion, coordinate validation, and seed pipeline for RailENSO Intelligence.
Preserves all existing ENSO/IOD and Central India 36-segment railway datasets while building
the relational coal supply-chain database with strict data provenance classifications.
"""

import json
import os
import sys
from datetime import datetime, timedelta
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from src.data_loader import load_enso_data, load_geojson, load_segments_master
from src.db.database import DatabaseManager, get_db, haversine_km, validate_india_coordinates
from src.predict import predict_batch

SEED_TIMESTAMP = "2026-12-10T09:00:00+05:30"
COLLECTION_DATE = "2026-12-10"
OBS_PERIOD = "2025-07 to 2026-12"

# Data classification hierarchy per Section 14
CLASS_VERIFIED_OFFICIAL = "1_VERIFIED_OFFICIAL"
CLASS_PUBLIC_HISTORICAL = "2_PUBLIC_HISTORICAL"
CLASS_DERIVED = "3_DERIVED_ANALYTICAL"
CLASS_SYNTHETIC_DEMO = "4_SYNTHETIC_DEMONSTRATION"
CLASS_SCENARIO = "5_SCENARIO_ASSUMPTION"


COAL_SUPPLIERS = [
    ("SUP-CIL-SECL", "South Eastern Coalfields Ltd", "SECL", "DOMESTIC_PSU", "Coal India Limited", "Chhattisgarh", 0.89),
    ("SUP-CIL-MCL", "Mahanadi Coalfields Ltd", "MCL", "DOMESTIC_PSU", "Coal India Limited", "Odisha", 0.90),
    ("SUP-CIL-NCL", "Northern Coalfields Ltd", "NCL", "DOMESTIC_PSU", "Coal India Limited", "Madhya Pradesh", 0.92),
    ("SUP-CIL-WCL", "Western Coalfields Ltd", "WCL", "DOMESTIC_PSU", "Coal India Limited", "Maharashtra", 0.84),
    ("SUP-CIL-BCCL", "Bharat Coking Coal Ltd", "BCCL", "DOMESTIC_PSU", "Coal India Limited", "Jharkhand", 0.85),
    ("SUP-CIL-CCL", "Central Coalfields Ltd", "CCL", "DOMESTIC_PSU", "Coal India Limited", "Jharkhand", 0.86),
    ("SUP-CIL-ECL", "Eastern Coalfields Ltd", "ECL", "DOMESTIC_PSU", "Coal India Limited", "West Bengal", 0.83),
    ("SUP-SCCL", "Singareni Collieries Company Ltd", "SCCL", "DOMESTIC_PSU", "Govt of Telangana / GoI", "Telangana", 0.88),
    ("SUP-IMP-WEST", "West Coast Thermal Coal Imports Consortium", "IMP-W", "IMPORT_TRADER", "Port Import Terminals", "Gujarat", 0.81),
    ("SUP-IMP-EAST", "East Coast Maritime Coal Logistics", "IMP-E", "IMPORT_TRADER", "Port Import Terminals", "Odisha", 0.82),
]

COAL_MINES = [
    # (mine_id, name, coalfield, state, district, operator, coal_type, grade, lat, lon, cap_mtpa, actual_mtpa, daily_dispatch_t, loading_pt, status)
    ("MINE-JHA-01", "Jharia Coal Belt Cluster", "Jharia", "Jharkhand", "Dhanbad", "BCCL (CIL)", "Coking & Thermal Washery", "W-III / G5", 23.7486, 86.4166, 36.5, 32.8, 89800, "Dhanbad / Katrasgarh Siding", "CANDIDATE"),
    ("MINE-BOK-02", "East Bokaro Mining Area", "Bokaro", "Jharkhand", "Bokaro", "CCL (CIL)", "Thermal & Medium Coking", "G6 / W-IV", 23.7830, 85.9460, 28.0, 24.9, 68200, "Gomia / Bermo Rail Siding", "CANDIDATE"),
    ("MINE-RAN-03", "Raniganj Coalfield Block", "Raniganj", "West Bengal", "Paschim Bardhaman", "ECL (CIL)", "Non-Coking Thermal", "G4 / G5", 23.6200, 87.1200, 31.0, 27.4, 75000, "Asansol / Andal Coal Yard", "CANDIDATE"),
    ("MINE-TAL-04", "Talcher Mega Coalfield (Lingaraj-Bhubaneswari)", "Talcher", "Odisha", "Angul", "MCL (CIL)", "Non-Coking Thermal", "G12 / G13", 20.9500, 85.2167, 118.0, 108.5, 297000, "Talcher / Lingaraj MGR & Siding", "VERIFIED_ACTIVE"),
    ("MINE-IBV-05", "Ib Valley Coalfield (Lakhanpur-Belpahar)", "Ib Valley", "Odisha", "Jharsuguda", "MCL (CIL)", "Non-Coking Thermal", "G11 / G13", 21.7500, 83.9000, 86.0, 79.2, 217000, "Brajrajnagar / Sardega Siding", "VERIFIED_ACTIVE"),
    ("MINE-KOR-06", "Korba Gevra-Dipka-Kusmunda Cluster", "Korba", "Chhattisgarh", "Korba", "SECL (CIL)", "Non-Coking Thermal", "G11", 22.3595, 82.7501, 142.0, 131.4, 360000, "Gevra Road / Kusmunda Siding", "VERIFIED_ACTIVE"),
    ("MINE-SIN-07", "Singrauli Jayant-Nigahi-Amlohri Block", "Singrauli", "Madhya Pradesh", "Singrauli", "NCL (CIL)", "Non-Coking Thermal", "G10 / G11", 24.1992, 82.6754, 130.0, 122.6, 336000, "Singrauli / Shaktinagar MGR", "VERIFIED_ACTIVE"),
    ("MINE-WAR-08", "Wardha Valley (Chandrapur-Ballarpur-Wani)", "Wardha Valley", "Maharashtra", "Chandrapur", "WCL (CIL)", "Non-Coking Thermal", "G9 / G10", 19.9703, 79.2961, 44.0, 39.5, 108200, "Chandrapur / Majri / Tadali Siding", "VERIFIED_ACTIVE"),
    ("MINE-GOD-09", "Godavari Valley (Ramagundam-Kothagudem)", "Godavari Valley", "Telangana", "Peddapalli", "SCCL", "Non-Coking Thermal", "G9 / G11", 18.7550, 79.4740, 68.0, 62.4, 171000, "Ramagundam / Manuguru Siding", "VERIFIED_ACTIVE"),
]

PORTS = [
    # (port_id, name, state, coast, port_type, operator, lat, lon, cap_mtpa, import_mtpa, daily_disp_t, origins, congestion)
    ("PORT-PAR-01", "Paradip Port Coal Terminal", "Odisha", "East Coast", "Major Coastal & Import Terminal", "Paradip Port Authority", 20.2644, 86.6708, 45.0, 29.4, 80500, ["Indonesia", "South Africa", "Australia"], 0.34),
    ("PORT-DHA-02", "Dhamra Port Bulk Coal Terminal", "Odisha", "East Coast", "Deep-Draft Import/Coastal Port", "Adani Dhamra Port", 20.7936, 86.9606, 26.0, 19.8, 54200, ["Indonesia", "Australia", "Russia"], 0.25),
    ("PORT-GAN-03", "Gangavaram Port Coal Terminal", "Andhra Pradesh", "East Coast", "Deep-Water Import Port", "Adani Gangavaram Port", 17.6243, 83.2377, 28.0, 21.2, 58000, ["Australia", "South Africa", "Indonesia"], 0.28),
    ("PORT-VIZ-04", "Visakhapatnam Port Coal Berth", "Andhra Pradesh", "East Coast", "Major Import & Coastal Port", "Visakhapatnam Port Authority", 17.6868, 83.2797, 22.0, 14.5, 39700, ["Indonesia", "Australia", "USA"], 0.39),
    ("PORT-KRI-05", "Krishnapatnam Port Coal Terminal", "Andhra Pradesh", "East Coast", "Dedicated Thermal Import Port", "Adani Krishnapatnam Port", 14.2500, 80.1250, 32.0, 24.6, 67400, ["Indonesia", "South Africa"], 0.22),
    ("PORT-MUN-06", "Mundra West Basin Coal Terminal", "Gujarat", "West Coast", "Mega Import Coal Port", "Adani Ports Mundra", 22.7417, 69.7083, 48.0, 36.2, 99100, ["Indonesia", "South Africa", "Australia"], 0.27),
    ("PORT-KAN-07", "Deendayal (Kandla) Coal Terminal", "Gujarat", "West Coast", "Major Bulk Import Port", "Deendayal Port Authority", 23.0056, 70.2194, 24.0, 17.6, 48200, ["Indonesia", "South Africa", "Mozambique"], 0.42),
    ("PORT-HAZ-08", "Hazira Bulk Coal Terminal", "Gujarat", "West Coast", "Industrial & Power Import Port", "Adani Hazira Port", 21.0870, 72.6420, 18.0, 13.1, 35900, ["Indonesia", "South Africa"], 0.29),
]

POWER_PLANTS = [
    # (plant_id, name, operator, state, region, plant_type, lat, lon, mw, daily_cons_t, mode, stock_days_init)
    ("PLT-VIN-01", "NTPC Vindhyachal Super Thermal", "NTPC Ltd", "Madhya Pradesh", "Singrauli", "Pithead Super Thermal", 24.0933, 82.6761, 4760, 66500, "Pithead MGR Rail", 16.4),
    ("PLT-KOR-02", "NTPC Korba Super Thermal", "NTPC Ltd", "Chhattisgarh", "Korba", "Pithead Super Thermal", 22.3853, 82.6817, 2600, 37800, "Pithead MGR Rail", 14.2),
    ("PLT-SIP-03", "NTPC Sipat Super Thermal", "NTPC Ltd", "Chhattisgarh", "Bilaspur", "Supercritical Thermal", 22.1389, 82.2889, 2980, 41200, "MGR + SECR Rail", 11.8),
    ("PLT-RAM-04", "NTPC Ramagundam Thermal", "NTPC Ltd", "Telangana", "Peddapalli", "Pithead Super Thermal", 18.7558, 79.4556, 2600, 36400, "MGR + SCR Rail", 9.6),
    ("PLT-TAL-05", "NTPC Talcher Kaniha STPS", "NTPC Ltd", "Odisha", "Angul", "Pithead Super Thermal", 21.0942, 85.1097, 3000, 44500, "Pithead MGR Rail", 15.1),
    ("PLT-CHA-06", "Chandrapur Super Thermal (CSTPS)", "MAHAGENCO", "Maharashtra", "Chandrapur", "Pithead + Rail Thermal", 20.0044, 79.3133, 2920, 42100, "Rail + Conveyor", 6.2),
    ("PLT-KRD-07", "Koradi Thermal Power Station", "MAHAGENCO", "Maharashtra", "Nagpur", "Load-Centre Thermal", 21.2469, 79.0975, 2400, 33600, "Domestic Rail", 4.1),
    ("PLT-MOU-08", "NTPC Mouda Super Thermal", "NTPC Ltd", "Maharashtra", "Nagpur", "Load-Centre Supercritical", 21.1794, 79.4236, 2320, 31900, "Domestic Rail", 7.4),
    ("PLT-SAT-09", "Satpura Thermal Power Station", "MPPGCL", "Madhya Pradesh", "Betul (Sarni)", "Ghat-Corridor Thermal", 22.1044, 78.1722, 1330, 19800, "Domestic Rail", 2.7),
    ("PLT-LAR-10", "NTPC Lara Super Thermal", "NTPC Ltd", "Chhattisgarh", "Raigarh", "Supercritical Thermal", 21.7417, 83.4833, 1600, 22400, "Rail + MGR", 12.6),
    ("PLT-SOL-11", "NTPC Solapur Super Thermal", "NTPC Ltd", "Maharashtra", "Solapur", "Non-Pithead Supercritical", 17.5653, 75.8758, 1320, 18900, "Long-Haul Rail + Imported Blend", 3.8),
    ("PLT-MUN-12", "Mundra Coastal Ultra Mega TPS", "Adani / Tata CGPL", "Gujarat", "Kutch", "Coastal Imported-Coal", 22.8231, 69.5536, 4620, 52400, "Port Conveyor + Rail", 8.5),
    ("PLT-KRP-13", "Damodaram Sanjeevaiah (Krishnapatnam) TPS", "APPDCL", "Andhra Pradesh", "Nellore", "Coastal Imported + Domestic Blend", 14.3256, 80.1194, 2400, 29600, "Port Conveyor + ECoR Rail", 4.6),
    ("PLT-DAD-14", "NTPC Dadri Thermal Power Station", "NTPC Ltd", "Uttar Pradesh", "Gautam Buddha Nagar", "Northern Load-Centre", 28.5997, 77.6061, 1820, 25800, "Long-Haul Domestic Rail", 2.4),
]

RAILWAY_STATIONS = [
    ("STN-NGP", "NGP", "Nagpur Junction", "Maharashtra", "CR", "Junction Hub", 21.1458, 79.0882, 28),
    ("STN-BPQ", "BPQ", "Balharshah Junction", "Maharashtra", "CR", "Interchange", 19.8519, 79.3361, 24),
    ("STN-WR", "WR", "Wardha Junction", "Maharashtra", "CR", "Junction Hub", 20.7453, 78.6022, 22),
    ("STN-ET", "ET", "Itarsi Junction", "Madhya Pradesh", "WCR", "Interchange", 22.6139, 77.7554, 26),
    ("STN-BSP", "BSP", "Bilaspur Junction", "Chhattisgarh", "SECR", "Junction Hub", 22.0797, 82.1409, 34),
    ("STN-G", "G", "Gondia Junction", "Maharashtra", "SECR", "Interchange", 21.4602, 80.1961, 22),
    ("STN-KZJ", "KZJ", "Kazipet Junction", "Telangana", "SCR", "Junction Hub", 17.9784, 79.5028, 24),
    ("STN-RDM", "RDM", "Ramagundam Coal Siding", "Telangana", "SCR", "Loading Siding", 18.7550, 79.4740, 18),
    ("STN-JSG", "JSG", "Jharsuguda Junction", "Odisha", "SECR", "Loading Siding", 21.8554, 84.0062, 30),
    ("STN-KRBA", "KRBA", "Korba Gevra Road Siding", "Chhattisgarh", "SECR", "Loading Siding", 22.3595, 82.7000, 38),
    ("STN-SGRL", "SGRL", "Singrauli Coal Railhead", "Madhya Pradesh", "ECR", "Loading Siding", 24.1992, 82.6500, 32),
    ("STN-ANGL", "ANGL", "Angul / Talcher Road", "Odisha", "ECoR", "Loading Siding", 20.8400, 85.1000, 36),
    ("STN-PRDP", "PRDP", "Paradip Port Railhead", "Odisha", "ECoR", "Port Railhead", 20.2850, 86.6450, 20),
    ("STN-MDRA", "MDRA", "Mundra Port Rail Terminal", "Gujarat", "WR", "Port Railhead", 22.7650, 69.7150, 22),
]

LOGISTICS_HUBS = [
    ("HUB-BSP-01", "Bilaspur SECR Coal Marshalling Yard", "Railway Marshalling & Stockyard", "Chhattisgarh", 22.0797, 82.1650, 850000, 612000, "Howrah - Mumbai Trunk / Korba Feeder"),
    ("HUB-NGP-02", "Nagpur Ajni-Butibori Coal Logistics Hub", "Inland Rail-Road Transshipment Hub", "Maharashtra", 21.0350, 79.0450, 420000, 285000, "Nagpur - Wardha / Nagpur - Itarsi"),
    ("HUB-JSG-03", "Jharsuguda Ib Valley Washery & Siding", "Coal Washery & Siding Hub", "Odisha", 21.8400, 83.9600, 680000, 510000, "Ib Valley - Bilaspur / East Coast"),
    ("HUB-PAR-04", "Paradip Mechanized Coal Handling Yard", "Port Coal Stockyard", "Odisha", 20.2750, 86.6550, 1200000, 890000, "Paradip - Talcher - Central Rail"),
    ("HUB-MUN-05", "Mundra West Coast Imported Coal Yard", "Port Coal Stockyard", "Gujarat", 22.7550, 69.6950, 1500000, 1080000, "Mundra - Western Freight Corridor"),
]


def _build_route_specs() -> List[Dict[str, Any]]:
    """
    Defines explicit, realistic coal transportation routes connecting origins to plants.
    Links routes to existing Central India railway_segments where applicable.
    """
    return [
        {
            "route_id": "RTE-SIN-VIN-MGR",
            "route_name": "Singrauli NCL -> NTPC Vindhyachal MGR Corridor",
            "corridor_code": "NCL-MGR-01",
            "origin_type": "MINE", "origin_id": "MINE-SIN-07",
            "destination_type": "PLANT", "destination_id": "PLT-VIN-01",
            "transport_mode": "MGR_RAIL", "coal_source_type": "DOMESTIC",
            "waypoints": [[82.6754, 24.1992], [82.6810, 24.1450], [82.6761, 24.0933]],
            "transit_hours": 1.8, "avg_delay_hours": 0.4, "on_time_pct": 96.5,
            "daily_volume_tonnes": 64000, "max_capacity_tonnes": 78000, "cost_per_tonne_inr": 145,
            "alt_count": 2, "verified": 1, "segment_ids": [],
            "classification": CLASS_VERIFIED_OFFICIAL,
            "source": "NCL / NTPC Dedicated MGR Network Reference",
        },
        {
            "route_id": "RTE-KOR-KOR-MGR",
            "route_name": "Korba Gevra -> NTPC Korba MGR Corridor",
            "corridor_code": "SECL-MGR-02",
            "origin_type": "MINE", "origin_id": "MINE-KOR-06",
            "destination_type": "PLANT", "destination_id": "PLT-KOR-02",
            "transport_mode": "MGR_RAIL", "coal_source_type": "DOMESTIC",
            "waypoints": [[82.7501, 22.3595], [82.7150, 22.3710], [82.6817, 22.3853]],
            "transit_hours": 1.5, "avg_delay_hours": 0.5, "on_time_pct": 95.0,
            "daily_volume_tonnes": 36500, "max_capacity_tonnes": 46000, "cost_per_tonne_inr": 130,
            "alt_count": 2, "verified": 1, "segment_ids": [],
            "classification": CLASS_VERIFIED_OFFICIAL,
            "source": "SECL Korba / NTPC MGR Reference",
        },
        {
            "route_id": "RTE-KOR-SIP-RAIL",
            "route_name": "Korba SECL -> Bilaspur -> NTPC Sipat Rail Trunk",
            "corridor_code": "SECR-KOR-BSP",
            "origin_type": "MINE", "origin_id": "MINE-KOR-06",
            "destination_type": "PLANT", "destination_id": "PLT-SIP-03",
            "transport_mode": "RAIL", "coal_source_type": "DOMESTIC",
            "waypoints": [[82.7501, 22.3595], [82.4800, 22.2200], [82.2889, 22.1389]],
            "transit_hours": 6.5, "avg_delay_hours": 1.8, "on_time_pct": 88.2,
            "daily_volume_tonnes": 38500, "max_capacity_tonnes": 48000, "cost_per_tonne_inr": 280,
            "alt_count": 2, "verified": 1, "segment_ids": ["CG-BIL-032"],
            "classification": CLASS_PUBLIC_HISTORICAL,
            "source": "SECR Bilaspur Division Coal Freight Reference",
        },
        {
            "route_id": "RTE-TAL-TAL-MGR",
            "route_name": "Talcher MCL -> NTPC Talcher Kaniha MGR",
            "corridor_code": "MCL-MGR-03",
            "origin_type": "MINE", "origin_id": "MINE-TAL-04",
            "destination_type": "PLANT", "destination_id": "PLT-TAL-05",
            "transport_mode": "MGR_RAIL", "coal_source_type": "DOMESTIC",
            "waypoints": [[85.2167, 20.9500], [85.1620, 21.0210], [85.1097, 21.0942]],
            "transit_hours": 2.2, "avg_delay_hours": 0.6, "on_time_pct": 94.4,
            "daily_volume_tonnes": 43000, "max_capacity_tonnes": 54000, "cost_per_tonne_inr": 160,
            "alt_count": 2, "verified": 1, "segment_ids": [],
            "classification": CLASS_VERIFIED_OFFICIAL,
            "source": "MCL Talcher / NTPC Kaniha MGR Reference",
        },
        {
            "route_id": "RTE-IBV-LAR-RAIL",
            "route_name": "Ib Valley (Jharsuguda) -> NTPC Lara Rail Link",
            "corridor_code": "SECR-IBV-LAR",
            "origin_type": "MINE", "origin_id": "MINE-IBV-05",
            "destination_type": "PLANT", "destination_id": "PLT-LAR-10",
            "transport_mode": "RAIL", "coal_source_type": "DOMESTIC",
            "waypoints": [[83.9000, 21.7500], [83.6900, 21.7450], [83.4833, 21.7417]],
            "transit_hours": 5.2, "avg_delay_hours": 1.4, "on_time_pct": 89.5,
            "daily_volume_tonnes": 21500, "max_capacity_tonnes": 30000, "cost_per_tonne_inr": 265,
            "alt_count": 2, "verified": 1, "segment_ids": [],
            "classification": CLASS_PUBLIC_HISTORICAL,
            "source": "SECR Jharsuguda-Raigarh Coal Corridor",
        },
        {
            "route_id": "RTE-KOR-MOU-RAIL",
            "route_name": "Korba -> Bilaspur -> Gondia -> NTPC Mouda Trunk",
            "corridor_code": "SECR-CG-NAG",
            "origin_type": "MINE", "origin_id": "MINE-KOR-06",
            "destination_type": "PLANT", "destination_id": "PLT-MOU-08",
            "transport_mode": "RAIL", "coal_source_type": "DOMESTIC",
            "waypoints": [[82.7501, 22.3595], [82.1409, 22.0797], [81.6296, 21.2514], [80.1961, 21.4602], [79.4236, 21.1794]],
            "transit_hours": 19.5, "avg_delay_hours": 4.8, "on_time_pct": 79.0,
            "daily_volume_tonnes": 24000, "max_capacity_tonnes": 32000, "cost_per_tonne_inr": 790,
            "alt_count": 2, "verified": 1, "segment_ids": ["CG-BIL-032", "CG-BIL-031", "CG-RPR-030", "CG-DUR-029", "CG-RAJ-028", "CG-GON-027", "MH-GON-009", "MH-BHA-008"],
            "classification": CLASS_SYNTHETIC_DEMO,
            "source": "RailENSO Howrah-Mumbai Eastbound Coal Corridor (Illustrative Allocation)",
        },
        {
            "route_id": "RTE-IBV-KRD-RAIL",
            "route_name": "Ib Valley -> Bilaspur -> Gondia -> Koradi TPS Trunk",
            "corridor_code": "SECR-IBV-NGP",
            "origin_type": "MINE", "origin_id": "MINE-IBV-05",
            "destination_type": "PLANT", "destination_id": "PLT-KRD-07",
            "transport_mode": "RAIL", "coal_source_type": "DOMESTIC",
            "waypoints": [[83.9000, 21.7500], [82.1409, 22.0797], [81.2849, 21.1904], [80.1961, 21.4602], [79.0975, 21.2469]],
            "transit_hours": 24.0, "avg_delay_hours": 6.4, "on_time_pct": 73.5,
            "daily_volume_tonnes": 22000, "max_capacity_tonnes": 28000, "cost_per_tonne_inr": 940,
            "alt_count": 1, "verified": 0, "segment_ids": ["CG-BIL-032", "CG-BIL-031", "CG-RPR-030", "CG-DUR-029", "CG-GON-027", "MH-BHA-008"],
            "classification": CLASS_SYNTHETIC_DEMO,
            "source": "RailENSO Illustrative Supply Network (SECR Trunk)",
        },
        {
            "route_id": "RTE-WAR-CHA-RAIL",
            "route_name": "Wardha Valley WCL -> Chandrapur STPS Rail & Conveyor",
            "corridor_code": "WCL-CHA-01",
            "origin_type": "MINE", "origin_id": "MINE-WAR-08",
            "destination_type": "PLANT", "destination_id": "PLT-CHA-06",
            "transport_mode": "RAIL", "coal_source_type": "DOMESTIC",
            "waypoints": [[79.2961, 19.9703], [79.3050, 19.9850], [79.3133, 20.0044]],
            "transit_hours": 2.5, "avg_delay_hours": 0.9, "on_time_pct": 91.2,
            "daily_volume_tonnes": 32000, "max_capacity_tonnes": 42000, "cost_per_tonne_inr": 195,
            "alt_count": 2, "verified": 1, "segment_ids": ["MH-CHA-013", "MH-CHA-014"],
            "classification": CLASS_PUBLIC_HISTORICAL,
            "source": "WCL Chandrapur Area / MAHAGENCO Linkage Reference",
        },
        {
            "route_id": "RTE-WAR-KRD-RAIL",
            "route_name": "Wardha Valley -> Warora -> Wardha -> Koradi Rail Link",
            "corridor_code": "CR-GT-NORTH",
            "origin_type": "MINE", "origin_id": "MINE-WAR-08",
            "destination_type": "PLANT", "destination_id": "PLT-KRD-07",
            "transport_mode": "RAIL", "coal_source_type": "DOMESTIC",
            "waypoints": [[79.2961, 19.9703], [79.0050, 20.2310], [78.6631, 20.7208], [79.0882, 21.1458], [79.0975, 21.2469]],
            "transit_hours": 9.8, "avg_delay_hours": 3.2, "on_time_pct": 81.0,
            "daily_volume_tonnes": 10500, "max_capacity_tonnes": 15000, "cost_per_tonne_inr": 420,
            "alt_count": 2, "verified": 0, "segment_ids": ["MH-CHA-013", "MH-CHA-012", "MH-CHA-011", "MH-NAG-001"],
            "classification": CLASS_SYNTHETIC_DEMO,
            "source": "RailENSO Illustrative WCL-Nagpur Rail Feed",
        },
        {
            "route_id": "RTE-WAR-SAT-GHAT",
            "route_name": "Wardha Valley -> Nagpur -> Satpura Ghat -> Sarni TPS",
            "corridor_code": "CR-SATPURA-GHAT",
            "origin_type": "MINE", "origin_id": "MINE-WAR-08",
            "destination_type": "PLANT", "destination_id": "PLT-SAT-09",
            "transport_mode": "RAIL", "coal_source_type": "DOMESTIC",
            "waypoints": [[79.2961, 19.9703], [79.0882, 21.1458], [78.5280, 21.5350], [77.9022, 21.9014], [78.1722, 22.1044]],
            "transit_hours": 16.5, "avg_delay_hours": 6.8, "on_time_pct": 68.4,
            "daily_volume_tonnes": 13500, "max_capacity_tonnes": 16500, "cost_per_tonne_inr": 640,
            "alt_count": 1, "verified": 0, "segment_ids": ["MH-CHA-012", "MH-NAG-001", "MP-NAG-015", "MP-BET-016", "MP-BET-017", "MP-BET-018", "MP-HOS-019"],
            "classification": CLASS_SYNTHETIC_DEMO,
            "source": "RailENSO Central India Ghat Corridor (Illustrative)",
        },
        {
            "route_id": "RTE-SIN-SAT-RAIL",
            "route_name": "Singrauli -> Jabalpur -> Itarsi -> Satpura Sarni Rail",
            "corridor_code": "WCR-JAB-ET",
            "origin_type": "MINE", "origin_id": "MINE-SIN-07",
            "destination_type": "PLANT", "destination_id": "PLT-SAT-09",
            "transport_mode": "RAIL", "coal_source_type": "DOMESTIC",
            "waypoints": [[82.6754, 24.1992], [79.9864, 23.1815], [77.7554, 22.6139], [78.1722, 22.1044]],
            "transit_hours": 22.0, "avg_delay_hours": 5.1, "on_time_pct": 76.5,
            "daily_volume_tonnes": 6100, "max_capacity_tonnes": 12000, "cost_per_tonne_inr": 890,
            "alt_count": 1, "verified": 0, "segment_ids": ["MP-JAB-026", "MP-JAB-025", "MP-JAB-024", "MP-HOS-020"],
            "classification": CLASS_SYNTHETIC_DEMO,
            "source": "RailENSO Illustrative Narmada-Satpura Rail Corridor",
        },
        {
            "route_id": "RTE-GOD-RAM-MGR",
            "route_name": "Godavari SCCL -> NTPC Ramagundam Pithead MGR",
            "corridor_code": "SCCL-MGR-04",
            "origin_type": "MINE", "origin_id": "MINE-GOD-09",
            "destination_type": "PLANT", "destination_id": "PLT-RAM-04",
            "transport_mode": "MGR_RAIL", "coal_source_type": "DOMESTIC",
            "waypoints": [[79.4740, 18.7550], [79.4640, 18.7554], [79.4556, 18.7558]],
            "transit_hours": 1.2, "avg_delay_hours": 0.4, "on_time_pct": 95.8,
            "daily_volume_tonnes": 32500, "max_capacity_tonnes": 42000, "cost_per_tonne_inr": 125,
            "alt_count": 2, "verified": 1, "segment_ids": ["TS-RAM-034"],
            "classification": CLASS_VERIFIED_OFFICIAL,
            "source": "SCCL / NTPC Ramagundam MGR Reference",
        },
        {
            "route_id": "RTE-GOD-SOL-RAIL",
            "route_name": "Godavari SCCL -> Kazipet -> Secunderabad -> Solapur STPS",
            "corridor_code": "SCR-GOD-SOL",
            "origin_type": "MINE", "origin_id": "MINE-GOD-09",
            "destination_type": "PLANT", "destination_id": "PLT-SOL-11",
            "transport_mode": "RAIL", "coal_source_type": "DOMESTIC",
            "waypoints": [[79.4740, 18.7550], [79.5028, 17.9784], [78.5011, 17.4399], [75.8758, 17.5653]],
            "transit_hours": 24.5, "avg_delay_hours": 6.2, "on_time_pct": 74.0,
            "daily_volume_tonnes": 13200, "max_capacity_tonnes": 18000, "cost_per_tonne_inr": 1020,
            "alt_count": 1, "verified": 0, "segment_ids": ["TS-RAM-034", "TS-KAZ-035", "TS-HYD-036"],
            "classification": CLASS_SYNTHETIC_DEMO,
            "source": "RailENSO SCR Meridian Coal Freight (Illustrative)",
        },
        {
            "route_id": "RTE-GOD-CHA-RAIL",
            "route_name": "Godavari Valley -> Sirpur -> Balharshah -> Chandrapur STPS",
            "corridor_code": "SCR-CR-LINK",
            "origin_type": "MINE", "origin_id": "MINE-GOD-09",
            "destination_type": "PLANT", "destination_id": "PLT-CHA-06",
            "transport_mode": "RAIL", "coal_source_type": "DOMESTIC",
            "waypoints": [[79.4740, 18.7550], [79.4891, 19.3315], [79.3361, 19.8519], [79.3133, 20.0044]],
            "transit_hours": 7.5, "avg_delay_hours": 2.1, "on_time_pct": 85.4,
            "daily_volume_tonnes": 8800, "max_capacity_tonnes": 14000, "cost_per_tonne_inr": 380,
            "alt_count": 2, "verified": 0, "segment_ids": ["TS-RAM-034", "TS-MAN-033", "MH-CHA-014"],
            "classification": CLASS_SYNTHETIC_DEMO,
            "source": "RailENSO Grand Trunk South Coal Link (Illustrative)",
        },
        {
            "route_id": "RTE-JHA-DAD-RAIL",
            "route_name": "Jharia BCCL -> Grand Chord -> NTPC Dadri Long-Haul",
            "corridor_code": "ECR-NCR-GC",
            "origin_type": "MINE", "origin_id": "MINE-JHA-01",
            "destination_type": "PLANT", "destination_id": "PLT-DAD-14",
            "transport_mode": "RAIL", "coal_source_type": "DOMESTIC",
            "waypoints": [[86.4166, 23.7486], [83.0000, 25.3176], [80.3319, 26.4499], [77.6061, 28.5997]],
            "transit_hours": 38.0, "avg_delay_hours": 9.4, "on_time_pct": 66.0,
            "daily_volume_tonnes": 16200, "max_capacity_tonnes": 21000, "cost_per_tonne_inr": 1580,
            "alt_count": 1, "verified": 0, "segment_ids": [],
            "classification": CLASS_SYNTHETIC_DEMO,
            "source": "RailENSO Northern Long-Haul Coal Corridor (Illustrative)",
        },
        {
            "route_id": "RTE-BOK-DAD-RAIL",
            "route_name": "Bokaro CCL -> Mughalsarai -> NTPC Dadri Rail Corridor",
            "corridor_code": "ECR-DFC-NORTH",
            "origin_type": "MINE", "origin_id": "MINE-BOK-02",
            "destination_type": "PLANT", "destination_id": "PLT-DAD-14",
            "transport_mode": "RAIL", "coal_source_type": "DOMESTIC",
            "waypoints": [[85.9460, 23.7830], [83.1200, 25.2800], [81.8463, 25.4358], [77.6061, 28.5997]],
            "transit_hours": 35.5, "avg_delay_hours": 7.8, "on_time_pct": 71.2,
            "daily_volume_tonnes": 8400, "max_capacity_tonnes": 14000, "cost_per_tonne_inr": 1490,
            "alt_count": 2, "verified": 0, "segment_ids": [],
            "classification": CLASS_SYNTHETIC_DEMO,
            "source": "RailENSO Illustrative CCL-Northern Corridor",
        },
        {
            "route_id": "RTE-MUN-MUN-CONV",
            "route_name": "Mundra Import Terminal -> Mundra Coastal TPS Conveyor/Rail",
            "corridor_code": "GUJ-MUN-01",
            "origin_type": "PORT", "origin_id": "PORT-MUN-06",
            "destination_type": "PLANT", "destination_id": "PLT-MUN-12",
            "transport_mode": "MULTIMODAL_RAIL_SEA", "coal_source_type": "IMPORTED",
            "waypoints": [[69.7083, 22.7417], [69.6400, 22.7800], [69.5536, 22.8231]],
            "transit_hours": 2.4, "avg_delay_hours": 1.1, "on_time_pct": 91.5,
            "daily_volume_tonnes": 48500, "max_capacity_tonnes": 62000, "cost_per_tonne_inr": 210,
            "alt_count": 2, "verified": 1, "segment_ids": [],
            "classification": CLASS_PUBLIC_HISTORICAL,
            "source": "Mundra Port Dedicated Thermal Import Link",
        },
        {
            "route_id": "RTE-HAZ-SOL-RAIL",
            "route_name": "Hazira Port -> Surat -> Pune -> NTPC Solapur Import Blend",
            "corridor_code": "WR-CR-IMP",
            "origin_type": "PORT", "origin_id": "PORT-HAZ-08",
            "destination_type": "PLANT", "destination_id": "PLT-SOL-11",
            "transport_mode": "RAIL", "coal_source_type": "IMPORTED",
            "waypoints": [[72.6420, 21.0870], [72.8311, 21.1702], [73.8567, 18.5204], [75.8758, 17.5653]],
            "transit_hours": 21.0, "avg_delay_hours": 4.9, "on_time_pct": 78.2,
            "daily_volume_tonnes": 5200, "max_capacity_tonnes": 10000, "cost_per_tonne_inr": 1120,
            "alt_count": 2, "verified": 0, "segment_ids": [],
            "classification": CLASS_SYNTHETIC_DEMO,
            "source": "RailENSO Illustrative Import Blending Route",
        },
        {
            "route_id": "RTE-KRI-KRP-CONV",
            "route_name": "Krishnapatnam Port -> Damodaram Sanjeevaiah TPS Link",
            "corridor_code": "AP-KRI-01",
            "origin_type": "PORT", "origin_id": "PORT-KRI-05",
            "destination_type": "PLANT", "destination_id": "PLT-KRP-13",
            "transport_mode": "MULTIMODAL_RAIL_SEA", "coal_source_type": "IMPORTED",
            "waypoints": [[80.1250, 14.2500], [80.1220, 14.2890], [80.1194, 14.3256]],
            "transit_hours": 2.0, "avg_delay_hours": 1.3, "on_time_pct": 89.0,
            "daily_volume_tonnes": 19500, "max_capacity_tonnes": 28000, "cost_per_tonne_inr": 190,
            "alt_count": 2, "verified": 1, "segment_ids": [],
            "classification": CLASS_PUBLIC_HISTORICAL,
            "source": "Krishnapatnam Coastal Thermal Port Link",
        },
        {
            "route_id": "RTE-PAR-MOU-RAIL",
            "route_name": "Paradip Port -> Bilaspur -> Gondia -> Mouda Import Blend",
            "corridor_code": "ECoR-SECR-IMP",
            "origin_type": "PORT", "origin_id": "PORT-PAR-01",
            "destination_type": "PLANT", "destination_id": "PLT-MOU-08",
            "transport_mode": "RAIL", "coal_source_type": "IMPORTED",
            "waypoints": [[86.6708, 20.2644], [85.2167, 20.9500], [82.1409, 22.0797], [80.1961, 21.4602], [79.4236, 21.1794]],
            "transit_hours": 29.0, "avg_delay_hours": 5.8, "on_time_pct": 76.0,
            "daily_volume_tonnes": 6900, "max_capacity_tonnes": 12000, "cost_per_tonne_inr": 1240,
            "alt_count": 2, "verified": 0, "segment_ids": ["CG-BIL-032", "CG-RPR-030", "CG-GON-027", "MH-BHA-008"],
            "classification": CLASS_SYNTHETIC_DEMO,
            "source": "RailENSO Illustrative East-Coast Import Blending Link",
        },
        {
            "route_id": "RTE-TAL-KRP-SEA-RAIL",
            "route_name": "Talcher -> Paradip Port (Rail) -> Krishnapatnam (Coastal Sea)",
            "corridor_code": "RSL-SEA-01",
            "origin_type": "MINE", "origin_id": "MINE-TAL-04",
            "destination_type": "PLANT", "destination_id": "PLT-KRP-13",
            "transport_mode": "MULTIMODAL_RAIL_SEA", "coal_source_type": "DOMESTIC",
            "waypoints": [[85.2167, 20.9500], [86.6708, 20.2644], [83.2797, 17.6868], [80.1250, 14.2500], [80.1194, 14.3256]],
            "transit_hours": 78.0, "avg_delay_hours": 11.5, "on_time_pct": 72.0,
            "daily_volume_tonnes": 9200, "max_capacity_tonnes": 16000, "cost_per_tonne_inr": 1410,
            "alt_count": 2, "verified": 1, "segment_ids": [],
            "classification": CLASS_PUBLIC_HISTORICAL,
            "source": "Rail-Sea-Rail Coastal Coal Movement Reference (Paradip-Krishnapatnam)",
        },
        {
            "route_id": "RTE-WAR-CHA-ROAD",
            "route_name": "Wardha Valley Colliery Sidings -> Chandrapur STPS Road Corridor",
            "corridor_code": "MH-ROAD-CHA",
            "origin_type": "MINE", "origin_id": "MINE-WAR-08",
            "destination_type": "PLANT", "destination_id": "PLT-CHA-06",
            "transport_mode": "ROAD", "coal_source_type": "DOMESTIC",
            "waypoints": [[79.2961, 19.9703], [79.3050, 19.9920], [79.3133, 20.0044]],
            "transit_hours": 1.6, "avg_delay_hours": 0.7, "on_time_pct": 89.0,
            "daily_volume_tonnes": 3800, "max_capacity_tonnes": 6500, "cost_per_tonne_inr": 310,
            "alt_count": 2, "verified": 0, "segment_ids": [],
            "classification": CLASS_SYNTHETIC_DEMO,
            "source": "RailENSO Illustrative Pithead Road Haulage",
        },
    ]


def _classify_inventory_status(days: float, crit: float = 3.0, high: float = 5.0, mod: float = 10.0) -> str:
    if days < crit:
        return "CRITICAL"
    if days < high:
        return "HIGH_RISK"
    if days < mod:
        return "MODERATE"
    return "HEALTHY"


def seed_all(db: DatabaseManager | None = None, force: bool = False) -> Dict[str, Any]:
    """Runs migrations and seeds the full coal supply-chain database idempotently."""
    np.random.seed(42)
    db = db or get_db()
    applied_migrations = db.run_migrations()

    existing_mines = db.query_one("SELECT COUNT(*) AS c FROM coal_mines")
    if existing_mines and existing_mines["c"] > 0 and not force:
        return {"status": "already_seeded", "migrations_applied": applied_migrations}

    with db.connect() as conn:
        if force:
            for tbl in [
                "route_risk_scores", "scenario_results", "disruption_events",
                "climate_observations", "climate_indicators", "plant_consumption",
                "coal_inventory", "coal_dispatches", "supply_relationships",
                "route_segments", "transport_routes", "railway_segments",
                "logistics_hubs", "railway_stations", "power_plants",
                "ports", "coal_mines", "coal_suppliers", "risk_config",
            ]:
                conn.execute(f"DELETE FROM {tbl}")

        # 0. Configurable Risk Weights & Thresholds
        default_configs = [
            ("weight_climate", "0.20", "Weight of climate exposure dimension in composite risk"),
            ("weight_transport", "0.20", "Weight of transportation delay/disruption dimension"),
            ("weight_inventory", "0.25", "Weight of plant inventory vulnerability dimension"),
            ("weight_supplier", "0.15", "Weight of supplier concentration dependency"),
            ("weight_demand", "0.10", "Weight of plant demand pressure dimension"),
            ("weight_alt_route", "0.10", "Weight of alternative route unavailability"),
            ("threshold_critical_days", "3.0", "Plant inventory critical threshold in days"),
            ("threshold_high_days", "5.0", "Plant inventory high-risk threshold in days"),
            ("threshold_moderate_days", "10.0", "Plant inventory moderate threshold in days"),
            ("risk_band_moderate", "25", "Composite risk score threshold for Moderate (25-49)"),
            ("risk_band_high", "50", "Composite risk score threshold for High (50-74)"),
            ("risk_band_critical", "75", "Composite risk score threshold for Critical (75-100)"),
        ]
        conn.executemany(
            "INSERT OR REPLACE INTO risk_config (config_key, config_value, description) VALUES (?, ?, ?)",
            default_configs,
        )

        # 1. Suppliers
        conn.executemany(
            """INSERT OR REPLACE INTO coal_suppliers
            (supplier_id, name, short_code, supplier_type, parent_organization, headquarters_state, reliability_index, source, data_classification, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [
                (sid, name, code, stype, parent, hq, rel, "Public PSU / Port Operator Registry", CLASS_VERIFIED_OFFICIAL, SEED_TIMESTAMP)
                for sid, name, code, stype, parent, hq, rel in COAL_SUPPLIERS
            ],
        )

        # 2. Coal Mines (validated India coordinates)
        mine_rows = []
        for m in COAL_MINES:
            lat, lon = validate_india_coordinates(m[8], m[9])
            mine_rows.append((
                m[0], m[1], m[2], m[3], m[4], m[5], m[6], m[7], lat, lon,
                m[10], m[11], m[12], m[13], m[14],
                "Ministry of Coal / Coal India Public Coalfield Coordinates",
                COLLECTION_DATE, OBS_PERIOD, "MTPA / tonnes per day",
                CLASS_PUBLIC_HISTORICAL, "ACTIVE", SEED_TIMESTAMP,
            ))
        conn.executemany(
            """INSERT OR REPLACE INTO coal_mines
            (mine_id, name, coalfield, state, district, operator, coal_type, grade, latitude, longitude,
             production_capacity_mtpa, actual_production_mtpa, daily_dispatch_tonnes, rail_loading_point, supplier_status,
             source, collection_date, observation_period, units, data_classification, data_status, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            mine_rows,
        )

        # 3. Ports
        port_rows = []
        for p in PORTS:
            lat, lon = validate_india_coordinates(p[6], p[7])
            port_rows.append((
                p[0], p[1], p[2], p[3], p[4], p[5], lat, lon,
                p[8], p[9], p[10], json.dumps(p[11]), p[12], 1,
                "Indian Ports Association / Public Port Profiles",
                COLLECTION_DATE, OBS_PERIOD, "MTPA / tonnes per day",
                CLASS_PUBLIC_HISTORICAL, "ACTIVE", SEED_TIMESTAMP,
            ))
        conn.executemany(
            """INSERT OR REPLACE INTO ports
            (port_id, name, state, coast, port_type, operator, latitude, longitude,
             handling_capacity_mtpa, import_volume_mtpa, daily_dispatch_tonnes, import_origins, congestion_index, rail_connected,
             source, collection_date, observation_period, units, data_classification, data_status, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            port_rows,
        )

        # 4. Power Plants
        plant_rows = []
        for pl in POWER_PLANTS:
            lat, lon = validate_india_coordinates(pl[6], pl[7])
            plant_rows.append((
                pl[0], pl[1], pl[2], pl[3], pl[4], pl[5], lat, lon,
                pl[8], pl[9], 15.0, 3.0, 5.0, 10.0, pl[10],
                "CEA Installed Thermal Station Registry (Operational Inventory Illustrative)",
                COLLECTION_DATE, OBS_PERIOD, "MW / tonnes per day",
                CLASS_PUBLIC_HISTORICAL, "ACTIVE", SEED_TIMESTAMP,
            ))
        conn.executemany(
            """INSERT OR REPLACE INTO power_plants
            (plant_id, name, operator, state, region, plant_type, latitude, longitude,
             installed_capacity_mw, daily_consumption_tonnes, normative_stock_days,
             critical_threshold_days, high_risk_threshold_days, moderate_threshold_days, primary_coal_mode,
             source, collection_date, observation_period, units, data_classification, data_status, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            plant_rows,
        )

        # 5. Railway Stations & Logistics Hubs
        stn_rows = []
        for s in RAILWAY_STATIONS:
            lat, lon = validate_india_coordinates(s[6], s[7])
            stn_rows.append((
                s[0], s[1], s[2], s[3], s[4], s[5], lat, lon, s[8],
                "Indian Railways Zonal Freight Junction Registry",
                COLLECTION_DATE, OBS_PERIOD, "rakes/day", CLASS_PUBLIC_HISTORICAL, "ACTIVE", SEED_TIMESTAMP,
            ))
        conn.executemany(
            """INSERT OR REPLACE INTO railway_stations
            (station_id, station_code, name, state, zone, station_role, latitude, longitude, rakes_per_day_capacity,
             source, collection_date, observation_period, units, data_classification, data_status, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            stn_rows,
        )

        hub_rows = []
        for h in LOGISTICS_HUBS:
            lat, lon = validate_india_coordinates(h[4], h[5])
            hub_rows.append((
                h[0], h[1], h[2], h[3], lat, lon, h[6], h[7], h[8],
                "RailENSO Logistics Hub Registry (Stock Illustrative)",
                COLLECTION_DATE, OBS_PERIOD, "tonnes", CLASS_SYNTHETIC_DEMO, "ACTIVE", SEED_TIMESTAMP,
            ))
        conn.executemany(
            """INSERT OR REPLACE INTO logistics_hubs
            (hub_id, name, hub_type, state, latitude, longitude, storage_capacity_tonnes, current_inventory_tonnes, connected_corridor,
             source, collection_date, observation_period, units, data_classification, data_status, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            hub_rows,
        )

        # 6. Existing 36 Railway Segments (synchronized with XGBoost model)
        segments_df = load_segments_master()
        try:
            segments_df = predict_batch(segments_df)
            segments_df["risk_score"] = segments_df["pred_risk_score"]
            segments_df["risk_level"] = segments_df["pred_risk_level"]
        except Exception:
            pass
        geojson_obj = load_geojson()
        geom_by_id = {
            f["properties"]["segment_id"]: json.dumps(f["geometry"])
            for f in geojson_obj.get("features", [])
        }
        seg_rows = []
        seg_lookup: Dict[str, Dict[str, Any]] = {}
        for _, r in segments_df.iterrows():
            sid = r["segment_id"]
            lat, lon = validate_india_coordinates(r["latitude"], r["longitude"])
            seg_lookup[sid] = dict(r)
            seg_rows.append((
                sid, r["name"], r["state"], r.get("region", ""), r.get("corridor", ""),
                lat, lon, geom_by_id.get(sid, json.dumps({"type": "Point", "coordinates": [lon, lat]})),
                float(r["rainfall"]), float(r["rainfall_anomaly"]),
                float(r["temperature"]), float(r["temperature_anomaly"]),
                float(r["enso_index"]), str(r["enso_state"]), float(r["iod_index"]),
                float(r["elevation"]), float(r["slope"]),
                int(r["flood_frequency"]), int(r["landslide_frequency"]),
                float(r["heat_exposure"]), float(r["population_exposure"]),
                float(r["track_length"]), float(r["asset_criticality"]),
                float(r["risk_score"]), str(r["risk_level"]),
                CLASS_SYNTHETIC_DEMO, "RailENSO Central India Pilot GeoJSON + XGBoost Risk Model", SEED_TIMESTAMP,
            ))
        conn.executemany(
            """INSERT OR REPLACE INTO railway_segments
            (segment_id, name, state, region, corridor, latitude, longitude, geometry_geojson,
             rainfall, rainfall_anomaly, temperature, temperature_anomaly, enso_index, enso_state, iod_index,
             elevation, slope, flood_frequency, landslide_frequency, heat_exposure, population_exposure,
             track_length, asset_criticality, risk_score, risk_level, data_classification, source, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            seg_rows,
        )

        # 7. Transport Routes & Route Segments
        route_specs = _build_route_specs()
        route_rows = []
        route_seg_rows = []
        for spec in route_specs:
            wps = spec["waypoints"]
            total_dist = 0.0
            for idx in range(len(wps) - 1):
                lon1, lat1 = wps[idx]
                lon2, lat2 = wps[idx + 1]
                validate_india_coordinates(lat1, lon1)
                validate_india_coordinates(lat2, lon2)
                seg_dist = max(4.0, round(haversine_km(lat1, lon1, lat2, lon2) * 1.16, 1))  # rail/road winding factor
                total_dist += seg_dist
                linked_seg_id = spec["segment_ids"][idx] if idx < len(spec["segment_ids"]) else None
                seg_mode = "SEA" if (spec["transport_mode"] == "MULTIMODAL_RAIL_SEA" and idx >= 1 and idx < len(wps) - 2) else (
                    "ROAD" if spec["transport_mode"] == "ROAD" else "RAIL"
                )
                seg_hours = round(spec["transit_hours"] * (seg_dist / max(total_dist, 1.0)), 2)
                clim_zone = seg_lookup[linked_seg_id]["region"] if linked_seg_id and linked_seg_id in seg_lookup else "India Freight Corridor"
                route_seg_rows.append((
                    spec["route_id"], idx + 1, linked_seg_id,
                    f"{spec['route_name']} — Leg {idx + 1}",
                    seg_mode, seg_dist, seg_hours, lat1, lon1, lat2, lon2, clim_zone,
                ))

            geojson_line = json.dumps({"type": "LineString", "coordinates": wps})
            route_rows.append((
                spec["route_id"], spec["route_name"], spec["corridor_code"],
                spec["origin_type"], spec["origin_id"],
                spec["destination_type"], spec["destination_id"],
                spec["transport_mode"], spec["coal_source_type"],
                round(total_dist, 1), spec["transit_hours"], spec["avg_delay_hours"], spec["on_time_pct"],
                spec["daily_volume_tonnes"], spec["max_capacity_tonnes"], spec["cost_per_tonne_inr"],
                spec["alt_count"], spec["verified"], geojson_line,
                spec["source"], COLLECTION_DATE, OBS_PERIOD, "km / hours / tonnes per day",
                spec["classification"], "ACTIVE", SEED_TIMESTAMP,
            ))

        conn.executemany(
            """INSERT OR REPLACE INTO transport_routes
            (route_id, route_name, corridor_code, origin_type, origin_id, destination_type, destination_id,
             transport_mode, coal_source_type, distance_km, estimated_transit_hours, avg_delay_hours, on_time_pct,
             daily_volume_tonnes, max_capacity_tonnes, cost_per_tonne_inr, alternative_routes_count,
             is_verified_corridor, geometry_geojson, source, collection_date, observation_period, units,
             data_classification, data_status, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            route_rows,
        )
        conn.executemany(
            """INSERT INTO route_segments
            (route_id, sequence_order, segment_id, segment_name, mode, distance_km, transit_hours,
             start_lat, start_lon, end_lat, end_lon, climate_exposure_zone)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            route_seg_rows,
        )

        # 8. Supply Relationships (mapped directly from transport_routes & plant totals)
        origin_to_supplier = {
            "MINE-JHA-01": "SUP-CIL-BCCL",
            "MINE-BOK-02": "SUP-CIL-CCL",
            "MINE-RAN-03": "SUP-CIL-ECL",
            "MINE-TAL-04": "SUP-CIL-MCL",
            "MINE-IBV-05": "SUP-CIL-MCL",
            "MINE-KOR-06": "SUP-CIL-SECL",
            "MINE-SIN-07": "SUP-CIL-NCL",
            "MINE-WAR-08": "SUP-CIL-WCL",
            "MINE-GOD-09": "SUP-SCCL",
            "PORT-MUN-06": "SUP-IMP-WEST",
            "PORT-HAZ-08": "SUP-IMP-WEST",
            "PORT-KRI-05": "SUP-IMP-EAST",
            "PORT-PAR-01": "SUP-IMP-EAST",
        }
        # Compute total daily volume per plant to derive accurate supply share %
        plant_totals: Dict[str, float] = {}
        for spec in route_specs:
            pid = spec["destination_id"]
            plant_totals[pid] = plant_totals.get(pid, 0.0) + spec["daily_volume_tonnes"]

        rel_rows = []
        for i, spec in enumerate(route_specs, 1):
            pid = spec["destination_id"]
            total_in = max(plant_totals.get(pid, 1.0), 1.0)
            share_pct = round(spec["daily_volume_tonnes"] / total_in * 100.0, 1)
            tier = "PRIMARY" if share_pct >= 50.0 else ("SECONDARY" if share_pct >= 20.0 else "BACKUP")
            rel_status = "VERIFIED_PUBLIC" if spec["verified"] == 1 else "ILLUSTRATIVE"
            rel_rows.append((
                f"REL-{i:03d}",
                origin_to_supplier.get(spec["origin_id"], "SUP-CIL-SECL"),
                spec["origin_type"], spec["origin_id"], pid, spec["route_id"],
                round(spec["daily_volume_tonnes"] * 1.06, 0),
                spec["daily_volume_tonnes"],
                share_pct,
                rel_status,
                tier,
                spec["source"], COLLECTION_DATE, OBS_PERIOD, "tonnes/day & %",
                spec["classification"], SEED_TIMESTAMP,
            ))
        conn.executemany(
            """INSERT OR REPLACE INTO supply_relationships
            (relationship_id, supplier_id, origin_type, origin_id, plant_id, route_id,
             contracted_daily_tonnes, actual_avg_daily_tonnes, supply_share_pct,
             relationship_status, priority_tier, source, collection_date, observation_period,
             units, data_classification, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            rel_rows,
        )

        # 9. Climate Indicators (preserve all 102 rows from data/raw/enso.csv + 6M forecast)
        enso_df = load_enso_data()
        clim_ind_rows = []
        for _, er in enso_df.iterrows():
            oni = float(er["enso_index"])
            iod = float(er["iod_index"])
            soi = round(float(-oni * 7.5 + np.random.normal(0, 1.4)), 2)
            clim_ind_rows.append((
                str(er["date"]), oni, soi, iod, str(er["enso_state"]),
                "HISTORICAL", None, None,
                "RailENSO Historical ENSO/IOD Time-Series (enso.csv)",
                CLASS_SYNTHETIC_DEMO, SEED_TIMESTAMP,
            ))
        # Append 1-6 month seasonal forecast horizon (2026-07 to 2026-12)
        forecast_months = [
            ("2026-07", -0.82, 6.4, 0.46, "La Niña", -1.15, -0.45),
            ("2026-08", -0.88, 7.1, 0.51, "La Niña", -1.25, -0.50),
            ("2026-09", -0.85, 6.8, 0.48, "La Niña", -1.30, -0.42),
            ("2026-10", -0.78, 6.0, 0.42, "La Niña", -1.28, -0.32),
            ("2026-11", -0.72, 5.5, 0.36, "La Niña", -1.24, -0.22),
            ("2026-12", -0.65, 4.9, 0.29, "La Niña", -1.20, -0.10),
        ]
        for fm in forecast_months:
            clim_ind_rows.append((
                fm[0], fm[1], fm[2], fm[3], fm[4], "FORECAST_1_6M", fm[5], fm[6],
                "RailENSO Seasonal Teleconnection Horizon Forecast (1-6M)",
                CLASS_SCENARIO, SEED_TIMESTAMP,
            ))
        conn.executemany(
            """INSERT OR REPLACE INTO climate_indicators
            (period_month, oni_enso_index, soi_index, iod_dmi_index, enso_phase,
             horizon_type, confidence_low, confidence_high, source, data_classification, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            clim_ind_rows,
        )

        # 10. Climate Observations across key coal-producing / corridor states
        regional_clim = [
            ("Korba-Bilaspur Basin", "Chhattisgarh", "2026-12", 22.15, 82.45, 252.0, 0.98, 35.1, 0.15, 0.68, 0.48, 0.05),
            ("Nagpur-Wardha-Chandrapur", "Maharashtra", "2026-12", 20.65, 79.12, 224.0, 0.92, 35.8, 0.22, 0.64, 0.58, 0.04),
            ("Satpura Ghat-Itarsi", "Madhya Pradesh", "2026-12", 22.25, 77.82, 286.0, 1.08, 30.8, -0.05, 0.74, 0.26, 0.02),
            ("Singrauli-Son Basin", "Madhya Pradesh", "2026-12", 24.15, 82.68, 212.0, 0.64, 32.9, 0.12, 0.48, 0.45, 0.02),
            ("Talcher-Paradip Coast", "Odisha", "2026-12", 20.60, 85.95, 294.0, 1.15, 32.4, 0.18, 0.72, 0.35, 0.62),
            ("Godavari-Ramagundam", "Telangana", "2026-12", 18.85, 79.48, 198.0, 0.54, 38.4, 0.38, 0.46, 0.76, 0.04),
            ("Kutch-Mundra Coast", "Gujarat", "2026-12", 22.78, 69.65, 118.0, 0.22, 35.2, 0.30, 0.24, 0.52, 0.38),
            ("Nellore-Krishnapatnam Coast", "Andhra Pradesh", "2026-12", 14.28, 80.12, 268.0, 1.04, 33.1, 0.25, 0.58, 0.42, 0.68),
            ("Dhanbad-Bokaro Belt", "Jharkhand", "2026-12", 23.76, 86.18, 228.0, 0.78, 33.6, 0.10, 0.55, 0.44, 0.08),
        ]
        conn.executemany(
            """INSERT INTO climate_observations
            (region_name, state, period_month, latitude, longitude, rainfall_mm, rainfall_anomaly_sigma,
             temperature_c, temperature_anomaly_c, flood_exposure_idx, heatwave_exposure_idx, cyclone_port_exposure_idx,
             source, data_classification, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [
                (*rc, "RailENSO Regional Climate Exposure Synthesis", CLASS_SYNTHETIC_DEMO, SEED_TIMESTAMP)
                for rc in regional_clim
            ],
        )

        # 11. Monthly Coal Dispatches (18 months: 2025-07 to 2026-12)
        months_18 = pd.date_range("2025-07-01", "2026-12-01", freq="MS").strftime("%Y-%m").tolist()
        dispatch_rows = []
        for spec in route_specs:
            base_m_vol = spec["daily_volume_tonnes"] * 30.0
            for m_idx, pm in enumerate(months_18):
                # Monsoon (Jul-Sep) introduces realistic dispatch dip & higher delays
                mon_num = int(pm.split("-")[1])
                seasonal_factor = 0.88 if mon_num in (7, 8, 9) else (1.06 if mon_num in (3, 4, 5, 11, 12) else 1.0)
                noise = float(np.random.normal(1.0, 0.035))
                dispatched = round(base_m_vol * seasonal_factor * noise, 0)
                planned = round(base_m_vol * (1.03 if mon_num in (3, 4, 5) else 1.0), 0)
                rakes = max(1, int(round(dispatched / 3850.0)))  # ~3,850 tonnes per BOXN coal rake
                delay_h = round(max(0.2, spec["avg_delay_hours"] * (1.35 if mon_num in (7, 8, 9) else 0.92) + np.random.normal(0, 0.3)), 2)
                dispatch_rows.append((
                    spec["origin_type"], spec["origin_id"], spec["route_id"], pm,
                    dispatched, planned, rakes, delay_h,
                    "RailENSO Monthly Dispatch History (Illustrative)", CLASS_SYNTHETIC_DEMO, SEED_TIMESTAMP,
                ))
        conn.executemany(
            """INSERT INTO coal_dispatches
            (origin_type, origin_id, route_id, period_month, dispatched_tonnes, planned_tonnes,
             rakes_loaded, avg_delay_hours, source, data_classification, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            dispatch_rows,
        )

        # 12. Plant Inventory & Consumption (90 daily records ending 2026-12-10)
        end_dt = datetime(2026, 12, 10)
        days_90 = [(end_dt - timedelta(days=d)).strftime("%Y-%m-%d") for d in range(89, -1, -1)]
        inv_rows = []
        cons_rows = []
        for pl in POWER_PLANTS:
            pid = pl[0]
            daily_cons = float(pl[9])
            target_latest_days = float(pl[11])
            latest_stock = daily_cons * target_latest_days
            incoming_base = plant_totals.get(pid, daily_cons)

            # Back-project 90 days consistently with slight realistic drift
            stock_series = [latest_stock]
            for d_idx in range(89):
                cons_d = daily_cons * float(np.random.normal(1.0, 0.04))
                inc_d = incoming_base * float(np.random.normal(1.0, 0.07))
                prev_s = max(daily_cons * 1.2, stock_series[-1] + cons_d - inc_d)
                stock_series.append(prev_s)
            stock_series.reverse()

            for idx, d_str in enumerate(days_90):
                is_last = 1 if idx == len(days_90) - 1 else 0
                st_t = round(latest_stock if is_last else stock_series[idx], 0)
                cons_t = round(daily_cons if is_last else daily_cons * float(np.random.normal(1.0, 0.045)), 0)
                inc_t = round(incoming_base if is_last else incoming_base * float(np.random.normal(1.0, 0.08)), 0)
                cov_days = round(st_t / max(daily_cons, 1.0), 2)
                inv_stat = _classify_inventory_status(cov_days)
                plf = round(float(np.clip(78.0 + np.random.normal(0, 5.5), 55.0, 94.0)), 1)

                inv_rows.append((
                    pid, d_str, st_t, inc_t, cov_days, inv_stat, is_last,
                    "RailENSO Plant Coal Stock Time-Series (Illustrative)", CLASS_SYNTHETIC_DEMO, SEED_TIMESTAMP,
                ))
                cons_rows.append((
                    pid, d_str, "DAILY", cons_t, round(daily_cons * 1.04, 0), plf,
                    "RailENSO Plant Consumption Time-Series (Illustrative)", CLASS_SYNTHETIC_DEMO, SEED_TIMESTAMP,
                ))

        conn.executemany(
            """INSERT INTO coal_inventory
            (plant_id, observation_date, stock_tonnes, incoming_tonnes, coverage_days, inventory_status,
             is_latest, source, data_classification, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            inv_rows,
        )
        conn.executemany(
            """INSERT INTO plant_consumption
            (plant_id, period_date, granularity, coal_consumed_tonnes, expected_requirement_tonnes, plf_pct,
             source, data_classification, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            cons_rows,
        )

        # 13. Disruption Events
        events = [
            (
                "EVT-2026-01", "Satpura Ghat Gradient Speed Restriction & Monsoon Runoff",
                "MONSOON_INUNDATION", "CRITICAL", "RTE-WAR-SAT-GHAT", "MP-HOS-019", None, None,
                "2026-12-06", 5.0, 35.0, "ACTIVE",
                "Heavy moisture flux & steep 12.8° Ghat cutting requires 30 km/h speed restriction on Betul-Maramjhiri corridor, impacting Satpura TPS inbound rakes.",
                "RailENSO Climate-Corridor Advisory", CLASS_SYNTHETIC_DEMO, SEED_TIMESTAMP,
            ),
            (
                "EVT-2026-02", "SECR Bilaspur-Gondia Freight Congestion & Rake Turnaround Lag",
                "RAKE_SHORTAGE", "HIGH", "RTE-IBV-KRD-RAIL", "CG-GON-027", None, None,
                "2026-12-04", 4.0, 22.0, "ACTIVE",
                "High freight density along SECR Eastbound trunk causing 6.4h average rake delay for Koradi TPS coal dispatches.",
                "RailENSO Freight Operations Advisory", CLASS_SYNTHETIC_DEMO, SEED_TIMESTAMP,
            ),
            (
                "EVT-2026-03", "Grand Chord Winter Fog & Yard Interchange Bottleneck",
                "TRACK_MAINTENANCE", "HIGH", "RTE-JHA-DAD-RAIL", None, None, "MINE-JHA-01",
                "2026-12-08", 6.0, 28.0, "ACTIVE",
                "Visibility restrictions and long-haul pathing delays on Jharia-Dadri corridor reducing daily rake receipts at Dadri.",
                "RailENSO Northern Corridor Advisory", CLASS_SYNTHETIC_DEMO, SEED_TIMESTAMP,
            ),
            (
                "EVT-2026-04", "Bay of Bengal Swell & Paradip Berth Turnaround Advisory",
                "CYCLONE_WARNING", "MODERATE", "RTE-PAR-MOU-RAIL", None, "PORT-PAR-01", None,
                "2026-12-07", 3.0, 18.0, "ADVISORY",
                "Elevated coastal swell and berth congestion (0.34 index) extending vessel discharge cycles at Paradip coal berth.",
                "RailENSO Port Weather Advisory", CLASS_SYNTHETIC_DEMO, SEED_TIMESTAMP,
            ),
        ]
        conn.executemany(
            """INSERT OR REPLACE INTO disruption_events
            (event_id, title, event_type, severity, affected_route_id, affected_segment_id,
             affected_port_id, affected_mine_id, start_date, expected_duration_days,
             capacity_reduction_pct, status, description, source, data_classification, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            events,
        )

    return {
        "status": "seeded",
        "migrations_applied": applied_migrations,
        "counts": db.status()["table_counts"],
    }


if __name__ == "__main__":
    summary = seed_all(force=True)
    print(json.dumps(summary, indent=2))
