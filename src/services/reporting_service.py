"""
reporting_service.py
Generates structured CSV and multi-page analytical PDF reports for all 7 required domains:
Power plant risk, Mine dispatch, Port import, Railway corridor risk,
Supply-chain vulnerability, Climate exposure, and Scenario comparison.
"""

import csv
import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

from src.db.database import DatabaseManager, get_db
from src.services.climate_service import get_climate_intelligence
from src.services.risk_engine import get_risk_analysis_overview
from src.services.scenario_simulator import list_saved_scenarios
from src.services.supply_chain_service import (
    get_coal_origins_data,
    get_power_plants_data,
    get_transportation_analytics,
)

REPORT_TYPES = {
    "power_plant_risk": {
        "title": "Power Plant Coal Inventory & Supply Risk Report",
        "methodology": "Evaluates plant coal stock coverage (Available Stock / Daily Burn), supply gap, and maximum single-supplier concentration.",
    },
    "mine_dispatch": {
        "title": "Coal Mine Production & Dispatch Report",
        "methodology": "Summarizes coalfield capacities, daily dispatch throughput, rail loading points, and connected thermal plant allocations.",
    },
    "port_import": {
        "title": "Port Coal Import & Congestion Report",
        "methodology": "Tracks East & West coast port handling capacities, import volumes, congestion indices, and inland rail connections.",
    },
    "corridor_risk": {
        "title": "Railway Corridor Performance & Bottleneck Report",
        "methodology": "Ranks freight corridors by operational impact, transit delays, on-time %, capacity utilization, and composite risk score.",
    },
    "supply_chain_vulnerability": {
        "title": "End-to-End Supply Chain Vulnerability Report",
        "methodology": "Integrates 6-dimension weighted risk scoring (Climate 20%, Transport 20%, Inventory 25%, Supplier 15%, Demand 10%, Redundancy 10%).",
    },
    "climate_exposure": {
        "title": "ENSO / IOD Climate Exposure & Corridor Risk Report",
        "methodology": "Connects ENSO/IOD indicators with regional rainfall/temperature anomalies and XGBoost railway corridor hazard probabilities.",
    },
    "scenario_comparison": {
        "title": "What-If Disruption Scenario Comparison Report",
        "methodology": "Compares saved disruption simulations across inventory depletion, disrupted coal tonnage, and risk score shifts.",
    },
}


def build_report_dataset(
    report_type: str,
    state_filter: Optional[str] = None,
    db: Optional[DatabaseManager] = None,
) -> Dict[str, Any]:
    db = db or get_db()
    if report_type not in REPORT_TYPES:
        raise ValueError(f"Unknown report_type: {report_type}")

    meta = REPORT_TYPES[report_type]
    rows: List[Dict[str, Any]] = []
    findings: List[str] = []
    chart_labels: List[str] = []
    chart_values: List[float] = []
    chart_title = meta["title"]

    if report_type == "power_plant_risk":
        data = get_power_plants_data(db=db)["plants"]
        if state_filter and state_filter != "ALL":
            data = [d for d in data if state_filter in d["state"]]
        for d in data:
            rows.append({
                "Plant ID": d["plant_id"],
                "Plant Name": d["name"],
                "State": d["state"],
                "Capacity (MW)": int(d["installed_capacity_mw"]),
                "Daily Burn (t)": int(d["daily_consumption_tonnes"]),
                "Stock (t)": int(d["stock_tonnes"]),
                "Coverage (Days)": d["computed_coverage_days"],
                "Status": d["dynamic_status"],
                "Top Supplier %": d["max_supplier_dependency_pct"],
                "Max Corridor Risk": d["max_corridor_risk"],
            })
        crit = [r for r in rows if r["Status"] in ("CRITICAL", "HIGH_RISK")]
        findings = [
            f"Total monitored thermal stations in scope: {len(rows)}.",
            f"Stations below high-risk stock buffer: {len(crit)}.",
            f"Lowest coverage: {rows[0]['Plant Name']} ({rows[0]['Coverage (Days)']} days)." if rows else "No plant records match filter.",
        ]
        chart_labels = [r["Plant Name"][:22] for r in rows[:10]]
        chart_values = [float(r["Coverage (Days)"]) for r in rows[:10]]
        chart_title = "Plant Coal Inventory Coverage (Days)"

    elif report_type == "mine_dispatch":
        mines = get_coal_origins_data(db=db)["mines"]
        if state_filter and state_filter != "ALL":
            mines = [m for m in mines if state_filter in m["state"]]
        for m in mines:
            rows.append({
                "Mine ID": m["mine_id"],
                "Coalfield": m["coalfield"],
                "State": m["state"],
                "Operator": m["operator"],
                "Capacity (MTPA)": m["production_capacity_mtpa"],
                "Actual Prod (MTPA)": m["actual_production_mtpa"],
                "Daily Dispatch (t)": int(m["daily_dispatch_tonnes"]),
                "Connected Plants": len(m["connected_plants"]),
                "Status": m["supplier_status"],
            })
        findings = [
            f"Coal origin basins analyzed: {len(rows)}.",
            f"Combined daily dispatch capacity: {sum(r['Daily Dispatch (t)'] for r in rows):,} tonnes/day.",
        ]
        chart_labels = [r["Coalfield"] for r in rows]
        chart_values = [float(r["Daily Dispatch (t)"]) / 1000.0 for r in rows]
        chart_title = "Coalfield Daily Dispatch (Thousand Tonnes/Day)"

    elif report_type == "port_import":
        ports = get_coal_origins_data(db=db)["ports"]
        if state_filter and state_filter != "ALL":
            ports = [p for p in ports if state_filter in p["state"]]
        for p in ports:
            rows.append({
                "Port ID": p["port_id"],
                "Port Name": p["name"],
                "State": p["state"],
                "Coast": p["coast"],
                "Capacity (MTPA)": p["handling_capacity_mtpa"],
                "Import Vol (MTPA)": p["import_volume_mtpa"],
                "Utilization %": p["utilization_pct"],
                "Congestion Idx": p["congestion_index"],
                "Origins": ", ".join(p["import_origins"]),
            })
        findings = [
            f"Import terminals evaluated: {len(rows)}.",
            f"Aggregate import throughput: {round(sum(r['Import Vol (MTPA)'] for r in rows), 1)} MTPA.",
        ]
        chart_labels = [r["Port Name"].replace(" Coal Terminal", "")[:20] for r in rows]
        chart_values = [float(r["Import Vol (MTPA)"]) for r in rows]
        chart_title = "Port Coal Import Volume (MTPA)"

    elif report_type == "corridor_risk":
        trans = get_transportation_analytics(db=db)["routes"]
        if state_filter and state_filter != "ALL":
            trans = [t for t in trans if state_filter in (t.get("destination_state") or "")]
        for t in trans:
            rows.append({
                "Route ID": t["route_id"],
                "Corridor": t["corridor_code"],
                "Mode": t["transport_mode"],
                "Distance (km)": t["distance_km"],
                "Transit (h)": t["estimated_transit_hours"],
                "Avg Delay (h)": t["avg_delay_hours"],
                "On-Time %": t["on_time_pct"],
                "Daily Vol (t)": int(t["daily_volume_tonnes"]),
                "Risk Score": t["composite_score"],
                "Category": t["risk_category"],
            })
        findings = [
            f"Transportation corridors analyzed: {len(rows)}.",
            f"High/Critical risk corridors: {len([r for r in rows if r['Category'] in ('HIGH', 'CRITICAL')])}.",
        ]
        chart_labels = [r["Corridor"] for r in rows[:10]]
        chart_values = [float(r["Risk Score"] or 0) for r in rows[:10]]
        chart_title = "Top Corridor Composite Risk Scores (0-100)"

    elif report_type == "supply_chain_vulnerability":
        risk_ov = get_risk_analysis_overview(db=db)["routes"]
        if state_filter and state_filter != "ALL":
            risk_ov = [r for r in risk_ov if state_filter in (r.get("plant_state") or "")]
        for r in risk_ov:
            rows.append({
                "Route ID": r["route_id"],
                "Plant": r["plant_name"],
                "Climate": r["climate_risk"],
                "Transport": r["transport_risk"],
                "Inventory": r["inventory_risk"],
                "Supplier Dep": r["supplier_dependency_risk"],
                "Demand": r["demand_pressure_risk"],
                "Composite": r["composite_score"],
                "Category": r["risk_category"],
                "Completeness %": r["data_completeness_pct"],
            })
        findings = [
            f"Evaluated supply links: {len(rows)}.",
            f"Average composite vulnerability: {round(sum(r['Composite'] for r in rows) / max(len(rows), 1), 1)}/100.",
        ]
        chart_labels = [r["Route ID"][:16] for r in rows[:10]]
        chart_values = [float(r["Composite"]) for r in rows[:10]]
        chart_title = "Supply Link Composite Vulnerability (0-100)"

    elif report_type == "climate_exposure":
        clim = get_climate_intelligence(db=db)["regional_exposure"]
        if state_filter and state_filter != "ALL":
            clim = [c for c in clim if state_filter in c["state"]]
        for c in clim:
            rows.append({
                "Region": c["region_name"],
                "State": c["state"],
                "Period": c["period"],
                "Source": c["source"],
                "Monthly Rainfall (mm)": c["rainfall_mm"],
                "Rain Anomaly (sd)": c["rainfall_anomaly_sigma"],
                "Temp (C)": c["temperature_c"],
                "Flood Exposure": c["flood_exposure_idx"],
                "Heatwave Exposure": c["heatwave_exposure_idx"],
                "Cyclone Port Exp": c["cyclone_port_exposure_idx"] if c["cyclone_port_exposure_idx"] is not None else "Unavailable",
                "ML Corridor Risk %": c["avg_ml_corridor_risk_pct"] or "N/A",
            })
        findings = [
            f"Climate regions monitored: {len(rows)}.",
            "Weather: monthly ERA5 reanalysis against 1991–2020 same-month baseline. Flood/heat values are proxies, not official hazard alerts.",
            "ENSO/IOD indicators modulate regional hazard exposure rather than proving isolated disruptions.",
        ]
        chart_labels = [r["Region"][:18] for r in rows]
        chart_values = [float(r["Flood Exposure"]) * 100.0 for r in rows]
        chart_title = "Regional Flood Exposure Index (%)"

    elif report_type == "scenario_comparison":
        scenarios = list_saved_scenarios(db=db)
        for s in scenarios:
            rows.append({
                "Scenario ID": s["scenario_id"],
                "Name": s["scenario_name"][:36],
                "Type": s["scenario_type"],
                "Target": s["target_entity_id"],
                "Affected Plants": s["baseline"]["affected_plants_count"],
                "Disrupted Tonnes": int(s["simulated"]["total_disrupted_tonnes"]),
                "Supply Gap (t)": int(s["simulated"]["total_supply_gap_tonnes"]),
                "Inv Days Delta": s["difference"]["inventory_days_change"],
                "Risk Score Delta": s["difference"]["risk_score_change"],
            })
        findings = [
            f"Saved simulation scenarios compared: {len(rows)}.",
            "All scenario outputs reflect explicit relational assumptions (Classification: 5_SCENARIO_ASSUMPTION).",
        ]
        chart_labels = [r["Scenario ID"] for r in rows[:8]]
        chart_values = [float(r["Disrupted Tonnes"]) / 1000.0 for r in rows[:8]]
        chart_title = "Disrupted Coal Volume by Scenario (Thousand Tonnes)"

    return {
        "report_type": report_type,
        "title": meta["title"],
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "applied_filters": {"state": state_filter or "ALL"},
        "data_coverage": f"{len(rows)} records in scope (Mixed Public Reference & Demonstration Datasets)",
        "main_findings": findings,
        "methodology": meta["methodology"],
        "limitations": (
            "Coalfield/port/plant coordinates and installed MW reflect public reference profiles. "
            "Operational daily stocks, rake delays, and illustrative supplier allocations represent demonstration data "
            "and must not be treated as live CEA/FOIS operational telemetry."
        ),
        "chart": {"title": chart_title, "labels": chart_labels, "values": chart_values},
        "rows": rows,
    }


def export_report_csv(report_type: str, state_filter: Optional[str] = None, db: Optional[DatabaseManager] = None) -> Tuple[str, str]:
    payload = build_report_dataset(report_type, state_filter=state_filter, db=db)
    buf = io.StringIO()
    buf.write(f"# RailENSO Intelligence — {payload['title']}\n")
    buf.write(f"# Generated: {payload['generated_at']} | Filter State: {payload['applied_filters']['state']}\n")
    buf.write(f"# Data Coverage: {payload['data_coverage']}\n")
    buf.write(f"# Limitations: {payload['limitations']}\n")

    rows = payload["rows"]
    if rows:
        writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    else:
        buf.write("No records matching filter.\n")

    filename = f"railenso_{report_type}.csv"
    return filename, buf.getvalue()


def export_report_pdf(report_type: str, state_filter: Optional[str] = None, db: Optional[DatabaseManager] = None) -> Tuple[str, bytes]:
    payload = build_report_dataset(report_type, state_filter=state_filter, db=db)
    buf = io.BytesIO()

    with PdfPages(buf) as pdf:
        # Page 1: Executive Summary & Chart
        fig = plt.figure(figsize=(11, 8.5), facecolor="#0B1017")
        fig.text(0.05, 0.93, "RAILENSO INTELLIGENCE", color="#D98B36", fontsize=11, fontweight="bold")
        fig.text(0.05, 0.89, payload["title"], color="#EDF2F7", fontsize=17, fontweight="bold")
        fig.text(
            0.05, 0.85,
            f"Generated: {payload['generated_at']}   |   Filter (State): {payload['applied_filters']['state']}   |   Coverage: {payload['data_coverage']}",
            color="#91A0AF", fontsize=9,
        )

        # Findings block
        y_pos = 0.79
        fig.text(0.05, y_pos, "MAIN FINDINGS", color="#4C9BD6", fontsize=10, fontweight="bold")
        for f_txt in payload["main_findings"]:
            y_pos -= 0.03
            fig.text(0.06, y_pos, f"• {f_txt}", color="#EDF2F7", fontsize=9.5)

        # Analytical Chart
        labels = payload["chart"]["labels"]
        vals = payload["chart"]["values"]
        if labels and vals:
            ax = fig.add_axes([0.18, 0.25, 0.76, 0.40], facecolor="#151F2B")
            y_idx = range(len(labels))
            ax.barh(list(y_idx), vals, color="#D98B36", edgecolor="#EDF2F7", linewidth=0.4)
            ax.set_yticks(list(y_idx))
            ax.set_yticklabels(labels, color="#EDF2F7", fontsize=8)
            ax.invert_yaxis()
            ax.tick_params(axis="x", colors="#91A0AF", labelsize=8)
            ax.set_title(payload["chart"]["title"], color="#EDF2F7", fontsize=11, pad=10)
            for spine in ax.spines.values():
                spine.set_color("#2C3E50")

        # Methodology & Limitations footer
        fig.text(0.05, 0.14, "METHODOLOGY", color="#46B783", fontsize=9, fontweight="bold")
        fig.text(0.05, 0.11, payload["methodology"], color="#CBD5E1", fontsize=8, wrap=True)
        fig.text(0.05, 0.06, "LIMITATIONS & DATA PROVENANCE", color="#EAB54D", fontsize=9, fontweight="bold")
        fig.text(0.05, 0.025, payload["limitations"], color="#91A0AF", fontsize=7.5, wrap=True)

        pdf.savefig(fig, facecolor=fig.get_facecolor())
        plt.close(fig)

        # Page 2: Structured Table (if rows exist)
        rows = payload["rows"]
        if rows:
            fig_tbl = plt.figure(figsize=(11, 8.5), facecolor="#0B1017")
            fig_tbl.text(0.05, 0.94, f"{payload['title']} — Data Schedule (Top 22 Rows)", color="#EDF2F7", fontsize=13, fontweight="bold")
            ax_t = fig_tbl.add_axes([0.04, 0.06, 0.92, 0.84])
            ax_t.axis("off")

            subset = rows[:22]
            cols = list(subset[0].keys())
            cell_text = [[str(r.get(c, ""))[:24] for c in cols] for r in subset]
            table = ax_t.table(cellText=cell_text, colLabels=cols, loc="upper center", cellLoc="left")
            table.auto_set_font_size(False)
            table.set_fontsize(7.2)
            table.scale(1.0, 1.45)
            for (row_i, col_i), cell in table.get_celld().items():
                cell.set_edgecolor("#263545")
                if row_i == 0:
                    cell.set_facecolor("#1C2936")
                    cell.set_text_props(color="#D98B36", fontweight="bold")
                else:
                    cell.set_facecolor("#151F2B" if row_i % 2 else "#101823")
                    cell.set_text_props(color="#EDF2F7")

            pdf.savefig(fig_tbl, facecolor=fig_tbl.get_facecolor())
            plt.close(fig_tbl)

    buf.seek(0)
    return f"railenso_{report_type}.pdf", buf.getvalue()
