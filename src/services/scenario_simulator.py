"""
scenario_simulator.py
Interactive What-If Coal Supply Chain & Climate Disruption Simulator.
Calculates deterministic impacts from stored relational supply linkages and
integrates the preserved XGBoost climate-corridor simulation engine.
"""

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np

from src.db.database import DatabaseManager, get_db
from src.predict import simulate_scenario as ml_simulate_climate_segment
from src.services.risk_engine import classify_score, get_risk_config


def run_supply_chain_simulation(
    scenario_type: str,
    target_id: str,
    duration_days: float = 5.0,
    disruption_pct: float = 100.0,
    enso_index: Optional[float] = None,
    iod_index: Optional[float] = None,
    rainfall_anomaly: Optional[float] = None,
    temperature_anomaly: Optional[float] = None,
    scenario_name: Optional[str] = None,
    db: Optional[DatabaseManager] = None,
) -> Dict[str, Any]:
    db = db or get_db()
    cfg = get_risk_config(db)
    th = cfg["thresholds"]

    duration_days = max(1.0, min(60.0, float(duration_days)))
    disruption_pct = max(5.0, min(100.0, float(disruption_pct)))

    plants = {
        p["plant_id"]: p
        for p in db.query_all(
            """
            SELECT pp.*, ci.stock_tonnes, ci.incoming_tonnes, ci.coverage_days, ci.inventory_status
            FROM power_plants pp
            JOIN coal_inventory ci ON ci.plant_id = pp.plant_id AND ci.is_latest = 1
            """
        )
    }
    routes = db.query_all(
        """
        SELECT tr.*, rrs.composite_score, rrs.risk_category
        FROM transport_routes tr
        LEFT JOIN route_risk_scores rrs ON rrs.route_id = tr.route_id AND rrs.is_latest = 1
        """
    )
    rels = db.query_all("SELECT * FROM supply_relationships")
    mines = {m["mine_id"]: m for m in db.query_all("SELECT * FROM coal_mines")}
    ports = {p["port_id"]: p for p in db.query_all("SELECT * FROM ports")}
    segments = {s["segment_id"]: s for s in db.query_all("SELECT * FROM railway_segments")}
    route_segs = db.query_all("SELECT * FROM route_segments WHERE segment_id IS NOT NULL")

    # Determine impacted routes & per-route capacity loss
    impacted_routes: List[Dict[str, Any]] = []
    climate_ml_details: List[Dict[str, Any]] = []
    target_entity_type = "ROUTE"
    target_label = target_id

    if scenario_type == "RAIL_DISRUPTION":
        if target_id in segments:
            target_entity_type = "SEGMENT"
            target_label = f"{target_id}: {segments[target_id]['name']}"
            linked_rids = {rs["route_id"] for rs in route_segs if rs["segment_id"] == target_id}
            for r in routes:
                if r["route_id"] in linked_rids:
                    impacted_routes.append({**r, "loss_pct": disruption_pct})
        else:
            rt = next((r for r in routes if r["route_id"] == target_id), None)
            if rt is None:
                raise ValueError(f"Route or railway segment {target_id} not found")
            target_entity_type = "ROUTE"
            target_id = rt["route_id"]
            target_label = rt["route_name"]
            impacted_routes.append({**rt, "loss_pct": disruption_pct})

    elif scenario_type == "PORT_DELAY":
        target_entity_type = "PORT"
        port = ports.get(target_id)
        if port is None:
            raise ValueError(f"Port {target_id} not found")
        target_id = port["port_id"]
        target_label = port["name"]
        for r in routes:
            if r["origin_type"] == "PORT" and r["origin_id"] == target_id:
                impacted_routes.append({**r, "loss_pct": disruption_pct})

    elif scenario_type == "MINE_REDUCTION":
        target_entity_type = "MINE"
        mine = mines.get(target_id)
        if mine is None:
            raise ValueError(f"Mine {target_id} not found")
        target_id = mine["mine_id"]
        target_label = mine["name"]
        for r in routes:
            if r["origin_type"] == "MINE" and r["origin_id"] == target_id:
                impacted_routes.append({**r, "loss_pct": disruption_pct})

    elif scenario_type == "CLIMATE_FORCING":
        if target_id != "ALL" and target_id not in segments:
            raise ValueError(f"Railway segment {target_id} not found")
        target_entity_type = "CLIMATE_CORRIDOR"
        from src.db.climate_sync import get_verified_climate
        observed = (get_verified_climate(db) or {}).get('current_signal') or {}
        e_idx = float(enso_index if enso_index is not None else observed.get('oni_enso_index', 0.0))
        i_idx = float(iod_index if iod_index is not None else observed.get('iod_dmi_index', 0.0))
        r_ano = float(rainfall_anomaly if rainfall_anomaly is not None else 0.0)
        t_ano = float(temperature_anomaly if temperature_anomaly is not None else 0.0)

        seg_targets = [segments[target_id]] if target_id in segments else list(segments.values())
        target_label = (
            f"{segments[target_id]['name']} (Climate Stress)"
            if target_id in segments
            else "All Central India Climate-Exposed Corridors"
        )

        # Evaluate XGBoost climate scenario on segments
        seg_loss_map: Dict[str, float] = {}
        for seg in seg_targets:
            ml_res = ml_simulate_climate_segment(
                base_segment=seg,
                enso_index_override=e_idx,
                iod_index_override=i_idx,
                rainfall_anomaly_override=r_ano,
                temperature_anomaly_override=t_ano,
            )
            scen_prob = ml_res["scenario"]["risk_score"]
            delta_pts = ml_res["delta"]["percentage_points"]
            # Transparent heuristic mapping: climate risk > 0.55 induces speed-restriction / disruption loss
            loss = float(np.clip((scen_prob - 0.35) * 85.0, 10.0, 80.0)) if scen_prob >= 0.45 else 8.0
            seg_loss_map[seg["segment_id"]] = round(loss, 1)
            climate_ml_details.append({
                "segment_id": seg["segment_id"],
                "name": seg["name"],
                "baseline_pct": int(round(ml_res["baseline"]["risk_score"] * 100)),
                "scenario_pct": int(round(scen_prob * 100)),
                "delta_pts": delta_pts,
                "estimated_throughput_loss_pct": round(loss, 1),
                "drivers": ml_res["primary_change_drivers"],
            })

        # Map impacted segments to coal transport routes
        route_max_loss: Dict[str, float] = {}
        for rs in route_segs:
            if rs["segment_id"] in seg_loss_map:
                rid = rs["route_id"]
                route_max_loss[rid] = max(route_max_loss.get(rid, 0.0), seg_loss_map[rs["segment_id"]])
        for r in routes:
            if r["route_id"] in route_max_loss:
                impacted_routes.append({**r, "loss_pct": route_max_loss[r["route_id"]]})

        climate_ml_details.sort(key=lambda x: x["scenario_pct"], reverse=True)
    else:
        raise ValueError(f"Unsupported scenario_type: {scenario_type}")

    # Aggregate impacts per affected power plant
    plant_loss_tpd: Dict[str, float] = {}
    affected_route_details = []
    for ir in impacted_routes:
        lost_tpd = round(float(ir["daily_volume_tonnes"]) * (ir["loss_pct"] / 100.0), 1)
        pid = ir["destination_id"]
        plant_loss_tpd[pid] = plant_loss_tpd.get(pid, 0.0) + lost_tpd
        affected_route_details.append({
            "route_id": ir["route_id"],
            "route_name": ir["route_name"],
            "corridor_code": ir["corridor_code"],
            "daily_volume_tonnes": ir["daily_volume_tonnes"],
            "loss_pct": ir["loss_pct"],
            "disrupted_tpd": lost_tpd,
            "total_disrupted_tonnes": round(lost_tpd * duration_days, 0),
            "baseline_risk_score": ir.get("composite_score") or 40.0,
        })

    # Compute baseline vs simulated plant metrics & check alternative route capacity
    affected_plants: List[Dict[str, Any]] = []
    total_disrupted_tonnes = 0.0
    total_supply_gap_tonnes = 0.0
    baseline_avg_risk_list = []
    simulated_avg_risk_list = []

    for pid, lost_tpd in plant_loss_tpd.items():
        pl = plants.get(pid)
        if not pl:
            continue
        base_stock = float(pl["stock_tonnes"])
        daily_cons = float(pl["daily_consumption_tonnes"])
        base_incoming = float(pl["incoming_tonnes"])
        base_days = round(base_stock / max(daily_cons, 1.0), 2)

        sim_incoming = max(0.0, base_incoming - lost_tpd)
        net_daily_drawdown = daily_cons - sim_incoming
        sim_stock_end = max(0.0, base_stock - net_daily_drawdown * duration_days)
        sim_days = round(sim_stock_end / max(daily_cons, 1.0), 2)

        disrupted_total = round(lost_tpd * duration_days, 0)
        supply_gap = round(max(0.0, (daily_cons - sim_incoming) * duration_days), 0)
        total_disrupted_tonnes += disrupted_total
        total_supply_gap_tonnes += supply_gap

        # Find spare capacity on non-impacted routes serving this plant
        impacted_rids = {ir["route_id"] for ir in impacted_routes}
        alt_routes = [
            r for r in routes
            if r["destination_id"] == pid and r["route_id"] not in impacted_rids
        ]
        spare_alt_tpd = round(
            sum(max(0.0, float(r["max_capacity_tonnes"]) - float(r["daily_volume_tonnes"])) for r in alt_routes),
            0,
        )

        # Estimate plant risk shift
        base_r_score = max(
            [float(r.get("composite_score") or 45.0) for r in routes if r["destination_id"] == pid],
            default=45.0,
        )
        inv_risk_shift = max(0.0, (base_days - sim_days) * 6.5)
        trans_shift = (lost_tpd / max(base_incoming, 1.0)) * 22.0
        sim_r_score = round(min(99.0, base_r_score + inv_risk_shift + trans_shift), 1)
        baseline_avg_risk_list.append(base_r_score)
        simulated_avg_risk_list.append(sim_r_score)

        affected_plants.append({
            "plant_id": pid,
            "plant_name": pl["name"],
            "state": pl["state"],
            "installed_capacity_mw": pl["installed_capacity_mw"],
            "daily_consumption_tonnes": daily_cons,
            "baseline_stock_tonnes": round(base_stock, 0),
            "baseline_coverage_days": base_days,
            "simulated_stock_tonnes": round(sim_stock_end, 0),
            "simulated_coverage_days": sim_days,
            "days_delta": round(sim_days - base_days, 2),
            "disrupted_daily_tonnes": lost_tpd,
            "total_disrupted_tonnes": disrupted_total,
            "expected_supply_gap_tonnes": supply_gap,
            "alternative_routes_available": len(alt_routes),
            "alternative_spare_capacity_tpd": spare_alt_tpd,
            "reroutable_pct": round(min(100.0, spare_alt_tpd / max(lost_tpd, 1.0) * 100.0), 1),
            "baseline_risk_score": base_r_score,
            "simulated_risk_score": sim_r_score,
            "simulated_risk_category": classify_score(sim_r_score, cfg["thresholds"]),
            "post_scenario_status": (
                "CRITICAL" if sim_days < th["critical_days"]
                else ("HIGH_RISK" if sim_days < th["high_days"]
                      else ("MODERATE" if sim_days < th["moderate_days"] else "HEALTHY"))
            ),
        })

    affected_plants.sort(key=lambda x: x["simulated_coverage_days"])

    base_avg_days = round(float(np.mean([p["baseline_coverage_days"] for p in affected_plants])), 2) if affected_plants else 0.0
    sim_avg_days = round(float(np.mean([p["simulated_coverage_days"] for p in affected_plants])), 2) if affected_plants else 0.0
    base_avg_risk = round(float(np.mean(baseline_avg_risk_list)), 1) if baseline_avg_risk_list else 0.0
    sim_avg_risk = round(float(np.mean(simulated_avg_risk_list)), 1) if simulated_avg_risk_list else 0.0

    mitigations = []
    for ap in affected_plants[:4]:
        if ap["alternative_spare_capacity_tpd"] > 0:
            mitigations.append(
                f"Divert up to {int(ap['alternative_spare_capacity_tpd']):,} t/day via {ap['alternative_routes_available']} "
                f"unaffected route(s) to {ap['plant_name']} (covers {ap['reroutable_pct']:.0f}% of disrupted inflow)."
            )
        else:
            mitigations.append(
                f"{ap['plant_name']} has 0 t/day spare contracted rail capacity — activate emergency spot coal linkage "
                f"or port-rail diversion to prevent stock falling to {ap['simulated_coverage_days']:.1f} days."
            )

    scen_id = f"SCN-{uuid.uuid4().hex[:8].upper()}"
    label = scenario_name or f"{scenario_type.replace('_', ' ').title()}: {target_label} ({int(duration_days)}d)"
    baseline_summary = {
        "affected_plants_count": len(affected_plants),
        "affected_routes_count": len(affected_route_details),
        "avg_inventory_days": base_avg_days,
        "avg_risk_score": base_avg_risk,
    }
    simulated_summary = {
        "total_disrupted_tonnes": round(total_disrupted_tonnes, 0),
        "total_supply_gap_tonnes": round(total_supply_gap_tonnes, 0),
        "avg_inventory_days": sim_avg_days,
        "avg_risk_score": sim_avg_risk,
        "plants_dropping_critical": len([p for p in affected_plants if p["post_scenario_status"] == "CRITICAL"]),
    }
    impact_delta = {
        "inventory_days_change": round(sim_avg_days - base_avg_days, 2),
        "risk_score_change": round(sim_avg_risk - base_avg_risk, 1),
        "total_disrupted_tonnes": round(total_disrupted_tonnes, 0),
        "total_supply_gap_tonnes": round(total_supply_gap_tonnes, 0),
    }

    params = {
        "scenario_type": scenario_type,
        "target_id": target_id,
        "target_label": target_label,
        "duration_days": duration_days,
        "disruption_pct": disruption_pct,
        "enso_index": enso_index,
        "iod_index": iod_index,
        "rainfall_anomaly": rainfall_anomaly,
        "temperature_anomaly": temperature_anomaly,
    }

    db.execute(
        """INSERT INTO scenario_results
        (scenario_id, scenario_name, scenario_type, target_entity_type, target_entity_id,
         parameters_json, baseline_summary_json, simulated_summary_json, impact_delta_json,
         affected_plants_json, mitigation_plan_json, created_at, data_classification)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '5_SCENARIO_ASSUMPTION')""",
        (
            scen_id, label, scenario_type, target_entity_type, target_id,
            json.dumps(params), json.dumps(baseline_summary), json.dumps(simulated_summary),
            json.dumps(impact_delta), json.dumps(affected_plants), json.dumps(mitigations),
            datetime.now(timezone.utc).isoformat(),
        ),
    )

    return {
        "scenario_id": scen_id,
        "scenario_name": label,
        "parameters": params,
        "baseline": baseline_summary,
        "simulated": simulated_summary,
        "difference": impact_delta,
        "affected_routes": affected_route_details,
        "affected_plants": affected_plants,
        "climate_ml_details": climate_ml_details[:10],
        "mitigation_recommendations": mitigations,
        "assumptions": [
            f"Disruption sustained over {duration_days:.0f} consecutive days at {disruption_pct:.0f}% flow reduction (or ML-derived climate loss).",
            "Plant daily coal burn remains constant at baseline CEA-aligned daily consumption rate.",
            "Alternative spare capacity is capped at (max_capacity_tonnes - current_daily_volume_tonnes) of unaffected routes.",
        ],
        "data_classification": "5_SCENARIO_ASSUMPTION",
    }


def list_saved_scenarios(db: Optional[DatabaseManager] = None) -> List[Dict[str, Any]]:
    db = db or get_db()
    rows = db.query_all("SELECT * FROM scenario_results ORDER BY created_at DESC LIMIT 20")
    out = []
    for r in rows:
        out.append({
            "scenario_id": r["scenario_id"],
            "scenario_name": r["scenario_name"],
            "scenario_type": r["scenario_type"],
            "target_entity_type": r["target_entity_type"],
            "target_entity_id": r["target_entity_id"],
            "parameters": json.loads(r["parameters_json"]),
            "baseline": json.loads(r["baseline_summary_json"]),
            "simulated": json.loads(r["simulated_summary_json"]),
            "difference": json.loads(r["impact_delta_json"]),
            "affected_plants": json.loads(r["affected_plants_json"]),
            "mitigation_recommendations": json.loads(r["mitigation_plan_json"]),
            "created_at": r["created_at"],
        })
    return out
