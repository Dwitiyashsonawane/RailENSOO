"""
supply_chain_service.py
Core domain analytics for Overview KPIs, Coal Origins (Mines & Ports), Power Plants,
Transportation Network, Bottleneck Detection, and Global Search.
"""

import json
from typing import Any, Dict, List, Optional

import networkx as nx
import numpy as np

from src.db.database import DatabaseManager, get_db
from src.services.risk_engine import get_risk_config, recompute_all_route_risks


def _ensure_risk_scores(db: DatabaseManager) -> None:
    chk = db.query_one("SELECT COUNT(*) AS c FROM route_risk_scores WHERE is_latest = 1")
    if not chk or chk["c"] == 0:
        recompute_all_route_risks(db)


def get_overview_dashboard(
    start_month: Optional[str] = None,
    end_month: Optional[str] = None,
    db: Optional[DatabaseManager] = None,
) -> Dict[str, Any]:
    db = db or get_db()
    _ensure_risk_scores(db)
    cfg = get_risk_config(db)
    th = cfg["thresholds"]

    mines = db.query_all("SELECT * FROM coal_mines")
    ports = db.query_all("SELECT * FROM ports")
    plants = db.query_all(
        """
        SELECT pp.*, ci.stock_tonnes, ci.incoming_tonnes, ci.coverage_days, ci.inventory_status, ci.observation_date
        FROM power_plants pp
        JOIN coal_inventory ci ON ci.plant_id = pp.plant_id AND ci.is_latest = 1
        """
    )
    routes = db.query_all(
        """
        SELECT tr.*, rrs.composite_score, rrs.risk_category, rrs.explanation_summary
        FROM transport_routes tr
        LEFT JOIN route_risk_scores rrs ON rrs.route_id = tr.route_id AND rrs.is_latest = 1
        """
    )
    events = db.query_all("SELECT * FROM disruption_events WHERE status IN ('ACTIVE', 'ADVISORY')")
    from src.db.climate_sync import get_verified_climate
    verified = get_verified_climate(db)
    clim_latest = verified['current_signal'] if verified else None

    total_inventory_t = round(sum(p["stock_tonnes"] for p in plants), 0)
    avg_cov_days = round(float(np.mean([p["coverage_days"] for p in plants])), 1) if plants else 0.0
    at_risk_routes = [r for r in routes if r.get("risk_category") in ("HIGH", "CRITICAL")]
    total_daily_movement_t = round(sum(r["daily_volume_tonnes"] for r in routes), 0)
    exposure_tonnes = round(sum(r["daily_volume_tonnes"] for r in at_risk_routes), 0)

    # Supply chain operational status summary
    healthy_routes = len([r for r in routes if r.get("risk_category") == "LOW"])
    moderate_routes = len([r for r in routes if r.get("risk_category") == "MODERATE"])
    delayed_shipments = len([r for r in routes if float(r.get("avg_delay_hours", 0)) >= 4.0])
    critical_plants = [p for p in plants if float(p["coverage_days"]) < th["critical_days"]]
    high_risk_plants = [p for p in plants if th["critical_days"] <= float(p["coverage_days"]) < th["high_days"]]
    shortage_plants = [
        p for p in plants if float(p["daily_consumption_tonnes"]) > float(p["incoming_tonnes"])
    ]

    # Monthly movement analytics (respects date filter)
    month_clauses = []
    params: List[Any] = []
    if start_month:
        month_clauses.append("cd.period_month >= ?")
        params.append(start_month)
    if end_month:
        month_clauses.append("cd.period_month <= ?")
        params.append(end_month)
    where_sql = ("WHERE " + " AND ".join(month_clauses)) if month_clauses else ""

    monthly_movement = db.query_all(
        f"""
        SELECT cd.period_month,
               SUM(CASE WHEN tr.coal_source_type = 'DOMESTIC' THEN cd.dispatched_tonnes ELSE 0 END) AS domestic_tonnes,
               SUM(CASE WHEN tr.coal_source_type = 'IMPORTED' THEN cd.dispatched_tonnes ELSE 0 END) AS imported_tonnes,
               SUM(cd.dispatched_tonnes) AS total_tonnes,
               AVG(cd.avg_delay_hours) AS avg_delay_hours
        FROM coal_dispatches cd
        JOIN transport_routes tr ON tr.route_id = cd.route_id
        {where_sql}
        GROUP BY cd.period_month
        ORDER BY cd.period_month
        """,
        params,
    )

    mode_distribution = db.query_all(
        """
        SELECT transport_mode, COUNT(*) AS route_count, SUM(daily_volume_tonnes) AS daily_tonnes
        FROM transport_routes
        GROUP BY transport_mode
        ORDER BY daily_tonnes DESC
        """
    )

    source_share = db.query_all(
        """
        SELECT coal_source_type, COUNT(*) AS route_count, SUM(daily_volume_tonnes) AS daily_tonnes
        FROM transport_routes
        GROUP BY coal_source_type
        """
    )

    # Top 5 Highest-Priority Alerts derived strictly from database state
    alerts: List[Dict[str, Any]] = []
    for p in sorted(plants, key=lambda x: x["coverage_days"]):
        if p["coverage_days"] < th["high_days"]:
            sev = "CRITICAL" if p["coverage_days"] < th["critical_days"] else "HIGH"
            alerts.append({
                "priority_score": round(100.0 - p["coverage_days"] * 12.0, 1),
                "severity": sev,
                "category": "LOW_INVENTORY",
                "location": f"{p['name']} ({p['state']})",
                "entity_type": "PLANT",
                "entity_id": p["plant_id"],
                "title": f"Critical Coal Stock Cover: {p['coverage_days']:.1f} days remaining",
                "cause": (
                    f"Stock at {int(p['stock_tonnes']):,} t vs daily burn {int(p['daily_consumption_tonnes']):,} t/day "
                    f"(below {th['high_days']:.0f}-day operational buffer)."
                ),
            })

    for r in sorted(routes, key=lambda x: x.get("composite_score") or 0, reverse=True):
        if (r.get("composite_score") or 0) >= 55.0:
            alerts.append({
                "priority_score": float(r["composite_score"]),
                "severity": r["risk_category"],
                "category": "CORRIDOR_RISK",
                "location": f"{r['route_name']}",
                "entity_type": "ROUTE",
                "entity_id": r["route_id"],
                "title": f"Elevated Corridor Risk ({r['composite_score']:.0f}/100) — {r['corridor_code']}",
                "cause": r["explanation_summary"],
            })

    for ev in events:
        alerts.append({
            "priority_score": 84.0 if ev["severity"] == "CRITICAL" else 70.0,
            "severity": ev["severity"],
            "category": ev["event_type"],
            "location": ev["affected_route_id"] or ev["affected_port_id"] or "Central Corridor",
            "entity_type": "EVENT",
            "entity_id": ev["event_id"],
            "title": ev["title"],
            "cause": ev["description"],
        })

    alerts.sort(key=lambda a: a["priority_score"], reverse=True)

    # End-to-End Connectivity & Organizational Efficiency Impact
    connectivity_rows = db.query_all(
        """
        SELECT tr.route_id, tr.corridor_code, tr.route_name, tr.transport_mode, tr.coal_source_type,
               tr.daily_volume_tonnes, tr.max_capacity_tonnes, tr.estimated_transit_hours, tr.avg_delay_hours,
               tr.cost_per_tonne_inr, tr.alternative_routes_count,
               COALESCE(cm.name, pt.name) AS origin_name,
               COALESCE(cm.rail_loading_point, 'Port Rail Terminal') AS loading_point,
               pp.plant_id, pp.name AS plant_name, pp.state AS plant_state,
               pp.installed_capacity_mw, pp.daily_consumption_tonnes,
               ci.stock_tonnes, ci.coverage_days,
               sr.supply_share_pct, sr.relationship_status,
               rrs.composite_score, rrs.risk_category,
               (SELECT COUNT(*) FROM route_segments rseg WHERE rseg.route_id = tr.route_id AND rseg.segment_id IS NOT NULL) AS ml_segments_linked
        FROM transport_routes tr
        LEFT JOIN coal_mines cm ON tr.origin_type = 'MINE' AND cm.mine_id = tr.origin_id
        LEFT JOIN ports pt ON tr.origin_type = 'PORT' AND pt.port_id = tr.origin_id
        JOIN power_plants pp ON pp.plant_id = tr.destination_id
        JOIN coal_inventory ci ON ci.plant_id = pp.plant_id AND ci.is_latest = 1
        LEFT JOIN supply_relationships sr ON sr.route_id = tr.route_id
        LEFT JOIN route_risk_scores rrs ON rrs.route_id = tr.route_id AND rrs.is_latest = 1
        ORDER BY rrs.composite_score DESC, tr.daily_volume_tonnes DESC
        """
    )
    for cr in connectivity_rows:
        loss_5d = float(cr["daily_volume_tonnes"]) * 5.0
        post_5d_stock = max(0.0, float(cr["stock_tonnes"]) - loss_5d)
        cr["post_5d_delay_cover_days"] = round(post_5d_stock / max(float(cr["daily_consumption_tonnes"]), 1.0), 1)
        cr["spare_capacity_tpd"] = round(max(0.0, float(cr["max_capacity_tonnes"]) - float(cr["daily_volume_tonnes"])), 0)

    total_mw = round(sum(float(p["installed_capacity_mw"]) for p in plants), 0)
    at_risk_plant_ids = {p["plant_id"] for p in plants if float(p["coverage_days"]) < th["high_days"]}
    at_risk_plant_ids |= {r["destination_id"] for r in at_risk_routes}
    at_risk_mw = round(sum(float(p["installed_capacity_mw"]) for p in plants if p["plant_id"] in at_risk_plant_ids), 0)
    total_spare_tpd = round(sum(max(0.0, float(r["max_capacity_tonnes"]) - float(r["daily_volume_tonnes"])) for r in routes), 0)
    single_source_plants = len({cr["plant_id"] for cr in connectivity_rows if (cr.get("supply_share_pct") or 0) >= 65.0})

    organizational_impact = {
        "total_monitored_mw": total_mw,
        "at_risk_generation_mw": at_risk_mw,
        "early_warning_lead_time": "1–6 Months (ENSO/IOD Seasonal) vs 24h Reactive",
        "available_reroute_spare_tpd": total_spare_tpd,
        "single_source_vulnerable_plants": single_source_plants,
        "value_pillars": [
            {
                "title": "Generation Continuity Protection",
                "metric": f"{int(at_risk_mw):,} MW Exposed",
                "detail": "Flags plants trending below safety stock days before forced unit backing-down or outage.",
            },
            {
                "title": "Seasonal Climate Lead-Time",
                "metric": "1–6 Month Horizon",
                "detail": "Converts ENSO/IOD anomalies into corridor flood & heat risk for proactive rake pre-positioning.",
            },
            {
                "title": "Rerouting & Demurrage Control",
                "metric": f"{int(total_spare_tpd / 1000):,}k t/d Spare Cap",
                "detail": "Identifies alternate mine/port linkages and tracks average rake delay hours across bottlenecks.",
            },
        ],
    }

    return {
        "kpis": {
            "total_mines": len(mines),
            "total_ports": len(ports),
            "total_plants": len(plants),
            "total_routes": len(routes),
            "total_inventory_tonnes": total_inventory_t,
            "avg_plant_inventory_days": avg_cov_days,
            "at_risk_routes_count": len(at_risk_routes),
            "total_daily_movement_tonnes": total_daily_movement_t,
            "disruption_exposure_tonnes_per_day": exposure_tonnes,
            "exposure_share_pct": round(exposure_tonnes / max(total_daily_movement_t, 1.0) * 100.0, 1),
        },
        "supply_status": {
            "healthy_routes": healthy_routes,
            "moderate_routes": moderate_routes,
            "high_risk_routes": len(at_risk_routes),
            "delayed_shipments": delayed_shipments,
            "critical_inventory_plants": len(critical_plants),
            "high_risk_inventory_plants": len(high_risk_plants),
            "potential_shortage_plants": len(shortage_plants),
        },
        "climate_snapshot": clim_latest,
        "monthly_movement": monthly_movement,
        "mode_distribution": mode_distribution,
        "source_share": source_share,
        "mine_dispatch_top": [
            {"name": m["coalfield"], "daily_dispatch_tonnes": m["daily_dispatch_tonnes"], "state": m["state"]}
            for m in sorted(mines, key=lambda x: x["daily_dispatch_tonnes"], reverse=True)
        ],
        "port_import_top": [
            {"name": p["name"].replace(" Coal Terminal", "").replace(" Bulk", ""), "import_volume_mtpa": p["import_volume_mtpa"], "capacity_mtpa": p["handling_capacity_mtpa"]}
            for p in sorted(ports, key=lambda x: x["import_volume_mtpa"], reverse=True)
        ],
        "plant_consumption_top": [
            {"name": p["name"], "daily_consumption_tonnes": p["daily_consumption_tonnes"], "coverage_days": p["coverage_days"]}
            for p in sorted(plants, key=lambda x: x["daily_consumption_tonnes"], reverse=True)[:10]
        ],
        "top_alerts": alerts[:5],
        "organizational_impact": organizational_impact,
        "supply_chain_connectivity": connectivity_rows,
        "data_provenance_summary": {
            "last_updated": "2026-12-10T09:00:00+05:30",
            "note": "Coalfield/port/plant coordinates and MW capacities reflect public reference locations; operational inventory, dispatch volumes, and illustrative linkages are labeled Demonstration Data.",
        },
    }


def get_coal_origins_data(db: Optional[DatabaseManager] = None) -> Dict[str, Any]:
    db = db or get_db()
    mines = db.query_all("SELECT * FROM coal_mines ORDER BY production_capacity_mtpa DESC")
    ports = db.query_all("SELECT * FROM ports ORDER BY import_volume_mtpa DESC")
    rels = db.query_all(
        """
        SELECT sr.*, pp.name AS plant_name, pp.state AS plant_state, tr.route_name, tr.corridor_code
        FROM supply_relationships sr
        JOIN power_plants pp ON pp.plant_id = sr.plant_id
        JOIN transport_routes tr ON tr.route_id = sr.route_id
        """
    )

    rels_by_origin: Dict[str, List[Dict[str, Any]]] = {}
    for r in rels:
        rels_by_origin.setdefault(r["origin_id"], []).append(r)

    for m in mines:
        links = rels_by_origin.get(m["mine_id"], [])
        m["connected_plants"] = [
            {
                "plant_id": l["plant_id"],
                "plant_name": l["plant_name"],
                "route_id": l["route_id"],
                "daily_tonnes": l["actual_avg_daily_tonnes"],
                "share_pct": l["supply_share_pct"],
                "relationship_status": l["relationship_status"],
            }
            for l in links
        ]
        m["utilization_pct"] = round(
            (m["actual_production_mtpa"] / max(m["production_capacity_mtpa"], 0.1)) * 100.0, 1
        ) if m["actual_production_mtpa"] else None

    for p in ports:
        p["import_origins"] = json.loads(p.get("import_origins") or "[]")
        links = rels_by_origin.get(p["port_id"], [])
        p["connected_plants"] = [
            {
                "plant_id": l["plant_id"],
                "plant_name": l["plant_name"],
                "route_id": l["route_id"],
                "daily_tonnes": l["actual_avg_daily_tonnes"],
                "share_pct": l["supply_share_pct"],
                "relationship_status": l["relationship_status"],
            }
            for l in links
        ]
        p["utilization_pct"] = round(p["import_volume_mtpa"] / max(p["handling_capacity_mtpa"], 0.1) * 100.0, 1)

    state_prod: Dict[str, float] = {}
    for m in mines:
        state_prod[m["state"]] = round(state_prod.get(m["state"], 0.0) + (m["actual_production_mtpa"] or 0.0), 1)

    # Supplier concentration / dependency summary per plant
    plant_dep = db.query_all(
        """
        SELECT pp.plant_id, pp.name AS plant_name, pp.state,
               MAX(sr.supply_share_pct) AS max_single_source_pct,
               COUNT(sr.relationship_id) AS supplier_count,
               SUM(CASE WHEN tr.coal_source_type = 'IMPORTED' THEN sr.actual_avg_daily_tonnes ELSE 0 END) AS imported_daily_t,
               SUM(sr.actual_avg_daily_tonnes) AS total_daily_t
        FROM power_plants pp
        LEFT JOIN supply_relationships sr ON sr.plant_id = pp.plant_id
        LEFT JOIN transport_routes tr ON tr.route_id = sr.route_id
        GROUP BY pp.plant_id
        ORDER BY max_single_source_pct DESC
        """
    )
    for pd_row in plant_dep:
        tot = max(float(pd_row["total_daily_t"] or 0.0), 1.0)
        pd_row["imported_share_pct"] = round(float(pd_row["imported_daily_t"] or 0.0) / tot * 100.0, 1)
        pd_row["domestic_share_pct"] = round(100.0 - pd_row["imported_share_pct"], 1)

    return {
        "mines": mines,
        "ports": ports,
        "state_production": [{"state": k, "production_mtpa": v} for k, v in sorted(state_prod.items(), key=lambda x: -x[1])],
        "supplier_dependency": plant_dep,
    }


def get_power_plants_data(
    critical_days: Optional[float] = None,
    high_days: Optional[float] = None,
    moderate_days: Optional[float] = None,
    db: Optional[DatabaseManager] = None,
) -> Dict[str, Any]:
    db = db or get_db()
    _ensure_risk_scores(db)
    cfg = get_risk_config(db)
    th = cfg["thresholds"]
    c_th = critical_days if critical_days is not None else th["critical_days"]
    h_th = high_days if high_days is not None else th["high_days"]
    m_th = moderate_days if moderate_days is not None else th["moderate_days"]

    plants = db.query_all(
        """
        SELECT pp.*, ci.stock_tonnes, ci.incoming_tonnes, ci.coverage_days, ci.observation_date
        FROM power_plants pp
        JOIN coal_inventory ci ON ci.plant_id = pp.plant_id AND ci.is_latest = 1
        ORDER BY ci.coverage_days ASC
        """
    )
    rels = db.query_all(
        """
        SELECT sr.*, tr.route_name, tr.corridor_code, tr.transport_mode, tr.coal_source_type,
               tr.distance_km, tr.estimated_transit_hours, rrs.composite_score, rrs.risk_category,
               COALESCE(cm.name, pt.name) AS origin_name
        FROM supply_relationships sr
        JOIN transport_routes tr ON tr.route_id = sr.route_id
        LEFT JOIN route_risk_scores rrs ON rrs.route_id = tr.route_id AND rrs.is_latest = 1
        LEFT JOIN coal_mines cm ON sr.origin_type = 'MINE' AND cm.mine_id = sr.origin_id
        LEFT JOIN ports pt ON sr.origin_type = 'PORT' AND pt.port_id = sr.origin_id
        """
    )
    rels_by_plant: Dict[str, List[Dict[str, Any]]] = {}
    for r in rels:
        rels_by_plant.setdefault(r["plant_id"], []).append(r)

    enriched = []
    for p in plants:
        cov = round(float(p["stock_tonnes"]) / max(float(p["daily_consumption_tonnes"]), 1.0), 2)
        supply_gap = round(float(p["daily_consumption_tonnes"]) - float(p["incoming_tonnes"]), 0)
        if cov < c_th:
            status = "CRITICAL"
        elif cov < h_th:
            status = "HIGH_RISK"
        elif cov < m_th:
            status = "MODERATE"
        else:
            status = "HEALTHY"

        p_rels = sorted(rels_by_plant.get(p["plant_id"], []), key=lambda x: -x["supply_share_pct"])
        max_dep = max([r["supply_share_pct"] for r in p_rels], default=0.0)
        max_route_risk = max([r["composite_score"] or 0.0 for r in p_rels], default=0.0)

        item = dict(p)
        item["computed_coverage_days"] = cov
        item["daily_supply_gap_tonnes"] = supply_gap
        item["dynamic_status"] = status
        item["max_supplier_dependency_pct"] = max_dep
        item["max_corridor_risk"] = max_route_risk
        item["suppliers"] = p_rels
        enriched.append(item)

    return {
        "thresholds": {"critical_days": c_th, "high_days": h_th, "moderate_days": m_th},
        "plants": enriched,
    }


def get_plant_detail(plant_id: str, db: Optional[DatabaseManager] = None) -> Optional[Dict[str, Any]]:
    db = db or get_db()
    all_data = get_power_plants_data(db=db)
    plant = next((p for p in all_data["plants"] if p["plant_id"] == plant_id), None)
    if not plant:
        return None

    history = db.query_all(
        """
        SELECT ci.observation_date, ci.stock_tonnes, ci.incoming_tonnes, ci.coverage_days,
               pc.coal_consumed_tonnes, pc.expected_requirement_tonnes, pc.plf_pct
        FROM coal_inventory ci
        LEFT JOIN plant_consumption pc ON pc.plant_id = ci.plant_id AND pc.period_date = ci.observation_date
        WHERE ci.plant_id = ?
        ORDER BY ci.observation_date ASC
        """,
        (plant_id,),
    )
    # Candidate alternative mines/ports within 650 km not currently primary
    existing_origins = {s["origin_id"] for s in plant["suppliers"]}
    alt_mines = db.query_all("SELECT mine_id, name, state, daily_dispatch_tonnes, latitude, longitude FROM coal_mines")
    alternatives = []
    from src.db.database import haversine_km
    for m in alt_mines:
        if m["mine_id"] not in existing_origins:
            dist = haversine_km(plant["latitude"], plant["longitude"], m["latitude"], m["longitude"])
            alternatives.append({
                "origin_type": "MINE",
                "origin_id": m["mine_id"],
                "name": m["name"],
                "state": m["state"],
                "straight_distance_km": dist,
                "estimated_rail_km": round(dist * 1.18, 1),
                "available_capacity_tpd": round(m["daily_dispatch_tonnes"] * 0.12, 0),
            })
    alternatives.sort(key=lambda x: x["straight_distance_km"])

    plant["history_90d"] = history
    plant["alternative_sources"] = alternatives[:4]
    return plant


def get_transportation_analytics(db: Optional[DatabaseManager] = None) -> Dict[str, Any]:
    db = db or get_db()
    _ensure_risk_scores(db)
    routes = db.query_all(
        """
        SELECT tr.*,
               COALESCE(cm.name, pt.name) AS origin_name,
               pp.name AS destination_name,
               pp.state AS destination_state,
               ci.coverage_days AS dest_coverage_days,
               rrs.composite_score, rrs.risk_category, rrs.climate_risk, rrs.transport_risk, rrs.explanation_summary
        FROM transport_routes tr
        LEFT JOIN coal_mines cm ON tr.origin_type = 'MINE' AND cm.mine_id = tr.origin_id
        LEFT JOIN ports pt ON tr.origin_type = 'PORT' AND pt.port_id = tr.origin_id
        LEFT JOIN power_plants pp ON tr.destination_id = pp.plant_id
        LEFT JOIN coal_inventory ci ON ci.plant_id = pp.plant_id AND ci.is_latest = 1
        LEFT JOIN route_risk_scores rrs ON rrs.route_id = tr.route_id AND rrs.is_latest = 1
        ORDER BY rrs.composite_score DESC
        """
    )

    # Build network graph to compute centrality and operational bottleneck score
    G = nx.DiGraph()
    for r in routes:
        G.add_edge(r["origin_id"], r["destination_id"], route_id=r["route_id"], volume=r["daily_volume_tonnes"])

    bottlenecks = []
    for r in routes:
        util_pct = round(r["daily_volume_tonnes"] / max(r["max_capacity_tonnes"], 1.0) * 100.0, 1)
        r["utilization_pct"] = util_pct
        alt_penalty = 1.6 if r["alternative_routes_count"] <= 1 else 1.0
        dest_vuln = 1.4 if (r.get("dest_coverage_days") or 10.0) < 5.0 else 1.0
        impact_score = round(
            (r["daily_volume_tonnes"] / 1000.0)
            * ((r.get("composite_score") or 40.0) / 50.0)
            * alt_penalty
            * dest_vuln,
            1,
        )
        r["operational_impact_index"] = impact_score
        if impact_score >= 25.0 or (r.get("composite_score") or 0) >= 55.0:
            bottlenecks.append({
                "route_id": r["route_id"],
                "route_name": r["route_name"],
                "corridor_code": r["corridor_code"],
                "mode": r["transport_mode"],
                "daily_volume_tonnes": r["daily_volume_tonnes"],
                "utilization_pct": util_pct,
                "avg_delay_hours": r["avg_delay_hours"],
                "composite_risk": r["composite_score"],
                "alternative_routes_count": r["alternative_routes_count"],
                "operational_impact_index": impact_score,
                "destination_plant": r["destination_name"],
                "dest_coverage_days": r["dest_coverage_days"],
            })

    bottlenecks.sort(key=lambda x: x["operational_impact_index"], reverse=True)

    avg_transit = round(float(np.mean([r["estimated_transit_hours"] for r in routes])), 1) if routes else 0.0
    avg_on_time = round(float(np.mean([r["on_time_pct"] for r in routes])), 1) if routes else 0.0
    avg_delay = round(float(np.mean([r["avg_delay_hours"] for r in routes])), 1) if routes else 0.0
    costs = [r["cost_per_tonne_inr"] for r in routes if r.get("cost_per_tonne_inr") is not None]
    avg_cost = round(float(np.mean(costs)), 0) if costs else 0.0

    stations = db.query_all("SELECT * FROM railway_stations ORDER BY rakes_per_day_capacity DESC")
    hubs = db.query_all("SELECT * FROM logistics_hubs ORDER BY storage_capacity_tonnes DESC")

    return {
        "summary": {
            "total_routes": len(routes),
            "avg_transit_hours": avg_transit,
            "avg_on_time_pct": avg_on_time,
            "avg_delay_hours": avg_delay,
            "avg_cost_per_tonne_inr": avg_cost,
            "graph_nodes": G.number_of_nodes(),
            "graph_edges": G.number_of_edges(),
        },
        "routes": routes,
        "bottlenecks": bottlenecks[:8],
        "stations": stations,
        "logistics_hubs": hubs,
    }


def global_search(query: str, db: Optional[DatabaseManager] = None) -> Dict[str, List[Dict[str, Any]]]:
    db = db or get_db()
    q = f"%{query.strip()}%"
    if not query.strip():
        return {"mines": [], "ports": [], "plants": [], "routes": [], "segments": []}

    return {
        "mines": db.query_all(
            "SELECT mine_id AS id, name, state, coalfield AS subtitle FROM coal_mines WHERE name LIKE ? OR coalfield LIKE ? OR state LIKE ? LIMIT 6",
            (q, q, q),
        ),
        "ports": db.query_all(
            "SELECT port_id AS id, name, state, coast AS subtitle FROM ports WHERE name LIKE ? OR state LIKE ? LIMIT 6",
            (q, q),
        ),
        "plants": db.query_all(
            "SELECT plant_id AS id, name, state, operator AS subtitle FROM power_plants WHERE name LIKE ? OR state LIKE ? OR operator LIKE ? LIMIT 6",
            (q, q, q),
        ),
        "routes": db.query_all(
            "SELECT route_id AS id, route_name AS name, corridor_code AS subtitle, transport_mode FROM transport_routes WHERE route_name LIKE ? OR corridor_code LIKE ? LIMIT 6",
            (q, q),
        ),
        "segments": db.query_all(
            "SELECT segment_id AS id, name, state, corridor AS subtitle FROM railway_segments WHERE name LIKE ? OR segment_id LIKE ? OR state LIKE ? LIMIT 6",
            (q, q, q),
        ),
    }
