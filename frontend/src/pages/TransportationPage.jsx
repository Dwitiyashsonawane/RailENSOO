import React from 'react';
import { HorizontalBarChart } from '../components/Charts';
import { DataTable, RiskBadge } from '../components/DataTable';

export function TransportationPage({ transportData }) {
  if (!transportData) return null;
  const { summary, routes, bottlenecks, stations, logistics_hubs } = transportData;

  const routeCols = [
    { key: 'corridor_code', label: 'Code', mono: true },
    { key: 'route_name', label: 'Corridor' },
    { key: 'transport_mode', label: 'Mode', render: (v) => <span className="badge badge-blue">{v}</span> },
    { key: 'distance_km', label: 'Dist (km)', mono: true },
    { key: 'estimated_transit_hours', label: 'Transit (h)', mono: true },
    { key: 'avg_delay_hours', label: 'Avg Delay (h)', mono: true },
    { key: 'on_time_pct', label: 'On-Time %', mono: true, render: (v) => `${v}%` },
    { key: 'utilization_pct', label: 'Util %', mono: true, render: (v) => `${v}%` },
    { key: 'cost_per_tonne_inr', label: '₹/Tonne', mono: true },
    { key: 'composite_score', label: 'Risk', mono: true, render: (v, r) => <RiskBadge status={r.risk_category} /> },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="kpi-grid">
        <div className="kpi-card blue">
          <div className="kpi-label">Active Coal Corridors</div>
          <div className="kpi-value">{summary.total_routes}</div>
          <div className="kpi-meta">{summary.graph_nodes} graph nodes · {summary.graph_edges} edges</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Avg Corridor Transit Time</div>
          <div className="kpi-value">{summary.avg_transit_hours} h</div>
          <div className="kpi-meta">Avg delay: {summary.avg_delay_hours} hours</div>
        </div>
        <div className="kpi-card healthy">
          <div className="kpi-label">Network On-Time Delivery</div>
          <div className="kpi-value">{summary.avg_on_time_pct}%</div>
          <div className="kpi-meta">Across Rail, MGR & Coastal Multimodal</div>
        </div>
        <div className="kpi-card coal">
          <div className="kpi-label">Avg Logistics Cost</div>
          <div className="kpi-value">₹{summary.avg_cost_per_tonne_inr}/t</div>
          <div className="kpi-meta">Weighted illustrative freight tariff</div>
        </div>
      </div>

      <div className="grid-2">
        <div className="panel">
          <div className="panel-header">
            <div>
              <div className="panel-title">Bottleneck Detection (Operational Impact Ranking)</div>
              <div className="panel-sub">Ranked by daily coal volume × risk × low redundancy × plant vulnerability</div>
            </div>
          </div>
          <HorizontalBarChart data={bottlenecks} labelKey="corridor_code" valueKey="operational_impact_index" color="#E05252" height={230} />
        </div>

        <div className="panel">
          <div className="panel-header">
            <div>
              <div className="panel-title">Coal Stockyards & Railway Loading Hubs</div>
              <div className="panel-sub">Buffer capacity and current stockyard inventories</div>
            </div>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr><th>Hub</th><th>State</th><th>Capacity (t)</th><th>Current Stock (t)</th></tr>
              </thead>
              <tbody>
                {logistics_hubs.map((h) => (
                  <tr key={h.hub_id}>
                    <td>{h.name}</td>
                    <td>{h.state}</td>
                    <td className="mono">{Number(h.storage_capacity_tonnes).toLocaleString()}</td>
                    <td className="mono">{Number(h.current_inventory_tonnes).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div className="panel">
        <div className="panel-header"><div className="panel-title">Multimodal Coal Transportation Corridors</div></div>
        <DataTable columns={routeCols} rows={routes} pageSize={10} initialSortKey="composite_score" />
      </div>

      <div className="panel">
        <div className="panel-header"><div className="panel-title">Key Railway Loading Points & Interchange Stations ({stations.length})</div></div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr><th>Code</th><th>Station Name</th><th>Zone</th><th>State</th><th>Operational Role</th><th>Capacity (Rakes/Day)</th></tr>
            </thead>
            <tbody>
              {stations.map((s) => (
                <tr key={s.station_id}>
                  <td className="mono">{s.station_code}</td>
                  <td>{s.name}</td>
                  <td className="mono">{s.zone}</td>
                  <td>{s.state}</td>
                  <td>{s.station_role}</td>
                  <td className="mono">{s.rakes_per_day_capacity}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
