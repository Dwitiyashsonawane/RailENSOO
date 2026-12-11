import React, { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Layers, RotateCcw, X } from 'lucide-react';
import { INDIA_BOUNDARY_URL } from '../data/indiaOutline';
import { RiskBadge } from './DataTable';

const ROUTE_COLORS = {
  LOW: '#46B783',
  MODERATE: '#EAB54D',
  HIGH: '#D98B36',
  CRITICAL: '#E05252',
};

const PLANT_STATUS_COLORS = {
  HEALTHY: '#46B783',
  MODERATE: '#EAB54D',
  HIGH_RISK: '#D98B36',
  CRITICAL: '#E05252',
};

export function SupplyChainMap({
  mapData,
  filters,
  onFilterChange,
  onResetFilters,
  compact = false,
  focusEntity = null,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const canvasRendererRef = useRef(null);
  const baseVectorRef = useRef(null);
  const layerGroupRef = useRef(null);
  const highlightGroupRef = useRef(null);

  const [layers, setLayers] = useState({
    mines: true,
    ports: true,
    plants: true,
    hubs: !compact,
    routes: true,
    climateSegments: !compact,
  });
  const [selected, setSelected] = useState(null);
  const [boundaryError, setBoundaryError] = useState(null);

  // Initialize Leaflet map once using high-speed Canvas renderer (zero external API keys)
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const renderer = L.canvas({ padding: 0.5 });
    const map = L.map(containerRef.current, {
      center: [21.5, 80.5],
      zoom: compact ? 5 : 6,
      minZoom: 3,
      maxZoom: 14,
      zoomControl: true,
      preferCanvas: true,
      renderer,
      attributionControl: true,
    });

    // Built-in zero-API India vector base layer + lat/lon graticule
    map.createPane('indiaBoundaryPane');
    map.getPane('indiaBoundaryPane').style.zIndex = 250;
    const boundaryRenderer = L.canvas({ pane: 'indiaBoundaryPane', padding: 0.5 });
    const baseVec = L.layerGroup().addTo(map);
    for (let lat = 8; lat <= 36; lat += 4) {
      L.polyline([[lat, 66], [lat, 98]], { renderer, color: '#182433', weight: 1, interactive: false }).addTo(baseVec);
    }
    for (let lon = 68; lon <= 96; lon += 4) {
      L.polyline([[6, lon], [37, lon]], { renderer, color: '#182433', weight: 1, interactive: false }).addTo(baseVec);
    }
    map.fitBounds([[6.75, 68.17], [37.09, 97.42]], { padding: [22, 22], animate: false });
    const controller = new AbortController();
    fetch(INDIA_BOUNDARY_URL, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error('Official India boundary unavailable');
        return response.json();
      })
      .then((boundary) => {
        if (controller.signal.aborted) return;
        L.geoJSON(boundary, {
          renderer: boundaryRenderer,
          interactive: false,
          style: { color: '#64819C', weight: 1.5, fillColor: '#111A26', fillOpacity: 0.92 },
        }).addTo(baseVec);
        map.attributionControl.addAttribution('<a href="https://surveyofindia.gov.in/pages/outline-maps-of-india" target="_blank" rel="noopener noreferrer">Boundary: Survey of India (1:16m)</a>');
        setBoundaryError(null);
      })
      .catch((error) => {
        if (error.name !== 'AbortError') setBoundaryError(error.message);
      });

    const group = L.layerGroup().addTo(map);
    const hlGroup = L.layerGroup().addTo(map);

    mapRef.current = map;
    canvasRendererRef.current = renderer;
    baseVectorRef.current = baseVec;
    layerGroupRef.current = group;
    highlightGroupRef.current = hlGroup;

    return () => {
      controller.abort();
      map.stop();
      map.remove();
      mapRef.current = null;
    };
  }, [compact]);

  // Sync external focus entity from global search
  useEffect(() => {
    if (!focusEntity || !mapData) return;
    const { type, id } = focusEntity;
    let found = null;
    if (type === 'mine') found = mapData.mines?.find((m) => m.mine_id === id);
    if (type === 'port') found = mapData.ports?.find((p) => p.port_id === id);
    if (type === 'plant') found = mapData.plants?.find((p) => p.plant_id === id);
    if (type === 'route') found = mapData.routes?.find((r) => r.route_id === id);
    if (type === 'segment') found = mapData.railway_segments?.find((s) => s.segment_id === id);
    if (found) {
      setSelected({ kind: type, data: found });
      if (mapRef.current && found.latitude && found.longitude) {
        mapRef.current.setView([found.latitude, found.longitude], 7, { animate: false });
      }
    }
  }, [focusEntity, mapData]);

  // Fast highlight halo on selection (NEVER tears down map layers!)
  useEffect(() => {
    const hl = highlightGroupRef.current;
    const renderer = canvasRendererRef.current;
    if (!hl || !renderer) return;
    hl.clearLayers();
    if (!selected) return;

    if (selected.kind === 'route' && selected.data.geometry?.coordinates) {
      const latLngs = selected.data.geometry.coordinates.map((c) => [c[1], c[0]]);
      L.polyline(latLngs, { renderer, color: '#FFFFFF', weight: 7, opacity: 0.45, interactive: false }).addTo(hl);
    } else if (selected.data.latitude && selected.data.longitude) {
      L.circleMarker([selected.data.latitude, selected.data.longitude], {
        renderer,
        radius: 13,
        color: '#FFD23F',
        weight: 2.5,
        fillOpacity: 0,
        interactive: false,
      }).addTo(hl);
    }
  }, [selected]);

  // Render map data layers ONLY when mapData or layer toggles change
  useEffect(() => {
    const group = layerGroupRef.current;
    const renderer = canvasRendererRef.current;
    if (!group || !renderer || !mapData) return;
    group.clearLayers();

    // 1. Central India Climate-Railway Segments (Canvas Polylines)
    if (layers.climateSegments && mapData.railway_segments) {
      mapData.railway_segments.forEach((seg) => {
        const coords = seg.geometry?.coordinates;
        if (!coords) return;
        const latLngs = coords.map((c) => [c[1], c[0]]);
        const col = seg.risk_level === 'HIGH' ? '#E05252' : seg.risk_level === 'MEDIUM' ? '#EAB54D' : '#46B783';
        const poly = L.polyline(latLngs, { renderer, color: col, weight: 2.5, opacity: 0.42 });
        poly.bindTooltip(`ML Segment ${seg.segment_id}: ${seg.name} (${seg.risk_level} ${Math.round(seg.risk_score * 100)}%)`);
        poly.on('click', () => setSelected({ kind: 'segment', data: seg }));
        poly.addTo(group);
      });
    }

    // 2. Coal Supply Transport Routes (Canvas Polylines)
    if (layers.routes && mapData.routes) {
      mapData.routes.forEach((rt) => {
        const coords = rt.geometry?.coordinates;
        if (!coords) return;
        const latLngs = coords.map((c) => [c[1], c[0]]);
        const col = rt.is_verified_corridor === 0 && !rt.risk_category
          ? '#7B8A99'
          : (ROUTE_COLORS[rt.risk_category] || '#4C9BD6');
        const isDashed = rt.coal_source_type === 'IMPORTED' || rt.transport_mode === 'ROAD' || rt.transport_mode === 'MULTIMODAL_RAIL_SEA';
        const line = L.polyline(latLngs, {
          renderer,
          color: col,
          weight: 3.2,
          opacity: 0.88,
          dashArray: isDashed ? '6,5' : undefined,
        });
        line.bindTooltip(
          `<b>${rt.corridor_code}</b>: ${rt.route_name}<br/>${rt.transport_mode} · ${rt.daily_volume_tonnes.toLocaleString()} t/day · Risk ${rt.composite_score}/100 (${rt.risk_category})`
        );
        line.on('click', () => setSelected({ kind: 'route', data: rt }));
        line.addTo(group);
      });
    }

    // 3. Logistics Hubs (Canvas CircleMarkers for instant rendering)
    if (layers.hubs && mapData.hubs) {
      mapData.hubs.forEach((hub) => {
        const m = L.circleMarker([hub.latitude, hub.longitude], {
          renderer,
          radius: 5.5,
          color: '#0B1017',
          weight: 1.5,
          fillColor: '#91A0AF',
          fillOpacity: 0.95,
        });
        m.bindTooltip(`<b>Hub:</b> ${hub.name}<br/>Stock: ${Math.round(hub.current_inventory_tonnes / 1000)}k t`);
        m.on('click', () => setSelected({ kind: 'hub', data: hub }));
        m.addTo(group);
      });
    }

    // 4. Coal Mines
    if (layers.mines && mapData.mines) {
      mapData.mines.forEach((mine) => {
        const m = L.circleMarker([mine.latitude, mine.longitude], {
          renderer,
          radius: 7.5,
          color: '#EDF2F7',
          weight: 1.5,
          fillColor: '#D98B36',
          fillOpacity: 0.96,
        });
        m.bindTooltip(`<b>Mine:</b> ${mine.name}<br/>${mine.state} · ${mine.daily_dispatch_tonnes.toLocaleString()} t/day`);
        m.on('click', () => setSelected({ kind: 'mine', data: mine }));
        m.addTo(group);
      });
    }

    // 5. Ports
    if (layers.ports && mapData.ports) {
      mapData.ports.forEach((p) => {
        const m = L.circleMarker([p.latitude, p.longitude], {
          renderer,
          radius: 7,
          color: '#EDF2F7',
          weight: 1.5,
          fillColor: '#4C9BD6',
          fillOpacity: 0.96,
        });
        m.bindTooltip(`<b>Port:</b> ${p.name}<br/>Imports: ${p.import_volume_mtpa} MTPA · Congestion ${(p.congestion_index * 100).toFixed(0)}%`);
        m.on('click', () => setSelected({ kind: 'port', data: p }));
        m.addTo(group);
      });
    }

    // 6. Power Plants
    if (layers.plants && mapData.plants) {
      mapData.plants.forEach((pl) => {
        const col = PLANT_STATUS_COLORS[pl.inventory_status] || '#46B783';
        const m = L.circleMarker([pl.latitude, pl.longitude], {
          renderer,
          radius: 7.5,
          color: '#0B1017',
          weight: 2,
          fillColor: col,
          fillOpacity: 0.98,
        });
        m.bindTooltip(
          `<b>Plant:</b> ${pl.name}<br/>${pl.installed_capacity_mw} MW · Cover: <b>${pl.coverage_days} days</b> (${pl.inventory_status})`
        );
        m.on('click', () => setSelected({ kind: 'plant', data: pl }));
        m.addTo(group);
      });
    }
  }, [mapData, layers]);

  const opts = mapData?.filter_options || {};

  const mapCanvas = (
    <div className="map-stage" style={{ height: compact ? 390 : '100%' }}>
      <div ref={containerRef} style={{ width: '100%', height: '100%' }} />
      {boundaryError && <div role="alert" style={{ position: 'absolute', bottom: 24, left: 12, zIndex: 900, color: '#E05252', background: '#101823', padding: 8 }}>{boundaryError}. Reload the page.</div>}

      {/* Top-Left Layer & Legend Floating Strip */}
      <div
        style={{
          position: 'absolute',
          top: 10,
          left: 52,
          zIndex: 900,
          background: 'rgba(16,24,35,0.94)',
          border: '1px solid #32465B',
          borderRadius: 4,
          padding: '5px 10px',
          display: 'flex',
          gap: 10,
          alignItems: 'center',
          flexWrap: 'wrap',
          fontSize: 11,
        }}
      >
        <span><span style={{ color: '#D98B36' }}>●</span> Mine</span>
        <span><span style={{ color: '#4C9BD6' }}>●</span> Port</span>
        <span><span style={{ color: '#46B783' }}>●</span> Plant (Healthy)</span>
        <span><span style={{ color: '#E05252' }}>●</span> Plant (Critical)</span>
        <span><span style={{ color: '#91A0AF' }}>●</span> Hub</span>
        <span style={{ color: '#91A0AF' }}>| Routes:</span>
        <span style={{ color: '#46B783' }}>━ Low</span>
        <span style={{ color: '#EAB54D' }}>━ Mod</span>
        <span style={{ color: '#D98B36' }}>━ High</span>
        <span style={{ color: '#E05252' }}>━ Crit</span>
        {!compact && <span style={{ color: '#91A0AF' }}>Survey of India boundary (offline)</span>}
      </div>

      {/* Right-side Detail Drawer */}
      {selected && (
        <div className="map-drawer">
          <div style={{ padding: '10px 12px', borderBottom: '1px solid #243344', display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: '#151F2B' }}>
            <div>
              <div className="mono" style={{ fontSize: 10, color: '#D98B36', textTransform: 'uppercase' }}>
                {selected.kind} INSPECTION
              </div>
              <div style={{ fontWeight: 600, fontSize: 13.5, color: '#EDF2F7' }}>
                {selected.data.name || selected.data.route_name}
              </div>
            </div>
            <button className="btn btn-sm" onClick={() => setSelected(null)}>
              <X size={13} />
            </button>
          </div>
          <div style={{ padding: 12, overflowY: 'auto', flex: 1, fontSize: 12 }}>
            {selected.kind === 'mine' && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <div><b>Coalfield / State:</b> {selected.data.coalfield} ({selected.data.state})</div>
                <div><b>Operator:</b> {selected.data.operator} | <b>Grade:</b> {selected.data.grade}</div>
                <div><b>Capacity / Actual:</b> <span className="mono">{selected.data.production_capacity_mtpa} / {selected.data.actual_production_mtpa} MTPA</span></div>
                <div><b>Daily Dispatch:</b> <span className="mono">{Number(selected.data.daily_dispatch_tonnes).toLocaleString()} t/day</span></div>
                <div><b>Rail Loading Point:</b> {selected.data.rail_loading_point}</div>
                <div><b>Status:</b> <RiskBadge status={selected.data.supplier_status} /></div>
                <div style={{ borderTop: '1px solid #243344', paddingTop: 8 }}>
                  <b>Connected Power Plants ({selected.data.connected_plants?.length || 0}):</b>
                  {selected.data.connected_plants?.map((cp) => (
                    <div key={cp.route_id} className="mono" style={{ fontSize: 11, marginTop: 4, color: '#CBD5E1' }}>
                      → {cp.plant_name} ({Number(cp.daily_tonnes).toLocaleString()} t/d)
                    </div>
                  ))}
                </div>
              </div>
            )}

            {selected.kind === 'port' && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <div><b>Location:</b> {selected.data.state} ({selected.data.coast})</div>
                <div><b>Handling Capacity:</b> <span className="mono">{selected.data.handling_capacity_mtpa} MTPA</span></div>
                <div><b>Import Volume:</b> <span className="mono">{selected.data.import_volume_mtpa} MTPA</span></div>
                <div><b>Congestion Indicator:</b> <span className="mono">{(selected.data.congestion_index * 100).toFixed(0)}%</span></div>
                <div><b>Origin Countries:</b> {selected.data.import_origins?.join(', ')}</div>
                <div style={{ borderTop: '1px solid #243344', paddingTop: 8 }}>
                  <b>Inland Rail Connections ({selected.data.connected_plants?.length || 0}):</b>
                  {selected.data.connected_plants?.map((cp) => (
                    <div key={cp.route_id} className="mono" style={{ fontSize: 11, marginTop: 4, color: '#CBD5E1' }}>
                      → {cp.plant_name} ({Number(cp.daily_tonnes).toLocaleString()} t/d)
                    </div>
                  ))}
                </div>
              </div>
            )}

            {selected.kind === 'plant' && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <div><b>Operator / State:</b> {selected.data.operator} · {selected.data.state}</div>
                <div><b>Installed Capacity:</b> <span className="mono">{selected.data.installed_capacity_mw} MW</span></div>
                <div><b>Daily Consumption:</b> <span className="mono">{Number(selected.data.daily_consumption_tonnes).toLocaleString()} t/day</span></div>
                <div><b>Current Inventory:</b> <span className="mono">{Number(selected.data.stock_tonnes).toLocaleString()} t</span></div>
                <div>
                  <b>Inventory Coverage:</b>{' '}
                  <span className="mono" style={{ fontWeight: 700 }}>{selected.data.coverage_days} days</span>{' '}
                  <RiskBadge status={selected.data.inventory_status} />
                </div>
                <div style={{ borderTop: '1px solid #243344', paddingTop: 8 }}>
                  <b>Contracted Suppliers ({selected.data.suppliers?.length || 0}):</b>
                  {selected.data.suppliers?.map((s) => (
                    <div key={s.route_id} className="mono" style={{ fontSize: 11, marginTop: 4, color: '#CBD5E1' }}>
                      • {s.origin_id} ({s.share_pct}% · {s.priority_tier}) [{s.relationship_status}]
                    </div>
                  ))}
                </div>
              </div>
            )}

            {selected.kind === 'route' && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <div><b>Corridor Code:</b> <span className="mono">{selected.data.corridor_code}</span></div>
                <div><b>Mode / Source:</b> {selected.data.transport_mode} · {selected.data.coal_source_type}</div>
                <div><b>Distance / Transit:</b> <span className="mono">{selected.data.distance_km} km / {selected.data.estimated_transit_hours} h</span></div>
                <div><b>Historical Delay / On-Time:</b> <span className="mono">{selected.data.avg_delay_hours} h ({selected.data.on_time_pct}%)</span></div>
                <div><b>Daily Flow:</b> <span className="mono">{Number(selected.data.daily_volume_tonnes).toLocaleString()} t/day</span></div>
                <div>
                  <b>Composite Risk:</b> <span className="mono">{selected.data.composite_score}/100</span>{' '}
                  <RiskBadge status={selected.data.risk_category} />
                </div>
                <div style={{ background: '#1C2936', padding: 8, borderRadius: 4, fontSize: 11.5, color: '#CBD5E1' }}>
                  {selected.data.explanation_summary}
                </div>
              </div>
            )}

            {selected.kind === 'hub' && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <div><b>Type:</b> {selected.data.hub_type}</div>
                <div><b>State:</b> {selected.data.state}</div>
                <div><b>Storage Capacity:</b> <span className="mono">{Number(selected.data.storage_capacity_tonnes).toLocaleString()} t</span></div>
                <div><b>Current Stockyard Inventory:</b> <span className="mono">{Number(selected.data.current_inventory_tonnes).toLocaleString()} t</span></div>
                <div><b>Corridor:</b> {selected.data.connected_corridor}</div>
              </div>
            )}

            {selected.kind === 'segment' && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <div><b>Segment ID:</b> <span className="mono">{selected.data.segment_id}</span></div>
                <div><b>State / Corridor:</b> {selected.data.state} · {selected.data.corridor}</div>
                <div><b>XGBoost Climate Risk:</b> <span className="mono">{Math.round(selected.data.risk_score * 100)}%</span> <RiskBadge status={selected.data.risk_level} /></div>
                <div><b>Rainfall Anomaly:</b> <span className="mono">{selected.data.rainfall_anomaly >= 0 ? '+' : ''}{selected.data.rainfall_anomaly}σ</span></div>
                <div><b>Slope / Floods / Landslides:</b> <span className="mono">{selected.data.slope}° · {selected.data.flood_frequency} · {selected.data.landslide_frequency}</span></div>
              </div>
            )}

            <div className="mono" style={{ marginTop: 12, paddingTop: 8, borderTop: '1px solid #243344', fontSize: 10, color: '#91A0AF' }}>
              Source: {selected.data.source || 'RailENSO Spatial Network'}<br />
              Class: {selected.data.data_classification || 'PUBLIC / DEMO'}
            </div>
          </div>
        </div>
      )}
    </div>
  );

  if (compact) return mapCanvas;

  return (
    <div className="map-layout">
      <div className="map-filter-panel">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span className="panel-title" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <Layers size={14} color="#D98B36" /> Map Filters
          </span>
          <button className="btn btn-sm" onClick={onResetFilters} title="Reset Filters">
            <RotateCcw size={12} /> Reset
          </button>
        </div>

        <label style={{ fontSize: 11, color: '#91A0AF' }}>
          State
          <select className="select" style={{ width: '100%', marginTop: 3 }} value={filters.state} onChange={(e) => onFilterChange('state', e.target.value)}>
            <option value="ALL">All States</option>
            {(opts.states || []).map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </label>

        <label style={{ fontSize: 11, color: '#91A0AF' }}>
          Coal Mine
          <select className="select" style={{ width: '100%', marginTop: 3 }} value={filters.mine_id} onChange={(e) => onFilterChange('mine_id', e.target.value)}>
            <option value="ALL">All Coal Mines</option>
            {(opts.mines || []).map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
          </select>
        </label>

        <label style={{ fontSize: 11, color: '#91A0AF' }}>
          Import Port
          <select className="select" style={{ width: '100%', marginTop: 3 }} value={filters.port_id} onChange={(e) => onFilterChange('port_id', e.target.value)}>
            <option value="ALL">All Ports</option>
            {(opts.ports || []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </label>

        <label style={{ fontSize: 11, color: '#91A0AF' }}>
          Power Plant
          <select className="select" style={{ width: '100%', marginTop: 3 }} value={filters.plant_id} onChange={(e) => onFilterChange('plant_id', e.target.value)}>
            <option value="ALL">All Power Plants</option>
            {(opts.plants || []).map((pl) => <option key={pl.id} value={pl.id}>{pl.name}</option>)}
          </select>
        </label>

        <label style={{ fontSize: 11, color: '#91A0AF' }}>
          Transportation Type
          <select className="select" style={{ width: '100%', marginTop: 3 }} value={filters.transport_mode} onChange={(e) => onFilterChange('transport_mode', e.target.value)}>
            <option value="ALL">All Modes</option>
            {(opts.transport_modes || []).map((tm) => <option key={tm} value={tm}>{tm}</option>)}
          </select>
        </label>

        <label style={{ fontSize: 11, color: '#91A0AF' }}>
          Coal Origin Class
          <select className="select" style={{ width: '100%', marginTop: 3 }} value={filters.coal_source_type} onChange={(e) => onFilterChange('coal_source_type', e.target.value)}>
            <option value="ALL">Domestic + Imported</option>
            <option value="DOMESTIC">Domestic Coal Only</option>
            <option value="IMPORTED">Imported Coal Only</option>
          </select>
        </label>

        <label style={{ fontSize: 11, color: '#91A0AF' }}>
          Supply Chain Risk Category
          <select className="select" style={{ width: '100%', marginTop: 3 }} value={filters.risk_category} onChange={(e) => onFilterChange('risk_category', e.target.value)}>
            <option value="ALL">All Risk Levels</option>
            <option value="CRITICAL">Critical (75–100)</option>
            <option value="HIGH">High (50–74)</option>
            <option value="MODERATE">Moderate (25–49)</option>
            <option value="LOW">Low (0–24)</option>
          </select>
        </label>

        <label style={{ fontSize: 11, color: '#91A0AF' }}>
          Climate Exposure Tier
          <select className="select" style={{ width: '100%', marginTop: 3 }} value={filters.climate_risk} onChange={(e) => onFilterChange('climate_risk', e.target.value)}>
            <option value="ALL">All Climate Tiers</option>
            <option value="HIGH">High Climate Exposure</option>
            <option value="MODERATE">Moderate Climate Exposure</option>
            <option value="LOW">Low Climate Exposure</option>
          </select>
        </label>

        <div style={{ borderTop: '1px solid #243344', paddingTop: 10 }}>
          <div className="panel-title" style={{ fontSize: 11.5, marginBottom: 6 }}>Map Layers</div>
          {[
            ['mines', 'Coal Mines'],
            ['ports', 'Ports & Import Terminals'],
            ['plants', 'Thermal Power Plants'],
            ['hubs', 'Stockyards & Hubs'],
            ['routes', 'Coal Supply Corridors'],
            ['climateSegments', 'ENSO Railway Segments (ML)'],
          ].map(([k, lbl]) => (
            <label key={k} style={{ display: 'flex', alignItems: 'center', gap: 7, fontSize: 12, marginBottom: 4, cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={layers[k]}
                onChange={(e) => setLayers((prev) => ({ ...prev, [k]: e.target.checked }))}
              />
              {lbl}
            </label>
          ))}
        </div>

        <div className="mono" style={{ borderTop: '1px solid #243344', paddingTop: 8, fontSize: 11, color: '#91A0AF' }}>
          Active: {mapData?.counts?.mines || 0} mines · {mapData?.counts?.ports || 0} ports · {mapData?.counts?.plants || 0} plants · {mapData?.counts?.routes || 0} routes
        </div>
      </div>

      {mapCanvas}
    </div>
  );
}
