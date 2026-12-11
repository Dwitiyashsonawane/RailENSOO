import React, { useState } from 'react';
import { HorizontalBarChart } from '../components/Charts';
import { DataTable, RiskBadge } from '../components/DataTable';

export function CoalOriginsPage({ origins }) {
  const [tab, setTab] = useState('mines');
  if (!origins) return null;

  const { mines, ports, state_production, supplier_dependency } = origins;

  const mineCols = [
    { key: 'mine_id', label: 'ID', mono: true },
    { key: 'coalfield', label: 'Coalfield' },
    { key: 'state', label: 'State' },
    { key: 'operator', label: 'Operator' },
    { key: 'production_capacity_mtpa', label: 'Cap (MTPA)', mono: true },
    { key: 'actual_production_mtpa', label: 'Actual (MTPA)', mono: true },
    { key: 'daily_dispatch_tonnes', label: 'Dispatch (t/d)', mono: true, render: (v) => Number(v).toLocaleString() },
    { key: 'rail_loading_point', label: 'Rail Siding' },
    { key: 'supplier_status', label: 'Verification', render: (v) => <RiskBadge status={v} /> },
  ];

  const portCols = [
    { key: 'port_id', label: 'ID', mono: true },
    { key: 'name', label: 'Port Terminal' },
    { key: 'state', label: 'State' },
    { key: 'coast', label: 'Coast' },
    { key: 'handling_capacity_mtpa', label: 'Cap (MTPA)', mono: true },
    { key: 'import_volume_mtpa', label: 'Import (MTPA)', mono: true },
    { key: 'utilization_pct', label: 'Util %', mono: true, render: (v) => `${v}%` },
    { key: 'congestion_index', label: 'Congestion', mono: true, render: (v) => <RiskBadge status={v > 0.35 ? 'HIGH' : v > 0.27 ? 'MODERATE' : 'LOW'} /> },
    { key: 'import_origins', label: 'Import Origins', render: (v) => (v || []).join(', ') },
  ];

  const depCols = [
    { key: 'plant_name', label: 'Power Plant' },
    { key: 'state', label: 'State' },
    { key: 'supplier_count', label: 'Linked Sources', mono: true },
    { key: 'max_single_source_pct', label: 'Max Single Source %', mono: true, render: (v) => `${v ?? 0}%` },
    { key: 'domestic_share_pct', label: 'Domestic %', mono: true, render: (v) => `${v}%` },
    { key: 'imported_share_pct', label: 'Imported %', mono: true, render: (v) => `${v}%` },
    { key: 'max_single_source_pct', label: 'Concentration Risk', render: (v) => <RiskBadge status={v >= 75 ? 'CRITICAL' : v >= 55 ? 'HIGH' : 'MODERATE'} /> },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="provenance-strip">
        <span>
          <b>SOURCE CLASSIFICATION:</b> Verified pithead/CIL producers vs candidate coalfields and illustrative port-to-plant linkages.
        </span>
      </div>

      <div className="tab-bar">
        <button className={`tab-btn ${tab === 'mines' ? 'active' : ''}`} onClick={() => setTab('mines')}>
          Domestic Coal Mines ({mines.length})
        </button>
        <button className={`tab-btn ${tab === 'ports' ? 'active' : ''}`} onClick={() => setTab('ports')}>
          Imported Coal Ports ({ports.length})
        </button>
        <button className={`tab-btn ${tab === 'dependency' ? 'active' : ''}`} onClick={() => setTab('dependency')}>
          Supplier Concentration & Dependency
        </button>
      </div>

      {tab === 'mines' && (
        <>
          <div className="grid-2">
            <div className="panel">
              <div className="panel-header"><div className="panel-title">Mine-Wise Daily Dispatch (t/day)</div></div>
              <HorizontalBarChart data={mines} labelKey="coalfield" valueKey="daily_dispatch_tonnes" color="#D98B36" unit=" t" />
            </div>
            <div className="panel">
              <div className="panel-header"><div className="panel-title">State-Wise Annual Coal Production (MTPA)</div></div>
              <HorizontalBarChart data={state_production} labelKey="state" valueKey="production_mtpa" color="#46B783" unit=" Mt" />
            </div>
          </div>
          <div className="panel">
            <div className="panel-header"><div className="panel-title">Domestic Coal Basins & Loading Infrastructure</div></div>
            <DataTable columns={mineCols} rows={mines} initialSortKey="daily_dispatch_tonnes" />
          </div>
        </>
      )}

      {tab === 'ports' && (
        <>
          <div className="grid-2">
            <div className="panel">
              <div className="panel-header"><div className="panel-title">Port-Wise Coal Imports (MTPA)</div></div>
              <HorizontalBarChart data={ports} labelKey="name" valueKey="import_volume_mtpa" color="#4C9BD6" unit=" Mt" />
            </div>
            <div className="panel">
              <div className="panel-header"><div className="panel-title">Terminal Utilization (%)</div></div>
              <HorizontalBarChart data={ports} labelKey="name" valueKey="utilization_pct" color="#EAB54D" unit="%" maxValue={100} />
            </div>
          </div>
          <div className="panel">
            <div className="panel-header"><div className="panel-title">Major Coal Import & Coastal Handling Ports</div></div>
            <DataTable columns={portCols} rows={ports} initialSortKey="import_volume_mtpa" />
          </div>
        </>
      )}

      {tab === 'dependency' && (
        <div className="panel">
          <div className="panel-header">
            <div>
              <div className="panel-title">Plant Supplier Dependency & Domestic/Import Mix</div>
              <div className="panel-sub">Identifies plants heavily reliant on a single origin mine or port</div>
            </div>
          </div>
          <DataTable columns={depCols} rows={supplier_dependency} pageSize={14} initialSortKey="max_single_source_pct" />
        </div>
      )}
    </div>
  );
}
