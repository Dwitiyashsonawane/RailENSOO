import React, { useState } from 'react';
import { HorizontalBarChart, MultiSeriesLineChart } from '../components/Charts';
import { DataTable, RiskBadge } from '../components/DataTable';

export function PowerPlantsPage({ plantsData, selectedPlantDetail, onSelectPlant, onApplyThresholds }) {
  const [crit, setCrit] = useState(plantsData?.thresholds?.critical_days ?? 3.0);
  const [high, setHigh] = useState(plantsData?.thresholds?.high_days ?? 5.0);
  const [mod, setMod] = useState(plantsData?.thresholds?.moderate_days ?? 10.0);

  if (!plantsData) return null;
  const { plants } = plantsData;

  const cols = [
    { key: 'plant_id', label: 'ID', mono: true },
    { key: 'name', label: 'Power Station' },
    { key: 'state', label: 'State' },
    { key: 'installed_capacity_mw', label: 'MW', mono: true },
    { key: 'daily_consumption_tonnes', label: 'Burn (t/d)', mono: true, render: (v) => Number(v).toLocaleString() },
    { key: 'stock_tonnes', label: 'Stock (t)', mono: true, render: (v) => Number(v).toLocaleString() },
    { key: 'computed_coverage_days', label: 'Cover (Days)', mono: true, render: (v) => <b>{v} d</b> },
    { key: 'daily_supply_gap_tonnes', label: 'Supply Gap (t/d)', mono: true, render: (v) => <span style={{ color: v > 0 ? '#E05252' : '#46B783' }}>{v > 0 ? `+${v}` : v}</span> },
    { key: 'max_supplier_dependency_pct', label: 'Top Supplier %', mono: true, render: (v) => `${v}%` },
    { key: 'dynamic_status', label: 'Status', render: (v) => <RiskBadge status={v} /> },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      {/* Configurable Inventory Threshold Bar */}
      <div className="panel" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <div className="panel-title">Configurable Inventory Status Thresholds (Days)</div>
          <div className="panel-sub">Adjust demonstration classification rules for plant stock coverage</div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <label style={{ fontSize: 11.5 }}>Critical &lt; <input className="input mono" type="number" step="0.5" min="1" max="10" style={{ width: 62 }} value={crit} onChange={(e) => setCrit(Number(e.target.value))} /> d</label>
          <label style={{ fontSize: 11.5 }}>High Risk &lt; <input className="input mono" type="number" step="0.5" min="2" max="15" style={{ width: 62 }} value={high} onChange={(e) => setHigh(Number(e.target.value))} /> d</label>
          <label style={{ fontSize: 11.5 }}>Moderate &lt; <input className="input mono" type="number" step="0.5" min="4" max="25" style={{ width: 62 }} value={mod} onChange={(e) => setMod(Number(e.target.value))} /> d</label>
          <button className="btn btn-primary btn-sm" onClick={() => onApplyThresholds({ critical_days: crit, high_days: high, moderate_days: mod })}>
            Apply Thresholds
          </button>
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <div>
            <div className="panel-title">Thermal Power Plant Coal Intelligence Directory</div>
            <div className="panel-sub">Click any plant row to inspect 90-day stock trends, supplier breakdown & alternative sources</div>
          </div>
        </div>
        <DataTable columns={cols} rows={plants} pageSize={10} initialSortKey="computed_coverage_days" initialSortDir="asc" onRowClick={(row) => onSelectPlant(row.plant_id)} />
      </div>

      {/* Selected Plant Detail Drilldown */}
      {selectedPlantDetail && (
        <div className="panel-elevated">
          <div className="panel-header">
            <div>
              <div className="mono" style={{ fontSize: 11, color: '#D98B36' }}>PLANT DEEP DIVE · {selectedPlantDetail.plant_id}</div>
              <h3 style={{ fontSize: 17 }}>{selectedPlantDetail.name} ({selectedPlantDetail.operator} · {selectedPlantDetail.state})</h3>
            </div>
            <RiskBadge status={selectedPlantDetail.dynamic_status} />
          </div>

          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">Installed Capacity</div>
              <div className="kpi-value">{selectedPlantDetail.installed_capacity_mw} MW</div>
              <div className="kpi-meta">{selectedPlantDetail.plant_type}</div>
            </div>
            <div className="kpi-card coal">
              <div className="kpi-label">Current Stock & Cover</div>
              <div className="kpi-value">{selectedPlantDetail.computed_coverage_days} days</div>
              <div className="kpi-meta">{Number(selectedPlantDetail.stock_tonnes).toLocaleString()} tonnes available</div>
            </div>
            <div className="kpi-card blue">
              <div className="kpi-label">Daily Burn vs Incoming</div>
              <div className="kpi-value">{Number(selectedPlantDetail.daily_consumption_tonnes).toLocaleString()} t/d</div>
              <div className="kpi-meta">Incoming avg: {Number(selectedPlantDetail.incoming_tonnes).toLocaleString()} t/d</div>
            </div>
            <div className={`kpi-card ${selectedPlantDetail.daily_supply_gap_tonnes > 0 ? 'critical' : 'healthy'}`}>
              <div className="kpi-label">Daily Supply Gap</div>
              <div className="kpi-value">{selectedPlantDetail.daily_supply_gap_tonnes > 0 ? `+${selectedPlantDetail.daily_supply_gap_tonnes}` : selectedPlantDetail.daily_supply_gap_tonnes} t/d</div>
              <div className="kpi-meta">Max Corridor Risk: {selectedPlantDetail.max_corridor_risk}/100</div>
            </div>
          </div>

          <div className="grid-2">
            <div className="panel">
              <div className="panel-header"><div className="panel-title">90-Day Coal Stock & Consumption Trend</div></div>
              <MultiSeriesLineChart
                xKey="observation_date"
                series={[
                  { key: 'coal_consumed_tonnes', label: 'Daily Burn (t)', color: '#D98B36', data: selectedPlantDetail.history_90d },
                  { key: 'incoming_tonnes', label: 'Incoming Receipts (t)', color: '#46B783', data: selectedPlantDetail.history_90d },
                ]}
              />
            </div>

            <div className="panel">
              <div className="panel-header"><div className="panel-title">Supplier Breakdown & Alternative Sourcing</div></div>
              <HorizontalBarChart
                data={selectedPlantDetail.suppliers}
                labelKey="origin_name"
                valueKey="supply_share_pct"
                color="#4C9BD6"
                unit="%"
                maxValue={100}
                height={130}
              />
              <div style={{ marginTop: 12, paddingTop: 10, borderTop: '1px solid #243344' }}>
                <div className="panel-title" style={{ fontSize: 11.5, marginBottom: 6 }}>Nearest Candidate Alternative Mines</div>
                {selectedPlantDetail.alternative_sources?.map((alt) => (
                  <div key={alt.origin_id} className="mono" style={{ fontSize: 11.5, display: 'flex', justifyContent: 'space-between', padding: '4px 0', borderBottom: '1px solid #1C2936' }}>
                    <span>{alt.name} ({alt.state})</span>
                    <span style={{ color: '#46B783' }}>~{alt.estimated_rail_km} km · +{Number(alt.available_capacity_tpd).toLocaleString()} t/d est.</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
