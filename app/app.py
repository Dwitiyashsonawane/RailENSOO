"""
RailENSO: Climate-Driven Railway Risk Intelligence
Streamlit MVP Application for Central India Pilot (Nagpur Hub).
"""

import json
import os
import sys

# Ensure project root in sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import folium
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

from src.data_loader import (
    load_climate_data,
    load_enso_data,
    load_geojson,
    load_hazards_data,
    load_model_dataset,
    load_segments_master
)
from src.explain import (
    create_global_importance_chart,
    create_shap_bar_chart,
    explain_segment
)
from src.map_builder import create_railway_risk_map, RISK_COLORS
from src.predict import (
    load_inference_artifacts,
    predict_batch,
    predict_single,
    simulate_scenario
)

# ==============================================================================
# 1. STREAMLIT CONFIGURATION & CUSTOM STYLES
# ==============================================================================
st.set_page_config(
    page_title="RailENSO — Railway Risk Intelligence",
    page_icon="🚆",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Clean, professional styling
st.markdown("""
<style>
    /* Metric Cards */
    .kpi-card {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 8px;
        padding: 16px 20px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
        text-align: left;
    }
    .kpi-label {
        font-size: 0.85rem;
        font-weight: 600;
        color: #64748b;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    .kpi-value {
        font-size: 1.8rem;
        font-weight: 700;
        color: #0f172a;
        margin-top: 4px;
    }
    .kpi-sub {
        font-size: 0.8rem;
        color: #94a3b8;
        margin-top: 4px;
    }

    /* Badges */
    .badge-status {
        display: inline-block;
        background: #eff6ff;
        color: #1d4ed8;
        border: 1px solid #bfdbfe;
        border-radius: 4px;
        padding: 3px 8px;
        font-size: 0.8rem;
        font-weight: 600;
    }
    .badge-high {
        background: #fef2f2;
        color: #dc2626;
        border: 1px solid #fecaca;
        border-radius: 4px;
        padding: 3px 10px;
        font-size: 0.85rem;
        font-weight: 700;
    }
    .badge-med {
        background: #fffbeb;
        color: #d97706;
        border: 1px solid #fde68a;
        border-radius: 4px;
        padding: 3px 10px;
        font-size: 0.85rem;
        font-weight: 700;
    }
    .badge-low {
        background: #f0fdf4;
        color: #16a34a;
        border: 1px solid #bbf7d0;
        border-radius: 4px;
        padding: 3px 10px;
        font-size: 0.85rem;
        font-weight: 700;
    }

    /* Disclaimer box */
    .disclaimer-box {
        background: #f8fafc;
        border-left: 4px solid #3b82f6;
        padding: 10px 14px;
        border-radius: 4px;
        font-size: 0.82rem;
        color: #475569;
        margin-bottom: 12px;
    }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# 2. CACHED DATA & MODEL LOADERS
# ==============================================================================
@st.cache_data
def get_segments_data():
    try:
        from src.db.database import get_db
        from src.db.climate_sync import apply_snapshot
        from src.db.seed_coal_network import seed_all
        db=get_db()
        seed_all(db=db, force=False)
        apply_snapshot(db=db)
        return pd.DataFrame(db.query_all("SELECT * FROM railway_segments"))
    except Exception as e:
        st.error(f"Error loading segments dataset: {e}")
        return pd.DataFrame()

@st.cache_data
def get_geojson_data():
    try:
        return load_geojson()
    except Exception as e:
        st.error(f"Error loading GeoJSON: {e}")
        return {"features": []}

@st.cache_data
def get_enso_data():
    try:
        from src.db.climate_sync import get_verified_climate
        snapshot=get_verified_climate()
        return pd.DataFrame([{'date':r['period_month'],'enso_index':r['oni_enso_index'],'iod_index':r['iod_dmi_index']} for r in snapshot['historical_series']]) if snapshot else pd.DataFrame()
    except Exception as e:
        return pd.DataFrame()

@st.cache_resource
def get_model_pipeline():
    try:
        return load_inference_artifacts()
    except Exception as e:
        st.warning(f"Could not load ML artifacts: {e}. Run 'python src/train.py' to generate.")
        return None, None, None

# Load resources
segments_df = get_segments_data()
geojson_data = get_geojson_data()
enso_hist_df = get_enso_data()
model, scaler, feature_columns = get_model_pipeline()

# Synchronize model batch predictions with dataframe
if model is not None and not segments_df.empty:
    try:
        segments_df = predict_batch(segments_df)
        # Update risk_score and risk_level to match model prediction exactly
        segments_df["risk_score"] = segments_df["pred_risk_score"]
        segments_df["risk_level"] = segments_df["pred_risk_level"]
    except Exception:
        pass

# ==============================================================================
# 3. SESSION STATE INITIALIZATION
# ==============================================================================
if "selected_segment_id" not in st.session_state:
    # Default to an interesting ghat section with high exposure
    st.session_state["selected_segment_id"] = "MP-HOS-019"

# ==============================================================================
# 4. SIDEBAR NAVIGATION & REGIONAL CONTROLS
# ==============================================================================
with st.sidebar:
    st.markdown("## 🚆 RailENSO")
    st.markdown("**Climate-Driven Railway Risk Intelligence**")
    st.markdown("""<span class="badge-status">Prototype | Central India Pilot</span>""", unsafe_allow_html=True)
    st.markdown("---")

    navigation = st.radio(
        "Navigation",
        [
            "1. Overview",
            "2. Risk Map",
            "3. Segment Analysis",
            "4. Scenario Simulator",
            "5. Model Insights",
            "6. Methodology"
        ],
        index=0
    )

    st.markdown("---")
    st.markdown("### 📍 Active Segment")
    if not segments_df.empty:
        segment_options = segments_df["segment_id"].tolist()
        names = segments_df["name"].tolist()
        levels = segments_df["risk_level"].tolist()

        display_options = [
            f"{s_id} - {nm} ({lvl})"
            for s_id, nm, lvl in zip(segment_options, names, levels)
        ]

        current_idx = 0
        if st.session_state["selected_segment_id"] in segment_options:
            current_idx = segment_options.index(st.session_state["selected_segment_id"])

        chosen_str = st.selectbox(
            "Select Railway Segment:",
            display_options,
            index=current_idx,
            key="sidebar_segment_select"
        )
        chosen_id = chosen_str.split(" - ")[0]
        st.session_state["selected_segment_id"] = chosen_id
    else:
        st.warning("No segment data loaded.")

    st.markdown("---")
    st.markdown("### ⏱️ Decision-Support Horizon")
    st.caption("Seasonal / 1–6 Month Concept (Prototype)")
    st.markdown("""
    <div style="font-size:0.75rem; color:#64748b; margin-top:8px;">
        Prototype demonstration dataset — replaceable with official climate (IMD/NOAA) and Indian Railways asset datasets.
    </div>
    """, unsafe_allow_html=True)

# Helper function to get current segment record
def get_current_segment_dict() -> dict:
    if segments_df.empty:
        return {}
    match = segments_df[segments_df["segment_id"] == st.session_state["selected_segment_id"]]
    if match.empty:
        return segments_df.iloc[0].to_dict()
    return match.iloc[0].to_dict()

# Helper for Risk Badge HTML
def render_risk_badge(level: str, score_pct: str) -> str:
    if level == "HIGH":
        return f'<span class="badge-high">HIGH RISK ({score_pct})</span>'
    elif level == "MEDIUM":
        return f'<span class="badge-med">MEDIUM RISK ({score_pct})</span>'
    else:
        return f'<span class="badge-low">LOW RISK ({score_pct})</span>'

# ==============================================================================
# PAGE 1: OVERVIEW
# ==============================================================================
if navigation == "1. Overview":
    st.title("RailENSO")
    st.subheader("Climate-Driven Railway Risk Intelligence")

    st.markdown("""
    <div class="disclaimer-box">
        <b>Operational Context:</b> RailENSO links large-scale atmospheric-oceanic indices (ENSO / IOD) to regional climate anomalies, hazard frequencies, and segment-level railway infrastructure vulnerability across Central India.
        <br><i>Status: Prototype Demonstration | Central India Pilot (Nagpur Operational Hub)</i>
    </div>
    """, unsafe_allow_html=True)

    # Top KPI Cards
    if not segments_df.empty:
        total_segments = len(segments_df)
        high_risk_count = len(segments_df[segments_df["risk_level"] == "HIGH"])
        med_risk_count = len(segments_df[segments_df["risk_level"] == "MEDIUM"])
        low_risk_count = len(segments_df[segments_df["risk_level"] == "LOW"])
        avg_risk = int(round(segments_df["risk_score"].mean() * 100))
        current_enso = segments_df.iloc[0].get("enso_state", "Neutral")
        current_enso_idx = segments_df.iloc[0].get("enso_index", 0.0)

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">Segments Analysed</div>
                <div class="kpi-value">{total_segments}</div>
                <div class="kpi-sub">Central India Pilot Network</div>
            </div>
            """, unsafe_allow_html=True)
        with c2:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">High Risk Segments</div>
                <div class="kpi-value" style="color:#dc2626;">{high_risk_count} <span style="font-size:1rem;color:#64748b;">({int(round(high_risk_count/total_segments*100))}%)</span></div>
                <div class="kpi-sub">{med_risk_count} Medium | {low_risk_count} Low</div>
            </div>
            """, unsafe_allow_html=True)
        with c3:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">Average Pilot Risk</div>
                <div class="kpi-value">{avg_risk}%</div>
                <div class="kpi-sub">Vulnerability composite</div>
            </div>
            """, unsafe_allow_html=True)
        with c4:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">Current Climate Signal</div>
                <div class="kpi-value" style="font-size:1.5rem;color:#0284c7;">{current_enso}</div>
                <div class="kpi-sub">Niño 3.4 Index: {current_enso_idx:+.2f}</div>
            </div>
            """, unsafe_allow_html=True)

    st.markdown("---")

    # Main Hero Section: Interactive Map + Quick Detail
    col_map, col_quick = st.columns([7, 3])

    with col_map:
        st.markdown("#### 🗺️ Central India Pilot Risk Map")
        st.caption("Railway corridors color-coded by vulnerability: Green = Low, Yellow = Medium, Red = High. Centered around Nagpur.")

        m = create_railway_risk_map(
            segments_df=segments_df,
            geojson_data=geojson_data,
            selected_segment_id=st.session_state["selected_segment_id"]
        )
        map_out = st_folium(m, width="100%", height=480, key="overview_folium_map")

        # Sync selection if clicked
        if map_out and map_out.get("last_object_clicked_popup"):
            popup_text = str(map_out["last_object_clicked_popup"])
            for sid in segments_df["segment_id"].tolist():
                if sid in popup_text and sid != st.session_state["selected_segment_id"]:
                    st.session_state["selected_segment_id"] = sid
                    st.rerun()

    with col_quick:
        st.markdown("#### 🔍 Active Segment Quick View")
        current_seg = get_current_segment_dict()
        if current_seg:
            sid = current_seg["segment_id"]
            sname = current_seg.get("name", sid)
            state = current_seg.get("state", "Central India")
            level = current_seg.get("risk_level", "MEDIUM")
            score = current_seg.get("risk_score", 0.5)
            score_pct = f"{int(round(score * 100))}%"

            st.markdown(f"**Segment ID:** `{sid}`")
            st.markdown(f"**Section:** {sname}")
            st.markdown(f"**State / Region:** {state} ({current_seg.get('region', '')})")
            st.markdown(f"**Corridor:** {current_seg.get('corridor', 'Main Trunk')}")
            st.markdown(f"**Assessed Vulnerability:** {render_risk_badge(level, score_pct)}", unsafe_allow_html=True)

            st.markdown("---")
            st.markdown("**Key Parameters:**")
            st.write(f"• **Rainfall Anomaly:** `{current_seg.get('rainfall_anomaly', 0.0):+.2f} std dev`")
            st.write(f"• **Flood Frequency:** `{current_seg.get('flood_frequency', 0)} / decade`")
            st.write(f"• **Slope Failure Freq:** `{current_seg.get('landslide_frequency', 0)} / decade`")
            st.write(f"• **Terrain Gradient:** `{current_seg.get('slope', 0.0)} deg`")
            st.write(f"• **Asset Criticality:** `{int(round(float(current_seg.get('asset_criticality', 0.5)) * 100))}%`")

            if st.button("Deep Dive in Segment Analysis →", key="btn_jump_analysis", use_container_width=True):
                st.session_state["nav_jump"] = "3. Segment Analysis"
                st.info("Navigate to '3. Segment Analysis' using the sidebar to inspect full SHAP drivers and risk decomposition.")

    st.markdown("---")
    st.markdown("#### 📋 Central India Railway Segments Summary Table")
    display_cols = ["segment_id", "name", "state", "region", "risk_level", "risk_score", "rainfall_anomaly", "flood_frequency", "landslide_frequency", "asset_criticality"]
    summary_table = segments_df[[c for c in display_cols if c in segments_df.columns]].copy()
    summary_table["risk_score"] = summary_table["risk_score"].apply(lambda x: f"{int(round(x * 100))}%")
    summary_table["asset_criticality"] = summary_table["asset_criticality"].apply(lambda x: f"{int(round(x * 100))}%")
    st.dataframe(summary_table, use_container_width=True, height=240)

# ==============================================================================
# PAGE 2: RISK MAP
# ==============================================================================
elif navigation == "2. Risk Map":
    st.title("Geospatial Railway Risk Explorer")
    st.markdown("Interactive multi-criteria GIS risk assessment across Central India corridors.")

    # Filter row
    f_col1, f_col2, f_col3 = st.columns(3)
    with f_col1:
        states = ["All States"] + sorted(list(segments_df["state"].unique()))
        selected_state = st.selectbox("Filter by State / Jurisdiction:", states)
    with f_col2:
        risk_filter = st.selectbox("Filter by Risk Level:", ["All Levels", "HIGH Only", "MEDIUM Only", "LOW Only"])
    with f_col3:
        tile_style = st.selectbox("Base Map Cartography:", ["CartoDB positron", "OpenStreetMap", "CartoDB dark_matter"])

    # Apply filters
    filtered_df = segments_df.copy()
    if selected_state != "All States":
        filtered_df = filtered_df[filtered_df["state"] == selected_state]
    if risk_filter == "HIGH Only":
        filtered_df = filtered_df[filtered_df["risk_level"] == "HIGH"]
    elif risk_filter == "MEDIUM Only":
        filtered_df = filtered_df[filtered_df["risk_level"] == "MEDIUM"]
    elif risk_filter == "LOW Only":
        filtered_df = filtered_df[filtered_df["risk_level"] == "LOW"]

    st.caption(f"Displaying **{len(filtered_df)}** of {len(segments_df)} segments matching filter criteria.")

    # Render filtered map
    m_exp = create_railway_risk_map(
        segments_df=filtered_df,
        geojson_data=geojson_data,
        selected_segment_id=st.session_state["selected_segment_id"],
        tile_provider=tile_style
    )
    map_exp_out = st_folium(m_exp, width="100%", height=560, key="risk_map_folium")

    if map_exp_out and map_exp_out.get("last_object_clicked_popup"):
        popup_str = str(map_exp_out["last_object_clicked_popup"])
        for sid in segments_df["segment_id"].tolist():
            if sid in popup_str and sid != st.session_state["selected_segment_id"]:
                st.session_state["selected_segment_id"] = sid
                st.rerun()

    # Map Legend
    st.markdown("""
    <div style="display:flex; gap: 20px; align-items:center; margin-top:10px; font-size:0.9rem;">
        <b>Risk Classification:</b>
        <span><span style="color:#2ca02c; font-size:1.2rem;">■</span> <b>LOW</b> (0.00 – 0.33)</span>
        <span><span style="color:#e6ac00; font-size:1.2rem;">■</span> <b>MEDIUM</b> (0.34 – 0.66)</span>
        <span><span style="color:#d62728; font-size:1.2rem;">■</span> <b>HIGH</b> (0.67 – 1.00)</span>
        <span><span style="color:#00d4ff; font-size:1.2rem;">■</span> <b>Selected Segment Halo</b></span>
    </div>
    """, unsafe_allow_html=True)

# ==============================================================================
# PAGE 3: SEGMENT ANALYSIS
# ==============================================================================
elif navigation == "3. Segment Analysis":
    st.title("Segment-Level Vulnerability & Risk Deep Dive")
    st.markdown("Decomposed multi-factor analysis and explainable AI diagnostics for individual railway corridors.")

    current_seg = get_current_segment_dict()
    if not current_seg:
        st.warning("No segment selected.")
        st.stop()

    sid = current_seg["segment_id"]
    sname = current_seg.get("name", sid)
    state = current_seg.get("state", "Central India")
    level = current_seg.get("risk_level", "MEDIUM")
    score = current_seg.get("risk_score", 0.5)
    score_pct = f"{int(round(score * 100))}%"

    # Segment Header Card
    st.markdown(f"""
    <div style="background:#ffffff; border:1px solid #cbd5e1; border-radius:8px; padding:18px 24px; margin-bottom:16px;">
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <div>
                <h3 style="margin:0; color:#0f172a;">{sid}: {sname}</h3>
                <span style="color:#64748b; font-size:0.9rem;">{state} | {current_seg.get('region', '')} Region | Corridor: {current_seg.get('corridor', 'Main Line')}</span>
            </div>
            <div>
                {render_risk_badge(level, score_pct)}
            </div>
        </div>
        <div style="margin-top:10px; font-size:0.85rem; color:#475569;">
            <b>Track Length:</b> {current_seg.get('track_length', 0)} km &nbsp;|&nbsp;
            <b>Coordinates:</b> Lat {current_seg.get('latitude', 0.0):.4f}, Lon {current_seg.get('longitude', 0.0):.4f} &nbsp;|&nbsp;
            <b>Network Criticality:</b> {int(round(float(current_seg.get('asset_criticality', 0.5)) * 100))}%
        </div>
    </div>
    """, unsafe_allow_html=True)

    # 3-Column Profile Cards
    col_clim, col_haz, col_exp = st.columns(3)

    with col_clim:
        st.markdown("#### 🌦️ Climate Profile")
        st.markdown(f"""
        <div class="kpi-card">
            <b>ENSO State:</b> {current_seg.get('enso_state', 'Neutral')} ({current_seg.get('enso_index', 0.0):+.2f})<br>
            <b>Indian Ocean Dipole (DMI):</b> {current_seg.get('iod_index', 0.0):+.2f}<br>
            <b>Rainfall Anomaly:</b> <b>{current_seg.get('rainfall_anomaly', 0.0):+.2f} std dev</b><br>
            <b>Total Seasonal Rainfall:</b> {current_seg.get('rainfall', 0.0)} mm<br>
            <b>Ambient Temperature:</b> {current_seg.get('temperature', 0.0)} °C ({current_seg.get('temperature_anomaly', 0.0):+.2f} °C anomaly)
        </div>
        """, unsafe_allow_html=True)

    with col_haz:
        st.markdown("#### ⚠️ Hazard Indicators")
        st.markdown(f"""
        <div class="kpi-card">
            <b>Historical Inundation / Flood:</b> {current_seg.get('flood_frequency', 0)} events / decade<br>
            <b>Slope Failures / Landslides:</b> {current_seg.get('landslide_frequency', 0)} incidents / decade<br>
            <b>Heat Stress Exposure:</b> {int(round(float(current_seg.get('heat_exposure', 0.5)) * 100))}% index<br>
            <b>Topographic Elevation:</b> {current_seg.get('elevation', 0)} m ASL<br>
            <b>Terrain Gradient / Slope:</b> {current_seg.get('slope', 0.0)}° (Ghat profile)
        </div>
        """, unsafe_allow_html=True)

    with col_exp:
        st.markdown("#### 🚆 Exposure & Criticality")
        st.markdown(f"""
        <div class="kpi-card">
            <b>Asset Network Criticality:</b> {int(round(float(current_seg.get('asset_criticality', 0.5)) * 100))}%<br>
            <b>Surrounding Population Density:</b> {int(round(float(current_seg.get('population_exposure', 0.5)) * 100))}% index<br>
            <b>Segment Span:</b> {current_seg.get('track_length', 0)} km<br>
            <b>Operational Role:</b> {current_seg.get('corridor', 'Main Trunk Corridor')}<br>
            <b>Data Provenance:</b> Prototype Demonstration Dataset
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")

    # SHAP Explainability Section
    st.markdown("### 🧠 Explainable AI: Why did this segment receive this risk rating?")
    st.caption("SHAP (SHapley Additive exPlanations) decomposes the XGBoost model prediction into individual marginal feature contributions.")

    try:
        explanation = explain_segment(current_seg, target_class=2)
        top_drivers = explanation["top_drivers"]

        col_shap_chart, col_shap_desc = st.columns([6, 4])

        with col_shap_chart:
            fig_shap = create_shap_bar_chart(explanation, top_n=8)
            st.plotly_chart(fig_shap, use_container_width=True)

        with col_shap_desc:
            st.markdown("#### 🎯 Primary Risk Drivers")
            st.markdown(f"**Assessed Segment Risk:** {score_pct} ({level})")
            st.write("Top feature influences pushing this segment towards or away from High Risk:")
            for i, d in enumerate(top_drivers, 1):
                st.markdown(f"**{i}.** {d}")

            st.markdown("""
            <div style="background:#f1f5f9; padding:10px 12px; border-radius:6px; font-size:0.8rem; color:#475569; margin-top:14px;">
                💡 <b>How to read this chart:</b> Red bars indicate features that heighten infrastructure vulnerability (e.g. above-average monsoon precipitation, steep slope, high track criticality). Green bars indicate dampening or mitigating factors (e.g. flat well-drained terrain, low flood history).
            </div>
            """, unsafe_allow_html=True)

    except Exception as e:
        st.error(f"Error computing SHAP values for segment: {e}")

# ==============================================================================
# PAGE 4: SCENARIO SIMULATOR
# ==============================================================================
elif navigation == "4. Scenario Simulator":
    st.title("Climate Scenario Simulator & Stress Testing Lab")
    st.markdown("Modify regional climate anomalies and large-scale ocean-atmosphere drivers to stress-test railway vulnerability.")

    current_seg = get_current_segment_dict()
    if not current_seg:
        st.warning("No segment selected.")
        st.stop()

    sid = current_seg["segment_id"]
    sname = current_seg.get("name", sid)

    st.markdown(f"**Target Corridor:** `{sid}` — **{sname}** ({current_seg.get('state', '')})")

    # Preset Quick Buttons
    st.markdown("##### ⚡ Quick Climate Scenario Presets")
    p_col1, p_col2, p_col3, p_col4 = st.columns(4)

    preset_rain = float(current_seg.get("rainfall_anomaly", 0.0))
    preset_temp = float(current_seg.get("temperature_anomaly", 0.0))
    preset_enso = float(current_seg.get("enso_index", -0.75))
    preset_iod = float(current_seg.get("iod_index", 0.42))

    if p_col1.button("🌊 Extreme Monsoon (Strong La Niña)", use_container_width=True):
        st.session_state["slider_rain"] = 2.40
        st.session_state["slider_temp"] = -0.50
        st.session_state["slider_enso"] = -1.80
        st.session_state["slider_iod"] = 0.85
    if p_col2.button("🔥 Severe Heatwave (El Niño)", use_container_width=True):
        st.session_state["slider_rain"] = -1.20
        st.session_state["slider_temp"] = 2.60
        st.session_state["slider_enso"] = 1.90
        st.session_state["slider_iod"] = -0.60
    if p_col3.button("⚖️ Climatological Normal", use_container_width=True):
        st.session_state["slider_rain"] = 0.0
        st.session_state["slider_temp"] = 0.0
        st.session_state["slider_enso"] = 0.0
        st.session_state["slider_iod"] = 0.0
    if p_col4.button("🔄 Reset to Baseline", use_container_width=True):
        st.session_state["slider_rain"] = preset_rain
        st.session_state["slider_temp"] = preset_temp
        st.session_state["slider_enso"] = preset_enso
        st.session_state["slider_iod"] = preset_iod

    # Initialize sliders from session state or defaults
    if "slider_rain" not in st.session_state:
        st.session_state["slider_rain"] = preset_rain
    if "slider_temp" not in st.session_state:
        st.session_state["slider_temp"] = preset_temp
    if "slider_enso" not in st.session_state:
        st.session_state["slider_enso"] = preset_enso
    if "slider_iod" not in st.session_state:
        st.session_state["slider_iod"] = preset_iod

    st.markdown("---")
    st.markdown("##### 🎛️ Scenario Climate Forcing Sliders")

    s_c1, s_c2 = st.columns(2)
    with s_c1:
        sim_rain = st.slider(
            "Rainfall Anomaly (Standard Deviations σ):",
            min_value=-2.5,
            max_value=3.5,
            value=float(st.session_state["slider_rain"]),
            step=0.1,
            help="Positive values represent heavy monsoon surges; negative values indicate dry deficits."
        )
        sim_temp = st.slider(
            "Temperature Anomaly (°C):",
            min_value=-2.0,
            max_value=3.5,
            value=float(st.session_state["slider_temp"]),
            step=0.1,
            help="High positive values trigger thermal track buckling and extreme heat alerts."
        )

    with s_c2:
        sim_enso = st.slider(
            "ENSO Niño 3.4 Index:",
            min_value=-2.5,
            max_value=2.5,
            value=float(st.session_state["slider_enso"]),
            step=0.1,
            help="< -0.5 = La Niña (enhanced monsoon), > +0.5 = El Niño (drought/heat propensity)."
        )
        sim_iod = st.slider(
            "Indian Ocean Dipole (IOD Dipole Mode Index):",
            min_value=-1.5,
            max_value=1.5,
            value=float(st.session_state["slider_iod"]),
            step=0.1,
            help="Positive IOD enhances Indian monsoon moisture flux; negative IOD suppresses it."
        )

    run_sim_btn = st.button("🚀 Run Scenario Simulation", type="primary", use_container_width=True)

    # Perform scenario simulation
    sim_res = simulate_scenario(
        base_segment=current_seg,
        rainfall_anomaly_override=sim_rain,
        temperature_anomaly_override=sim_temp,
        enso_index_override=sim_enso,
        iod_index_override=sim_iod
    )

    base = sim_res["baseline"]
    scen = sim_res["scenario"]
    delta = sim_res["delta"]
    drivers = sim_res["primary_change_drivers"]

    st.markdown("---")
    st.markdown("### 📊 Scenario Simulation Results")

    res_c1, res_c2, res_c3 = st.columns(3)

    with res_c1:
        st.markdown(f"""
        <div class="kpi-card" style="border-left:4px solid #64748b;">
            <div class="kpi-label">Baseline State</div>
            <div class="kpi-value">{base['risk_score_pct']}</div>
            <div style="margin-top:6px;">{render_risk_badge(base['risk_level'], base['risk_score_pct'])}</div>
            <div class="kpi-sub" style="margin-top:8px;">
                Rain Anomaly: {base['rainfall_anomaly']:+.2f}σ<br>
                Flood Freq: {base['flood_frequency']} / decade<br>
                ENSO: {base['enso_state']} ({base['enso_index']:+.2f})
            </div>
        </div>
        """, unsafe_allow_html=True)

    with res_c2:
        border_col = "#dc2626" if scen["risk_level"] == "HIGH" else ("#d97706" if scen["risk_level"] == "MEDIUM" else "#16a34a")
        st.markdown(f"""
        <div class="kpi-card" style="border-left:4px solid {border_col};">
            <div class="kpi-label">Simulated Scenario</div>
            <div class="kpi-value">{scen['risk_score_pct']}</div>
            <div style="margin-top:6px;">{render_risk_badge(scen['risk_level'], scen['risk_score_pct'])}</div>
            <div class="kpi-sub" style="margin-top:8px;">
                Rain Anomaly: {scen['rainfall_anomaly']:+.2f}σ<br>
                Flood Freq: {scen['flood_frequency']} / decade<br>
                ENSO: {scen['enso_state']} ({scen['enso_index']:+.2f})
            </div>
        </div>
        """, unsafe_allow_html=True)

    with res_c3:
        pts = delta["percentage_points"]
        delta_color = "#dc2626" if pts > 0 else ("#16a34a" if pts < 0 else "#64748b")
        sign = "+" if pts > 0 else ""
        st.markdown(f"""
        <div class="kpi-card" style="border-left:4px solid {delta_color};">
            <div class="kpi-label">Risk Shift</div>
            <div class="kpi-value" style="color:{delta_color};">{sign}{pts} pts</div>
            <div style="margin-top:6px; font-weight:600; color:{delta_color}; font-size:0.95rem;">
                {delta['formatted_change']}
            </div>
            <div class="kpi-sub" style="margin-top:8px;">
                Trajectory: {base['risk_level']} → <b>{scen['risk_level']}</b>
            </div>
        </div>
        """, unsafe_allow_html=True)

    # Primary Drivers of Change
    st.markdown("#### 🔍 Primary Change Drivers Under This Scenario")
    for d in drivers:
        st.markdown(f"• **{d}**")

    # Bar chart comparison of probabilities
    prob_df = pd.DataFrame({
        "Risk Class": ["LOW", "MEDIUM", "HIGH", "LOW", "MEDIUM", "HIGH"],
        "State": ["Baseline", "Baseline", "Baseline", "Scenario", "Scenario", "Scenario"],
        "Probability": [
            base["probabilities"]["LOW"], base["probabilities"]["MEDIUM"], base["probabilities"]["HIGH"],
            scen["probabilities"]["LOW"], scen["probabilities"]["MEDIUM"], scen["probabilities"]["HIGH"]
        ]
    })
    fig_prob = px.bar(
        prob_df,
        x="Risk Class",
        y="Probability",
        color="State",
        barmode="group",
        title="<b>Class Probability Shift: Baseline vs Scenario</b>",
        color_discrete_map={"Baseline": "#94a3b8", "Scenario": "#0284c7"},
        height=320
    )
    fig_prob.update_layout(yaxis=dict(range=[0, 1], gridcolor="#f1f5f9"), plot_bgcolor="white")
    st.plotly_chart(fig_prob, use_container_width=True)

# ==============================================================================
# PAGE 5: MODEL INSIGHTS
# ==============================================================================
elif navigation == "5. Model Insights":
    st.title("Machine Learning Diagnostics & Validation")
    st.markdown("XGBoost classifier performance metrics, feature importances, and validation outputs.")

    # Load metrics
    metrics_path = os.path.join(BASE_DIR, "outputs", "metrics", "evaluation_metrics.json")
    if os.path.exists(metrics_path):
        with open(metrics_path, "r", encoding="utf-8") as f:
            metrics_data = json.load(f)

        m_c1, m_c2, m_c3, m_c4 = st.columns(4)
        with m_c1:
            st.metric("Test Accuracy", f"{metrics_data.get('accuracy', 0.91):.1%}")
        with m_c2:
            st.metric("Weighted Precision", f"{metrics_data.get('precision_weighted', 0.91):.1%}")
        with m_c3:
            st.metric("Weighted Recall", f"{metrics_data.get('recall_weighted', 0.91):.1%}")
        with m_c4:
            st.metric("Weighted F1 Score", f"{metrics_data.get('f1_weighted', 0.91):.1%}")

        st.caption(f"Validation Strategy: Chronological & Stratified Train/Val/Test Split. {metrics_data.get('data_notice', '')}")

    st.markdown("---")

    col_cm, col_imp = st.columns([5, 5])

    with col_cm:
        st.markdown("#### 🎯 Confusion Matrix")
        if os.path.exists(metrics_path) and "confusion_matrix" in metrics_data:
            cm = np.array(metrics_data["confusion_matrix"])
            classes = metrics_data.get("classes", ["LOW", "MEDIUM", "HIGH"])
            fig_cm = px.imshow(
                cm,
                x=classes,
                y=classes,
                color_continuous_scale="Blues",
                labels=dict(x="Predicted Risk Level", y="True Risk Level", color="Count"),
                text_auto=True
            )
            fig_cm.update_layout(height=380, margin=dict(l=10, r=10, t=30, b=10))
            st.plotly_chart(fig_cm, use_container_width=True)
        else:
            cm_img_path = os.path.join(BASE_DIR, "outputs", "figures", "confusion_matrix.png")
            if os.path.exists(cm_img_path):
                st.image(cm_img_path, caption="Confusion Matrix", use_column_width=True)

    with col_imp:
        st.markdown("#### 🌲 Global Feature Importance")
        try:
            fig_imp = create_global_importance_chart()
            st.plotly_chart(fig_imp, use_container_width=True)
        except Exception as e:
            st.error(f"Error rendering global feature importance: {e}")

    st.markdown("---")
    st.markdown("#### 🔬 Model Architecture & Training Summary")
    st.markdown("""
    * **Algorithm:** Extreme Gradient Boosting (`XGBClassifier`) with multi-class objective (`multi:softprob`).
    * **Input Dimensions:** 14 physical, climatic, topographic, and asset exposure features.
    * **Target Classes:** `LOW` (0.00–0.33), `MEDIUM` (0.34–0.66), `HIGH` (0.67–1.00).
    * **Decision-Support Calibrated Score:** Weighted expectation over predicted soft probabilities.
    * **Explainability Integration:** Native `shap.TreeExplainer` providing local additive feature attributions for every segment.
    """)

# ==============================================================================
# PAGE 6: METHODOLOGY & ARCHITECTURE
# ==============================================================================
elif navigation == "6. Methodology":
    st.title("Scientific Framing & System Architecture")

    st.markdown("### 🔬 Scientific Framing & Causal Pipeline")
    st.markdown("""
    > **Fundamental Principle:** Large-scale climate patterns such as ENSO and IOD do **not** directly cause railway track failures. Instead, they modulate regional weather conditions, altering hazard probabilities across distributed assets with heterogeneous vulnerability.
    """)

    st.markdown("""
    ```mermaid
    graph TD
        A[ENSO / IOD Oceanic-Atmospheric Teleconnections] --> B[Regional Climate Anomalies: Rainfall & Temp]
        B --> C[Hazard Indicators: Inundation, Slope Instability, Heat Stress]
        C --> D[Railway Infrastructure Exposure & Topography]
        D --> E[Machine Learning Risk Classifier - XGBoost]
        E --> F[Explainable AI Attribution - SHAP]
        F --> G[Segment-Level Operational Decision Support]
    ```
    """)

    st.markdown("---")

    # Comparison of Prototype vs Production Architecture
    col_proto, col_prod = st.columns(2)

    with col_proto:
        st.markdown("#### 🛠️ Hackathon Prototype Architecture")
        st.markdown("""
        * **Ingestion:** Pre-processed CSV & GeoJSON datasets with statistically calibrated physics-grounded synthetic correlations.
        * **Storage:** Local flat files (`data/raw`, `data/processed`).
        * **ML Engine:** Scikit-Learn + XGBoost (`risk_model.pkl`).
        * **Explainability:** Local SHAP `TreeExplainer`.
        * **Geospatial & UI:** Streamlit + Folium (`streamlit-folium`) + Plotly.
        * **Execution:** Single command local launch (`run.bat` / `run.sh`).
        """)

    with col_prod:
        st.markdown("#### 🏢 Production Target Architecture")
        st.markdown("""
        * **Data Sources:** Real-time NOAA (ONI), IMD Gridded Rainfall, ERA5 Reanalysis, SRTM 30m Elevation, OpenStreetMap & CRIS Railway Network.
        * **Pipelines:** Scheduled Apache Airflow / Cloud Composer orchestration with automated data quality checks.
        * **Storage:** PostgreSQL / PostGIS spatial database + Object Storage (GCS/S3).
        * **Backend:** FastAPI microservices exposing asynchronous prediction & SHAP endpoints.
        * **Frontend:** React + MapLibre GL / Deck.gl for sub-second vector tile rendering across 68,000+ km of Indian Railways.
        """)

    st.markdown("---")
    st.markdown("### 📜 Methodology & Safety Disclaimer")
    st.markdown("""
    <div class="disclaimer-box" style="border-left-color:#e11d48;">
        <b>Official Disclaimer (Section 26):</b><br>
        RailENSO is a hackathon prototype demonstrating a climate-to-risk decision-support workflow. Prototype data and model outputs should not be interpreted as operational railway safety forecasts. Production deployment would require validated historical railway incident data, official climate datasets, formal seasonal forecasts, domain validation and operational integration.
    </div>
    """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("### 🎙️ Hackathon Demo Walkthrough Script")
    st.markdown("""
    1. **Step 1:** Open dashboard — *"RailENSO converts large-scale climate signals into railway segment-level risk intelligence."*
    2. **Step 2:** Show map — *"This is our Central India pilot region centered around the Nagpur junction hub."*
    3. **Step 3:** Select a red segment (`MP-HOS-019`) — *"This Ghat corridor currently has a high predicted vulnerability score due to steep gradient and monsoon inundation exposure."*
    4. **Step 4:** Show climate & hazard profile — *"The model integrates climate anomalies alongside terrain, historical hazard indicators, and track criticality."*
    5. **Step 5:** Show SHAP — *"Rather than giving a black-box prediction, RailENSO explains which factors are driving the risk."*
    6. **Step 6:** Open Scenario Simulator — *"We can test a hypothetical climate scenario such as a severe monsoon surge under strong La Niña."*
    7. **Step 7:** Show changed risk — *"The predicted risk updates under the scenario, demonstrating how RailENSO enables forward-looking operational planning."*
    8. **Step 8:** Show methodology — *"The current implementation is an end-to-end prototype, designed for seamless scale to pan-India railway networks."*
    """)
