"""
risk_engine.py
Transparent, configurable 6-dimension Risk Analysis Engine for RailENSO Intelligence.
Combines physical climate-corridor XGBoost risk (via src/predict.py & src/explain.py)
with transportation, inventory, supplier dependency, demand pressure, and route redundancy.
"""

import json
import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np

from src.db.database import DatabaseManager, get_db
from src.explain import explain_segment


DEFAULT_WEIGHTS = {
    "climate": 0.20,
    "transport": 0.20,
    "inventory": 0.25,
    "supplier": 0.15,
    "demand": 0.10,
    "alt_route": 0.10,
}

DEFAULT_BANDS = {
    "moderate": 25.0,
    "high": 50.0,
    "critical": 75.0,
}

CONSERVATIVE_MISSING_PROXY = 50.0  # Explicit non-zero fallback when an input metric is absent


def get_risk_config(db: Optional[DatabaseManager] = None) -> Dict[str, Any]:
    db = db or get_db()
    rows = db.query_all("SELECT config_key, config_value FROM risk_config")
    cfg = {r["config_key"]: r["config_value"] for r in rows}

    weights = {
        "climate": float(cfg.get("weight_climate", DEFAULT_WEIGHTS["climate"])),
        "transport": float(cfg.get("weight_transport", DEFAULT_WEIGHTS["transport"])),
        "inventory": float(cfg.get("weight_inventory", DEFAULT_WEIGHTS["inventory"])),
        "supplier": float(cfg.get("weight_supplier", DEFAULT_WEIGHTS["supplier"])),
        "demand": float(cfg.get("weight_demand", DEFAULT_WEIGHTS["demand"])),
        "alt_route": float(cfg.get("weight_alt_route", DEFAULT_WEIGHTS["alt_route"])),
    }
    w_sum = sum(weights.values())
    if w_sum > 0:
        weights = {k: round(v / w_sum, 4) for k, v in weights.items()}

    thresholds = {
        "critical_days": float(cfg.get("threshold_critical_days", 3.0)),
        "high_days": float(cfg.get("threshold_high_days", 5.0)),
        "moderate_days": float(cfg.get("threshold_moderate_days", 10.0)),
        "risk_moderate": float(cfg.get("risk_band_moderate", DEFAULT_BANDS["moderate"])),
        "risk_high": float(cfg.get("risk_band_high", DEFAULT_BANDS["high"])),
        "risk_critical": float(cfg.get("risk_band_critical", DEFAULT_BANDS["critical"])),
    }
    return {"weights": weights, "thresholds": thresholds}


def update_risk_config(
    weights: Optional[Dict[str, float]] = None,
    thresholds: Optional[Dict[str, float]] = None,
    db: Optional[DatabaseManager] = None,
) -> Dict[str, Any]:
    db = db or get_db()
    mapping: Dict[str, float] = {}
    current = get_risk_config(db)
    for label, supplied, allowed in [
        ("weights", weights, current["weights"]),
        ("thresholds", thresholds, current["thresholds"]),
    ]:
        if supplied is not None:
            if set(supplied) - set(allowed):
                raise ValueError(f"Unknown risk {label} keys")
            if any(not math.isfinite(float(v)) or float(v) < 0 for v in supplied.values()):
                raise ValueError(f"Risk {label} must contain finite non-negative values")
    merged_weights = {**current["weights"], **(weights or {})}
    if sum(merged_weights.values()) <= 0:
        raise ValueError("At least one risk weight must be greater than zero")
    bands = {**current["thresholds"], **(thresholds or {})}
    if not (0 < bands["critical_days"] < bands["high_days"] < bands["moderate_days"]):
        raise ValueError("Inventory thresholds must increase: critical < high < moderate")
    if not (0 <= bands["risk_moderate"] < bands["risk_high"] < bands["risk_critical"] <= 100):
        raise ValueError("Risk thresholds must increase within 0 to 100")
    if weights:
        for k, key in [
            ("climate", "weight_climate"),
            ("transport", "weight_transport"),
            ("inventory", "weight_inventory"),
            ("supplier", "weight_supplier"),
            ("demand", "weight_demand"),
            ("alt_route", "weight_alt_route"),
        ]:
            if k in weights and weights[k] is not None:
                mapping[key] = max(0.0, float(weights[k]))
    if thresholds:
        for k, key in [
            ("critical_days", "threshold_critical_days"),
            ("high_days", "threshold_high_days"),
            ("moderate_days", "threshold_moderate_days"),
            ("risk_moderate", "risk_band_moderate"),
            ("risk_high", "risk_band_high"),
            ("risk_critical", "risk_band_critical"),
        ]:
            if k in thresholds and thresholds[k] is not None:
                mapping[key] = float(thresholds[k])

    for k, v in mapping.items():
        db.execute(
            "UPDATE risk_config SET config_value = ?, updated_at = datetime('now') WHERE config_key = ?",
            (str(v), k),
        )
    return recompute_all_route_risks(db=db)


def classify_score(score: float, thresholds: Dict[str, float]) -> str:
    crit = thresholds.get("risk_critical", thresholds.get("critical", 75.0))
    high = thresholds.get("risk_high", thresholds.get("high", 50.0))
    mod = thresholds.get("risk_moderate", thresholds.get("moderate", 25.0))
    if score >= crit:
        return "CRITICAL"
    if score >= high:
        return "HIGH"
    if score >= mod:
        return "MODERATE"
    return "LOW"


def _compute_route_risk_record(
    route: Dict[str, Any],
    plant: Optional[Dict[str, Any]],
    inv: Optional[Dict[str, Any]],
    rel: Optional[Dict[str, Any]],
    seg_rows: List[Dict[str, Any]],
    clim_obs: Optional[Dict[str, Any]],
    active_events: List[Dict[str, Any]],
    port_row: Optional[Dict[str, Any]],
    weights: Dict[str, float],
    thresholds: Dict[str, float],
) -> Dict[str, Any]:
    missing_inputs: List[str] = []

    # 1. Climate Exposure Risk (0-100)
    ml_prob: Optional[float] = None
    if seg_rows:
        ml_prob = float(np.mean([s["risk_score"] for s in seg_rows]))
        max_seg_prob = float(np.max([s["risk_score"] for s in seg_rows]))
        climate_base = (0.65 * ml_prob + 0.35 * max_seg_prob) * 100.0
    elif clim_obs:
        flood_i = float(clim_obs["flood_exposure_idx"])
        heat_i = float(clim_obs["heatwave_exposure_idx"])
        cyc_i = float(clim_obs["cyclone_port_exposure_idx"])
        climate_base = (0.45 * flood_i + 0.30 * heat_i + 0.25 * cyc_i) * 100.0
    else:
        climate_base = None
        missing_inputs.append("climate_exposure")

    if port_row and climate_base is not None:
        climate_base = min(100.0, climate_base + float(port_row["congestion_index"]) * 18.0)

    # 2. Transportation Risk (0-100): delays, on-time degradation, utilization, active events
    if route.get("on_time_pct") is not None and route.get("avg_delay_hours") is not None:
        on_time_gap = max(0.0, 100.0 - float(route["on_time_pct"])) * 1.45
        delay_penalty = min(40.0, float(route["avg_delay_hours"]) * 4.2)
        util_ratio = (
            float(route["daily_volume_tonnes"]) / max(float(route["max_capacity_tonnes"]), 1.0)
            if route.get("max_capacity_tonnes")
            else 0.7
        )
        util_penalty = max(0.0, (util_ratio - 0.65) * 45.0)
        event_penalty = sum(float(e["capacity_reduction_pct"]) * 0.65 for e in active_events)
        transport_risk = float(np.clip(on_time_gap * 0.5 + delay_penalty + util_penalty + event_penalty, 0.0, 100.0))
    else:
        transport_risk = None
        missing_inputs.append("transportation_performance")

    # 3. Inventory Risk (0-100) based on plant coverage days
    if inv and inv.get("coverage_days") is not None:
        cov_days = float(inv["coverage_days"])
        # Smooth inverse curve: <=2 days -> ~95, 3 days -> 82, 5 days -> 62, 10 days -> 32, >=18 days -> 8
        inventory_risk = float(np.clip(104.0 - cov_days * 6.8, 5.0, 98.0))
    else:
        cov_days = None
        inventory_risk = None
        missing_inputs.append("plant_inventory")

    # 4. Supplier Dependency Risk (0-100)
    if rel and rel.get("supply_share_pct") is not None:
        share_pct = float(rel["supply_share_pct"])
        supplier_risk = float(np.clip(share_pct * 0.95, 5.0, 100.0))
    else:
        share_pct = None
        supplier_risk = None
        missing_inputs.append("supplier_dependency")

    # 5. Demand Pressure Risk (0-100): plant requirement vs incoming supply + capacity utilization
    if plant and inv and route.get("daily_volume_tonnes") is not None:
        daily_cons = float(plant["daily_consumption_tonnes"])
        incoming = float(inv.get("incoming_tonnes") or route["daily_volume_tonnes"])
        gap_ratio = max(-0.25, (daily_cons - incoming) / max(daily_cons, 1.0))
        demand_risk = float(np.clip(38.0 + gap_ratio * 145.0, 10.0, 98.0))
    else:
        demand_risk = None
        missing_inputs.append("demand_pressure")

    # 6. Alternative Route Vulnerability (0-100)
    alt_count = route.get("alternative_routes_count")
    if alt_count is not None:
        alt_int = int(alt_count)
        if alt_int <= 1:
            alt_risk = 82.0
        elif alt_int == 2:
            alt_risk = 46.0
        else:
            alt_risk = 20.0
        if not route.get("is_verified_corridor"):
            alt_risk = min(100.0, alt_risk + 8.0)
    else:
        alt_risk = None
        missing_inputs.append("alternative_routes")

    comp_map = {
        "climate": climate_base,
        "transport": transport_risk,
        "inventory": inventory_risk,
        "supplier": supplier_risk,
        "demand": demand_risk,
        "alt_route": alt_risk,
    }
    completeness = round((6 - len(missing_inputs)) / 6.0 * 100.0, 1)

    composite = 0.0
    for key, w in weights.items():
        val = comp_map[key] if comp_map[key] is not None else CONSERVATIVE_MISSING_PROXY
        composite += w * val
    composite = round(float(np.clip(composite, 0.0, 100.0)), 1)
    category = classify_score(composite, thresholds)

    # Human-readable causal explanation
    plant_name = plant["name"] if plant else route.get("destination_id", "destination facility")
    corridor_label = route.get("corridor_code", route.get("route_id", "corridor"))
    reasons = []
    if share_pct is not None and share_pct >= 50:
        reasons.append(f"{share_pct:.1f}% of {plant_name}'s coal relies on this corridor")
    if cov_days is not None:
        reasons.append(f"destination stock coverage is {cov_days:.1f} days")
    if (route.get("avg_delay_hours") or 0) >= 4.0:
        reasons.append(f"average transit delay is {route['avg_delay_hours']:.1f}h ({route.get('on_time_pct', 0):.1f}% on-time)")
    if active_events:
        reasons.append(f"{len(active_events)} active disruption advisory ({active_events[0]['title']})")
    if ml_prob is not None and ml_prob >= 0.55:
        reasons.append(f"XGBoost climate-corridor model flags {int(round(ml_prob * 100))}% hazard probability")
    if missing_inputs:
        reasons.append(f"missing inputs ({', '.join(missing_inputs)}) treated with conservative {CONSERVATIVE_MISSING_PROXY:.0f}/100 uncertainty proxy")
    if not reasons:
        reasons.append("balanced inventory buffer, moderate corridor utilization, and redundant sourcing")

    explanation = f"{route['route_name']} scores {composite:.1f}/100 ({category}) because " + "; ".join(reasons) + "."

    # Mitigation suggestion
    if category in ("CRITICAL", "HIGH"):
        mitigation = (
            f"Pre-position emergency rakes for {plant_name}; activate secondary/backup coal linkage "
            f"and prioritize track/berth clearance along {corridor_label}."
        )
    elif category == "MODERATE":
        mitigation = (
            f"Monitor {corridor_label} rake turnaround times and build {plant_name} stock above "
            f"{thresholds.get('moderate_days', 10.0):.0f} days ahead of seasonal anomalies."
        )
    else:
        mitigation = "Maintain standard preventive inspection schedule and periodic supplier reconciliation."

    return {
        "route_id": route["route_id"],
        "plant_id": plant["plant_id"] if plant else None,
        "climate_risk": round(climate_base, 1) if climate_base is not None else None,
        "transport_risk": round(transport_risk, 1) if transport_risk is not None else None,
        "inventory_risk": round(inventory_risk, 1) if inventory_risk is not None else None,
        "supplier_dependency_risk": round(supplier_risk, 1) if supplier_risk is not None else None,
        "demand_pressure_risk": round(demand_risk, 1) if demand_risk is not None else None,
        "alt_route_vulnerability": round(alt_risk, 1) if alt_risk is not None else None,
        "composite_score": composite,
        "risk_category": category,
        "data_completeness_pct": completeness,
        "missing_inputs": missing_inputs,
        "explanation_summary": explanation,
        "mitigation_recommendation": mitigation,
        "ml_climate_corridor_prob": round(ml_prob, 3) if ml_prob is not None else None,
    }


def recompute_all_route_risks(db: Optional[DatabaseManager] = None) -> Dict[str, Any]:
    db = db or get_db()
    cfg = get_risk_config(db)
    weights = cfg["weights"]
    thresholds = cfg["thresholds"]

    routes = db.query_all("SELECT * FROM transport_routes")
    plants = {p["plant_id"]: p for p in db.query_all("SELECT * FROM power_plants")}
    invs = {
        i["plant_id"]: i
        for i in db.query_all("SELECT * FROM coal_inventory WHERE is_latest = 1")
    }
    rels = {
        r["route_id"]: r
        for r in db.query_all("SELECT * FROM supply_relationships")
    }
    ports = {p["port_id"]: p for p in db.query_all("SELECT * FROM ports")}
    segs = {s["segment_id"]: s for s in db.query_all("SELECT * FROM railway_segments")}
    route_seg_links = db.query_all("SELECT route_id, segment_id FROM route_segments WHERE segment_id IS NOT NULL")
    clim_obs_list = db.query_all("SELECT * FROM climate_observations")
    clim_by_state = {c["state"]: c for c in clim_obs_list}
    events = db.query_all("SELECT * FROM disruption_events WHERE status IN ('ACTIVE', 'ADVISORY')")

    segs_by_route: Dict[str, List[Dict[str, Any]]] = {}
    for link in route_seg_links:
        sid = link["segment_id"]
        if sid in segs:
            segs_by_route.setdefault(link["route_id"], []).append(segs[sid])

    now_ts = datetime.now(timezone.utc).isoformat()
    computed_records: List[Dict[str, Any]] = []

    with db.connect() as conn:
        conn.execute("UPDATE route_risk_scores SET is_latest = 0 WHERE is_latest = 1")
        for rt in routes:
            rid = rt["route_id"]
            plant = plants.get(rt["destination_id"])
            inv = invs.get(rt["destination_id"])
            rel = rels.get(rid)
            port_row = ports.get(rt["origin_id"]) if rt["origin_type"] == "PORT" else None
            state_key = plant["state"] if plant else (port_row["state"] if port_row else "")
            clim_obs = clim_by_state.get(state_key) or (clim_obs_list[0] if clim_obs_list else None)
            rt_events = [
                e for e in events
                if e.get("affected_route_id") == rid
                or (rt["origin_type"] == "PORT" and e.get("affected_port_id") == rt["origin_id"])
                or (rt["origin_type"] == "MINE" and e.get("affected_mine_id") == rt["origin_id"])
            ]

            rec = _compute_route_risk_record(
                route=rt, plant=plant, inv=inv, rel=rel,
                seg_rows=segs_by_route.get(rid, []), clim_obs=clim_obs,
                active_events=rt_events, port_row=port_row,
                weights=weights, thresholds=thresholds,
            )
            computed_records.append(rec)

            conn.execute(
                """INSERT INTO route_risk_scores
                (route_id, plant_id, computed_at, climate_risk, transport_risk, inventory_risk,
                 supplier_dependency_risk, demand_pressure_risk, alt_route_vulnerability,
                 composite_score, risk_category, data_completeness_pct, missing_inputs_json,
                 explanation_summary, mitigation_recommendation, ml_climate_corridor_prob, is_latest)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                (
                    rec["route_id"], rec["plant_id"], now_ts,
                    rec["climate_risk"], rec["transport_risk"], rec["inventory_risk"],
                    rec["supplier_dependency_risk"], rec["demand_pressure_risk"], rec["alt_route_vulnerability"],
                    rec["composite_score"], rec["risk_category"], rec["data_completeness_pct"],
                    json.dumps(rec["missing_inputs"]), rec["explanation_summary"],
                    rec["mitigation_recommendation"], rec["ml_climate_corridor_prob"],
                ),
            )

    return {
        "computed_count": len(computed_records),
        "weights": weights,
        "thresholds": thresholds,
        "records": computed_records,
    }


def get_risk_analysis_overview(db: Optional[DatabaseManager] = None) -> Dict[str, Any]:
    db = db or get_db()
    existing = db.query_all("SELECT COUNT(*) AS c FROM route_risk_scores WHERE is_latest = 1")
    if not existing or existing[0]["c"] == 0:
        recompute_all_route_risks(db)

    cfg = get_risk_config(db)
    rows = db.query_all(
        """
        SELECT rrs.*, tr.route_name, tr.corridor_code, tr.transport_mode, tr.coal_source_type,
               tr.daily_volume_tonnes, tr.distance_km, tr.estimated_transit_hours, tr.avg_delay_hours,
               tr.on_time_pct, tr.origin_id, tr.origin_type,
               pp.name AS plant_name, pp.state AS plant_state, pp.installed_capacity_mw,
               ci.coverage_days AS plant_coverage_days,
               sr.supply_share_pct
        FROM route_risk_scores rrs
        JOIN transport_routes tr ON tr.route_id = rrs.route_id
        LEFT JOIN power_plants pp ON pp.plant_id = rrs.plant_id
        LEFT JOIN coal_inventory ci ON ci.plant_id = rrs.plant_id AND ci.is_latest = 1
        LEFT JOIN supply_relationships sr ON sr.route_id = rrs.route_id
        WHERE rrs.is_latest = 1
        ORDER BY rrs.composite_score DESC
        """
    )

    # Attach real TreeSHAP explanation for routes linked to trained XGBoost railway segments
    route_seg_map = db.query_all(
        """
        SELECT rs.route_id, seg.*
        FROM route_segments rs
        JOIN railway_segments seg ON seg.segment_id = rs.segment_id
        """
    )
    segs_by_route: Dict[str, List[Dict[str, Any]]] = {}
    for row in route_seg_map:
        segs_by_route.setdefault(row["route_id"], []).append(row)

    enriched = []
    for r in rows:
        item = dict(r)
        item["missing_inputs"] = json.loads(item.pop("missing_inputs_json") or "[]")
        linked_segs = segs_by_route.get(r["route_id"], [])
        if linked_segs:
            top_seg = max(linked_segs, key=lambda x: x["risk_score"])
            try:
                shap_exp = explain_segment(top_seg, target_class=2)
                item["shap_available"] = True
                item["shap_segment_id"] = top_seg["segment_id"]
                item["shap_segment_name"] = top_seg["name"]
                item["shap_top_drivers"] = shap_exp["top_drivers"]
                item["shap_contributions"] = shap_exp["contributions"][:6]
            except Exception:
                item["shap_available"] = False
        else:
            item["shap_available"] = False
        enriched.append(item)

    dist = {"CRITICAL": 0, "HIGH": 0, "MODERATE": 0, "LOW": 0}
    for e in enriched:
        cat = e["risk_category"]
        dist[cat] = dist.get(cat, 0) + 1

    return {
        "config": cfg,
        "distribution": dist,
        "total_routes": len(enriched),
        "avg_composite_score": round(float(np.mean([e["composite_score"] for e in enriched])), 1) if enriched else 0.0,
        "routes": enriched,
    }
