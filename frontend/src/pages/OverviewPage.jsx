import React from 'react';
import { AlertTriangle, ArrowRight, ShieldCheck } from 'lucide-react';
import { HorizontalBarChart, StackedMonthlyChart } from '../components/Charts';
import { DataTable, RiskBadge } from '../components/DataTable';
import { SupplyChainMap } from '../components/SupplyChainMap';

export function OverviewPage({ overview, mapData, onNavigate, onSelectPlant }) {
  if (!overview) return null;
  const {
    kpis,
    supply_status,
    monthly_movement,
    mine_dispatch_top,
    port_import_top,
    plant_consumption_top,
    mode_distribution,
    source_share,
    top_alerts,
    climate_snapshot,
    organizational_impact,
    supply_chain_connectivity,
  } = overview;

  const connCols = [
    { key: 'origin_name', label: 'Coal Origin' },
    { key: 'loading_point', label: 'Rail Siding / Terminal' },
    { key: 'corridor_code', label: 'Corridor', mono: true },
    { key: 'plant_name', label: 'Destination Plant' },
    { key: 'daily_volume_tonnes', label: 'Flow (t/d)', mono: true, render: (v) => Number(v).toLocaleString() },
    { key: 'coverage_days', label: 'Current Cover', mono: true, render: (v) => `${v} d` },
    {
      key: 'post_5d_delay_cover_days',
      label: 'If 5d Delayed',
      mono: true,
      render: (v) => <span style={{ color: v < 3 ? '#E05252' : '#EAB54D' }}>{v} d</span>,
    },
    { key: 'spare_capacity_tpd', label: 'Alt Buffer (t/d)', mono: true, render: (v) => Number(v).toLocaleString() },
    { key: 'risk_category', label: 'Risk', render: (v) => <RiskBadge status={v} /> },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="provenance-strip">
        <span>
          <b>OPERATIONAL CONTEXT:</b> End-to-end coal origin-to-plant analytics combining public reference locations/MW capacities with illustrative freight & stock telemetry.
        </span>
        <span className="badge badge-blue">
          ENSO: {climate_snapshot?.enso_phase || 'Unverified'} (NOAA {climate_snapshot?.issued_date || 'not imported'})
        </span>
      </div>

      {/* 8 Operational KPIs */}
      <div className="kpi-grid">
        <div className="kpi-card coal">
          <div className="kpi-label">Monitored Coal Mines</div>
          <div className="kpi-value">{kpis.total_mines}</div>
          <div className="kpi-meta">+ {kpis.total_ports} Coal Import Ports</div>
        </div>
        <div className="kpi-card blue">
          <div className="kpi-label">Thermal Power Plants</div>
          <div className="kpi-value">{kpis.total_plants}</div>
          <div className="kpi-meta">Avg Stock Cover: {kpis.avg_plant_inventory_days} days</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Coal Transport Routes</div>
          <div className="kpi-value">{kpis.total_routes}</div>
          <div className="kpi-meta">{kpis.at_risk_routes_count} High / Critical Risk</div>
        </div>
        <div className="kpi-card healthy">
          <div className="kpi-label">Total Plant Coal Inventory</div>
          <div className="kpi-value">{(kpis.total_inventory_tonnes / 1e6).toFixed(2)} Mt</div>
          <div className="kpi-meta">{kpis.total_inventory_tonnes.toLocaleString()} tonnes</div>
        </div>
        <div className={`kpi-card ${kpis.avg_plant_inventory_days < 5 ? 'critical' : 'warning'}`}>
          <div className="kpi-label">Avg Inventory Coverage</div>
          <div className="kpi-value">{kpis.avg_plant_inventory_days} days</div>
          <div className="kpi-meta">{supply_status.critical_inventory_plants} Critical · {supply_status.high_risk_inventory_plants} High Risk</div>
        </div>
        <div className="kpi-card warning">
          <div className="kpi-label">At-Risk Supply Routes</div>
          <div className="kpi-value">{kpis.at_risk_routes_count}</div>
          <div className="kpi-meta">{supply_status.delayed_shipments} routes w/ ≥4h avg delay</div>
        </div>
        <div className="kpi-card blue">
          <div className="kpi-label">Daily Coal Movement</div>
          <div className="kpi-value">{(kpis.total_daily_movement_tonnes / 1000).toFixed(1)}k t/d</div>
          <div className="kpi-meta">~{Math.round(kpis.total_daily_movement_tonnes / 3850)} BOXN rakes/day</div>
        </div>
        <div className="kpi-card critical">
          <div className="kpi-label">Disruption Exposure</div>
          <div className="kpi-value">{(kpis.disruption_exposure_tonnes_per_day / 1000).toFixed(1)}k t/d</div>
          <div className="kpi-meta">{kpis.exposure_share_pct}% of daily coal flow on High/Crit links</div>
        </div>
      </div>

      {/* Supply-Chain Status Strip */}
      <div className="panel" style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12, padding: '10px 16px' }}>
        <div><span className="panel-sub">Healthy Corridors:</span> <b className="mono" style={{ color: '#46B783' }}>{supply_status.healthy_routes}</b></div>
        <div><span className="panel-sub">Moderate Corridors:</span> <b className="mono" style={{ color: '#EAB54D' }}>{supply_status.moderate_routes}</b></div>
        <div><span className="panel-sub">High/Critical Corridors:</span> <b className="mono" style={{ color: '#E05252' }}>{supply_status.high_risk_routes}</b></div>
        <div><span className="panel-sub">Delayed Routes (≥4h):</span> <b className="mono" style={{ color: '#D98B36' }}>{supply_status.delayed_shipments}</b></div>
        <div><span className="panel-sub">Critical Stock Plants (&lt;3d):</span> <b className="mono" style={{ color: '#E05252' }}>{supply_status.critical_inventory_plants}</b></div>
        <div><span className="panel-sub">Negative Supply Balance Plants:</span> <b className="mono" style={{ color: '#EAB54D' }}>{supply_status.potential_shortage_plants}</b></div>
      </div>

      {/* Organizational Value & Operational Efficiency Impact */}
      {organizational_impact && (
        <div className="panel-elevated">
          <div className="panel-header">
            <div>
              <div className="panel-title" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <ShieldCheck size={15} color="#46B783" /> How RailENSO Protects Organizational Operations & Freight Efficiency
              </div>
              <div className="panel-sub">
                Translating seasonal climate teleconnections & corridor delays into actionable coal procurement and generation continuity decisions
              </div>
            </div>
            <button className="btn btn-sm" onClick={() => onNavigate('depot')}>View 3D Terminal Depot →</button>
          </div>
          <div className="grid-3">
            {organizational_impact.value_pillars?.map((vp) => (
              <div key={vp.title} className="panel" style={{ borderLeft: '3px solid #D98B36' }}>
                <div className="kpi-label">{vp.title}</div>
                <div className="mono" style={{ fontSize: 16, fontWeight: 700, color: '#EDF2F7', marginBottom: 4 }}>{vp.metric}</div>
                <div style={{ fontSize: 11.5, color: '#91A0AF' }}>{vp.detail}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* End-to-End Connectivity Matrix */}
      {supply_chain_connectivity?.length > 0 && (
        <div className="panel">
          <div className="panel-header">
            <div>
              <div className="panel-title" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <ArrowRight size={14} color="#4C9BD6" /> End-to-End Coal Supply Connectivity & Delay Impact Matrix
              </div>
              <div className="panel-sub">
                Traces Origin → Rail Loading Point → Corridor → Thermal Power Plant, showing exact plant stock drop if a corridor is delayed 5 days
              </div>
            </div>
          </div>
          <DataTable
            columns={connCols}
            rows={supply_chain_connectivity}
            pageSize={8}
            searchPlaceholder="Search mine, port, corridor, or plant..."
            onRowClick={(r) => onSelectPlant(r.plant_id)}
          />
        </div>
      )}

      {/* Map + Top 5 Priority Alerts */}
      <div className="grid-12">
        <div className="panel" style={{ gridColumn: 'span 7' }}>
          <div className="panel-header">
            <div>
              <div className="panel-title">National Coal Logistics Network Preview</div>
              <div className="panel-sub">Mines, ports, thermal plants, and risk-rated corridors</div>
            </div>
            <button className="btn btn-sm" onClick={() => onNavigate('map')}>Open Full Map →</button>
          </div>
          {mapData && <SupplyChainMap mapData={mapData} compact={true} />}
        </div>

        <div className="panel" style={{ gridColumn: 'span 5', display: 'flex', flexDirection: 'column' }}>
          <div className="panel-header">
            <div>
              <div className="panel-title" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <AlertTriangle size={14} color="#E05252" /> Top 5 Operational Alerts
              </div>
              <div className="panel-sub">Ranked by inventory exposure, delay & climate risk</div>
            </div>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8, overflowY: 'auto' }}>
            {top_alerts.map((al, i) => (
              <div
                key={`${al.entity_id}-${i}`}
                style={{
                  background: '#1C2936',
                  border: '1px solid #243344',
                  borderLeft: `3px solid ${al.severity === 'CRITICAL' ? '#E05252' : '#D98B36'}`,
                  borderRadius: 4,
                  padding: '9px 11px',
                  cursor: al.entity_type === 'PLANT' ? 'pointer' : 'default',
                }}
                onClick={() => {
                  if (al.entity_type === 'PLANT') onSelectPlant(al.entity_id);
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                  <span style={{ fontWeight: 600, fontSize: 12.5 }}>{al.title}</span>
                  <RiskBadge status={al.severity} />
                </div>
                <div className="mono" style={{ fontSize: 11, color: '#4C9BD6', marginTop: 3 }}>{al.location}</div>
                <div style={{ fontSize: 11.5, color: '#91A0AF', marginTop: 3 }}>{al.cause}</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Coal Movement Analytics */}
      <div className="grid-2">
        <div className="panel">
          <div className="panel-header">
            <div>
              <div className="panel-title">Monthly Coal Transportation Volume</div>
              <div className="panel-sub">Domestic Rail/MGR vs Imported Port-Rail (filtered by date range)</div>
            </div>
          </div>
          <StackedMonthlyChart data={monthly_movement} />
        </div>

        <div className="panel">
          <div className="panel-header">
            <div>
              <div className="panel-title">Power Plant Daily Consumption (Top 10)</div>
              <div className="panel-sub">Tonnes/day burn rate across monitored thermal stations</div>
            </div>
          </div>
          <HorizontalBarChart data={plant_consumption_top} labelKey="name" valueKey="daily_consumption_tonnes" color="#4C9BD6" unit=" t" height={235} />
        </div>
      </div>

      <div className="grid-3">
        <div className="panel">
          <div className="panel-header"><div className="panel-title">Mine-Wise Daily Dispatch</div></div>
          <HorizontalBarChart data={mine_dispatch_top} labelKey="name" valueKey="daily_dispatch_tonnes" color="#D98B36" unit=" t" height={210} />
        </div>

        <div className="panel">
          <div className="panel-header"><div className="panel-title">Port-Wise Coal Imports (MTPA)</div></div>
          <HorizontalBarChart data={port_import_top} labelKey="name" valueKey="import_volume_mtpa" color="#46B783" unit=" Mt" height={210} />
        </div>

        <div className="panel">
          <div className="panel-header"><div className="panel-title">Transport Mode & Source Split</div></div>
          <HorizontalBarChart
            data={mode_distribution.map((m) => ({ label: m.transport_mode, value: m.daily_tonnes }))}
            labelKey="label"
            valueKey="value"
            color="#EAB54D"
            unit=" t/d"
            height={140}
          />
          <div style={{ marginTop: 12, paddingTop: 10, borderTop: '1px solid #243344', display: 'flex', justifyContent: 'space-around' }}>
            {source_share.map((s) => (
              <div key={s.coal_source_type} style={{ textAlign: 'center' }}>
                <div className="panel-sub">{s.coal_source_type}</div>
                <div className="mono" style={{ fontSize: 15, fontWeight: 600, color: s.coal_source_type === 'DOMESTIC' ? '#D98B36' : '#4C9BD6' }}>
                  {(s.daily_tonnes / 1000).toFixed(1)}k t/d
                </div>
                <div className="mono" style={{ fontSize: 10.5, color: '#91A0AF' }}>{s.route_count} routes</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
