"""
map_builder.py
Constructs interactive Folium maps for RailENSO railway risk visualization.
"""

from typing import Any, Dict, List, Optional
import folium
import pandas as pd

RISK_COLORS = {
    "LOW": "#2ca02c",     # Green
    "MEDIUM": "#e6ac00",  # Amber/Yellow
    "HIGH": "#d62728"     # Red
}

def create_railway_risk_map(
    segments_df: pd.DataFrame,
    geojson_data: Dict[str, Any],
    selected_segment_id: Optional[str] = None,
    tile_provider: str = "CartoDB positron"
) -> folium.Map:
    """
    Creates a high-fidelity Folium map centered on Central India (Nagpur),
    rendering railway segments color-coded by vulnerability/risk level.
    """
    # Center around Nagpur Hub
    center_lat = 21.1458
    center_lon = 79.0882
    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=7,
        tiles=tile_provider,
        control_scale=True
    )

    # Add central hub marker for Nagpur
    folium.CircleMarker(
        location=[center_lat, center_lon],
        radius=7,
        color="#003366",
        fill=True,
        fill_color="#0055a5",
        fill_opacity=0.9,
        tooltip="<b>Nagpur Junction</b><br>Central Operational Demonstration Hub",
        popup="<b>Nagpur Railway Hub</b><br>Central India Pilot Center"
    ).add_to(m)

    # Fast lookup dictionary for segment properties
    seg_dict = {row["segment_id"]: row for _, row in segments_df.iterrows()}

    # Add each railway segment as a PolyLine with custom styling
    features = geojson_data.get("features", [])
    for feat in features:
        props = feat.get("properties", {})
        seg_id = props.get("segment_id", "")
        geometry = feat.get("geometry", {})
        coords = geometry.get("coordinates", [])

        if not coords or geometry.get("type") != "LineString":
            continue

        # Convert GeoJSON [lon, lat] to Folium [lat, lon]
        lat_lngs = [[pt[1], pt[0]] for pt in coords]

        # Get latest dynamic properties from segments_df if present
        row = seg_dict.get(seg_id, props)
        r_level = str(row.get("risk_level", props.get("risk_level", "MEDIUM")))
        r_score = float(row.get("risk_score", props.get("risk_score", 0.5)))
        r_pct = f"{int(round(r_score * 100))}%"
        seg_name = row.get("name", props.get("name", seg_id))
        corridor = row.get("corridor", props.get("corridor", "Central Corridor"))
        state = row.get("state", props.get("state", "Central India"))

        is_selected = (seg_id == selected_segment_id)
        color = RISK_COLORS.get(r_level, "#e6ac00")
        weight = 8 if is_selected else 5
        opacity = 1.0 if is_selected else 0.82

        # If selected, add a glowing highlight backing line
        if is_selected:
            folium.PolyLine(
                locations=lat_lngs,
                color="#00d4ff",
                weight=13,
                opacity=0.6,
                tooltip=f"Selected: {seg_id}"
            ).add_to(m)

        popup_html = f"""
        <div style="font-family: sans-serif; min-width: 190px;">
            <div style="background-color: {color}; color: white; padding: 4px 8px; border-radius: 4px; font-weight: bold; font-size: 13px;">
                {seg_id} — {r_level} RISK ({r_pct})
            </div>
            <div style="margin-top: 6px; font-size: 12px; color: #333;">
                <b>Name:</b> {seg_name}<br>
                <b>State:</b> {state}<br>
                <b>Corridor:</b> {corridor}<br>
                <b>Rain Anomaly:</b> {row.get('rainfall_anomaly', 0.0):+.2f}σ<br>
                <b>Flood Freq:</b> {row.get('flood_frequency', 0)} / decade<br>
                <b>Criticality:</b> {int(round(float(row.get('asset_criticality', 0.5)) * 100))}%
            </div>
        </div>
        """

        tooltip_text = f"<b>{seg_id}</b>: {seg_name} | <b>{r_level}</b> ({r_pct})"

        folium.PolyLine(
            locations=lat_lngs,
            color=color,
            weight=weight,
            opacity=opacity,
            tooltip=tooltip_text,
            popup=folium.Popup(popup_html, max_width=280)
        ).add_to(m)

    return m
