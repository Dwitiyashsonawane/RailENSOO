"""
geospatial_service.py
Builds interactive geospatial map payloads and drill-down inspection panels
for the RailENSO Coal Supply Chain Map.
"""

import json
from typing import Any, Dict, List, Optional

from src.db.database import DatabaseManager, get_db
from src.services.risk_engine import recompute_all_route_risks


def get_supply_chain_map_data(
    state: Optional[str] = None,
    mine_id: Optional[str] = None,
    port_id: Optional[str] = None,
    plant_id: Optional[str] = None,
    transport_mode: Optional[str] = None,
    coal_source_type: Optional[str] = None,
    risk_category: Optional[str] = None,
    climate_risk: Optional[str] = None,
    db: Optional[DatabaseManager] = None,
) -> Dict[str, Any]:
    db = db or get_db()
    chk = db.query_one("SELECT COUNT(*) AS c FROM route_risk_scores WHERE is_latest = 1")
    if not chk or chk["c"] == 0:
        recompute_all_route_risks(db)

    mines = db.query_all("SELECT * FROM coal_mines")
    ports = db.query_all("SELECT * FROM ports")
    plants = db.query_all(
        """
        SELECT pp.*, ci.stock_tonnes, ci.incoming_tonnes, ci.coverage_days, ci.inventory_status
        FROM power_plants pp
        JOIN coal_inventory ci ON ci.plant_id = pp.plant_id AND ci.is_latest = 1
        """
    )
    hubs = db.query_all("SELECT * FROM logistics_hubs")
    stations = db.query_all("SELECT * FROM railway_stations")
    railway_segments = db.query_all("SELECT * FROM railway_segments")
    routes = db.query_all(
        """
        SELECT tr.*,
               COALESCE(cm.name, pt.name) AS origin_name,
               pp.name AS destination_name,
               pp.state AS destination_state,
               rrs.composite_score, rrs.risk_category, rrs.climate_risk, rrs.transport_risk,
               rrs.inventory_risk, rrs.supplier_dependency_risk, rrs.explanation_summary,
               rrs.mitigation_recommendation
        FROM transport_routes tr
        LEFT JOIN coal_mines cm ON tr.origin_type = 'MINE' AND cm.mine_id = tr.origin_id
        LEFT JOIN ports pt ON tr.origin_type = 'PORT' AND pt.port_id = tr.origin_id
        LEFT JOIN power_plants pp ON tr.destination_id = pp.plant_id
        LEFT JOIN route_risk_scores rrs ON rrs.route_id = tr.route_id AND rrs.is_latest = 1
        """
    )
    rels = db.query_all("SELECT * FROM supply_relationships")
    route_segs = db.query_all("SELECT * FROM route_segments ORDER BY route_id, sequence_order")

    # Apply dynamic filters to routes first, then propagate to connected facilities
    filtered_routes = []
    for r in routes:
        if transport_mode and transport_mode != "ALL" and r["transport_mode"] != transport_mode:
            continue
        if coal_source_type and coal_source_type != "ALL" and r["coal_source_type"] != coal_source_type:
            continue
        if mine_id and mine_id != "ALL" and not (r["origin_type"] == "MINE" and r["origin_id"] == mine_id):
            continue
        if port_id and port_id != "ALL" and not (r["origin_type"] == "PORT" and r["origin_id"] == port_id):
            continue
        if plant_id and plant_id != "ALL" and r["destination_id"] != plant_id:
            continue
        if risk_category and risk_category != "ALL" and r.get("risk_category") != risk_category:
            continue
        if climate_risk and climate_risk != "ALL":
            cr = float(r.get("climate_risk") or 0.0)
            if climate_risk == "HIGH" and cr < 55.0:
                continue
            if climate_risk == "MODERATE" and not (30.0 <= cr < 55.0):
                continue
            if climate_risk == "LOW" and cr >= 30.0:
                continue
        if state and state != "ALL":
            origin_match = False
            for m in mines:
                if m["mine_id"] == r["origin_id"] and state in m["state"]:
                    origin_match = True
            for p in ports:
                if p["port_id"] == r["origin_id"] and state in p["state"]:
                    origin_match = True
            dest_match = state in (r.get("destination_state") or "")
            if not (origin_match or dest_match):
                continue

        r_copy = dict(r)
        r_copy["geometry"] = json.loads(r_copy.pop("geometry_geojson"))
        r_copy["segments"] = [s for s in route_segs if s["route_id"] == r["route_id"]]
        filtered_routes.append(r_copy)

    # Filter facilities consistently
    active_origin_ids = {r["origin_id"] for r in filtered_routes}
    active_plant_ids = {r["destination_id"] for r in filtered_routes}
    has_route_filter = any([
        mine_id and mine_id != "ALL",
        port_id and port_id != "ALL",
        plant_id and plant_id != "ALL",
        transport_mode and transport_mode != "ALL",
        coal_source_type and coal_source_type != "ALL",
        risk_category and risk_category != "ALL",
        climate_risk and climate_risk != "ALL",
    ])

    def _keep_entity(eid: str, ent_state: str, connected_ids: set) -> bool:
        if state and state != "ALL" and state not in ent_state:
            if eid not in connected_ids:
                return False
        if has_route_filter and eid not in connected_ids:
            return False
        return True

    filtered_mines = []
    for m in mines:
        if mine_id and mine_id != "ALL" and m["mine_id"] != mine_id:
            continue
        if _keep_entity(m["mine_id"], m["state"], active_origin_ids):
            m_copy = dict(m)
            m_copy["connected_routes"] = [r["route_id"] for r in routes if r["origin_id"] == m["mine_id"]]
            m_copy["connected_plants"] = [
                {"plant_id": r["destination_id"], "plant_name": r["destination_name"], "route_id": r["route_id"], "daily_tonnes": r["daily_volume_tonnes"]}
                for r in routes if r["origin_id"] == m["mine_id"]
            ]
            filtered_mines.append(m_copy)

    filtered_ports = []
    for p in ports:
        if port_id and port_id != "ALL" and p["port_id"] != port_id:
            continue
        if _keep_entity(p["port_id"], p["state"], active_origin_ids):
            p_copy = dict(p)
            p_copy["import_origins"] = json.loads(p_copy.get("import_origins") or "[]")
            p_copy["connected_routes"] = [r["route_id"] for r in routes if r["origin_id"] == p["port_id"]]
            p_copy["connected_plants"] = [
                {"plant_id": r["destination_id"], "plant_name": r["destination_name"], "route_id": r["route_id"], "daily_tonnes": r["daily_volume_tonnes"]}
                for r in routes if r["origin_id"] == p["port_id"]
            ]
            filtered_ports.append(p_copy)

    filtered_plants = []
    for pl in plants:
        if plant_id and plant_id != "ALL" and pl["plant_id"] != plant_id:
            continue
        if _keep_entity(pl["plant_id"], pl["state"], active_plant_ids):
            pl_copy = dict(pl)
            pl_copy["suppliers"] = [
                {
                    "origin_id": rl["origin_id"],
                    "origin_type": rl["origin_type"],
                    "route_id": rl["route_id"],
                    "share_pct": rl["supply_share_pct"],
                    "priority_tier": rl["priority_tier"],
                    "relationship_status": rl["relationship_status"],
                }
                for rl in rels if rl["plant_id"] == pl["plant_id"]
            ]
            filtered_plants.append(pl_copy)

    filtered_hubs = [
        h for h in hubs
        if not (state and state != "ALL" and state not in h["state"])
    ]
    filtered_segments = []
    for seg in railway_segments:
        if state and state != "ALL" and state not in seg["state"]:
            continue
        if climate_risk and climate_risk != "ALL":
            lvl = seg["risk_level"]
            if climate_risk == "HIGH" and lvl != "HIGH":
                continue
            if climate_risk == "MODERATE" and lvl != "MEDIUM":
                continue
            if climate_risk == "LOW" and lvl != "LOW":
                continue
        s_copy = dict(seg)
        s_copy["geometry"] = json.loads(s_copy.pop("geometry_geojson"))
        filtered_segments.append(s_copy)

    all_states = sorted(
        list({m["state"] for m in mines} | {p["state"] for p in ports} | {pl["state"] for pl in plants})
    )

    return {
        "filter_options": {
            "states": all_states,
            "mines": [{"id": m["mine_id"], "name": m["name"]} for m in mines],
            "ports": [{"id": p["port_id"], "name": p["name"]} for p in ports],
            "plants": [{"id": pl["plant_id"], "name": pl["name"]} for pl in plants],
            "transport_modes": ["RAIL", "MGR_RAIL", "MULTIMODAL_RAIL_SEA", "ROAD"],
        },
        "counts": {
            "mines": len(filtered_mines),
            "ports": len(filtered_ports),
            "plants": len(filtered_plants),
            "hubs": len(filtered_hubs),
            "routes": len(filtered_routes),
            "railway_segments": len(filtered_segments),
        },
        "mines": filtered_mines,
        "ports": filtered_ports,
        "plants": filtered_plants,
        "hubs": filtered_hubs,
        "stations": stations,
        "routes": filtered_routes,
        "railway_segments": filtered_segments,
    }
