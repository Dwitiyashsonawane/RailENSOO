import React, { useEffect, useState } from 'react';
import { HorizontalBarChart, ShapBarChart } from '../components/Charts';
import { DataTable, RiskBadge } from '../components/DataTable';

export function RiskAnalysisPage({ riskData, onUpdateConfig }) {
  const [weights, setWeights] = useState(riskData?.config?.weights || {});
  const [selectedRoute, setSelectedRoute] = useState(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (riskData?.config?.weights) setWeights(riskData.config.weights);
    if (riskData?.routes?.length && !selectedRoute) {
      setSelectedRoute(riskData.routes[0]);
    }
  }, [riskData]);

  if (!riskData) return null;
  const { distribution, avg_composite_score, routes } = riskData;

  const weightKeys = [
    ['climate', 'Climate Risk'],
    ['transport', 'Transport Risk'],
    ['inventory', 'Inventory Risk'],
    ['supplier', 'Supplier Dependency'],
    ['demand', 'Demand Pressure'],
    ['alt_route', 'Alt Route Vulnerability'],
  ];

  const handleSaveWeights = async () => {
    setSaving(true);
    try {
      await onUpdateConfig({ weights });
    } finally {
      setSaving(false);
    }
  };

  const cols = [
    { key: 'corridor_code', label: 'Corridor', mono: true },
    { key: 'plant_name', label: 'Destination Plant' },
    { key: 'climate_risk', label: 'Climate', mono: true },
    { key: 'transport_risk', label: 'Transport', mono: true },
    { key: 'inventory_risk', label: 'Inventory', mono: true },
    { key: 'supplier_dependency_risk', label: 'Supplier', mono: true },
    { key: 'composite_score', label: 'Composite', mono: true, render: (v) => <b>{v}</b> },
    { key: 'risk_category', label: 'Class', render: (v) => <RiskBadge status={v} /> },
    { key: 'data_completeness_pct', label: 'Completeness', mono: true, render: (v) => `${v}%` },
  ];

  const active = routes.find((r) => r.route_id === selectedRoute?.route_id) || routes[0];

  const breakdownData = active
    ? [
        { label: 'Climate Exposure', value: active.climate_risk ?? 50 },
        { label: 'Transportation Risk', value: active.transport_risk ?? 50 },
        { label: 'Inventory Vulnerability', value: active.inventory_risk ?? 50 },
        { label: 'Supplier Dependency', value: active.supplier_dependency_risk ?? 50 },
        { label: 'Demand Pressure', value: active.demand_pressure_risk ?? 50 },
        { label: 'Alt Route Vulnerability', value: active.alt_route_vulnerability ?? 50 },
      ]
    : [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="kpi-grid">
        <div className="kpi-card coal">
          <div className="kpi-label">Avg Corridor Risk Score</div>
          <div className="kpi-value">{avg_composite_score} / 100</div>
          <div className="kpi-meta">Normalized 6-dimension weighted index</div>
        </div>
        <div className="kpi-card critical">
          <div className="kpi-label">Critical Corridors (75–100)</div>
          <div className="kpi-value">{distribution.CRITICAL || 0}</div>
          <div className="kpi-meta">Immediate operational mitigation required</div>
        </div>
        <div className="kpi-card warning">
          <div className="kpi-label">High Risk (50–74)</div>
          <div className="kpi-value">{distribution.HIGH || 0}</div>
          <div className="kpi-meta">{distribution.MODERATE || 0} Moderate · {distribution.LOW || 0} Low</div>
        </div>
        <div className="kpi-card blue">
          <div className="kpi-label">Explainability Coverage</div>
          <div className="kpi-value">{routes.filter((r) => r.shap_available).length} / {routes.length}</div>
          <div className="kpi-meta">Corridors backed by live TreeSHAP ML</div>
        </div>
      </div>

      {/* Configurable Weights Panel */}
      <div className="panel">
        <div className="panel-header">
          <div>
            <div className="panel-title">Configurable Risk Scoring Weights</div>
            <div className="panel-sub">Weights auto-normalize to 100%; missing inputs receive explicit 50/100 uncertainty proxy (never silent zero)</div>
          </div>
          <button className="btn btn-primary btn-sm" disabled={saving} onClick={handleSaveWeights}>
            {saving ? 'Recomputing...' : 'Save & Recompute Scores'}
          </button>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, minmax(0, 1fr))', gap: 10 }}>
          {weightKeys.map(([k, lbl]) => (
            <label key={k} style={{ fontSize: 11.5, color: '#91A0AF' }}>
              {lbl}
              <input
                className="input mono"
                type="number"
                step="0.05"
                min="0"
                max="1"
                style={{ width: '100%', marginTop: 4 }}
                value={weights[k] ?? 0}
                onChange={(e) => setWeights((prev) => ({ ...prev, [k]: Number(e.target.value) }))}
              />
            </label>
          ))}
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <div>
            <div className="panel-title">Supply Route Risk Matrix</div>
            <div className="panel-sub">Click any row to inspect component scores, causal explanation, mitigation, and TreeSHAP attributions</div>
          </div>
        </div>
        <DataTable columns={cols} rows={routes} pageSize={8} initialSortKey="composite_score" onRowClick={(row) => setSelectedRoute(row)} />
      </div>

      {active && (
        <div className="grid-2">
          <div className="panel-elevated">
            <div className="panel-header">
              <div>
                <div className="mono" style={{ fontSize: 11, color: '#D98B36' }}>{active.route_id} · {active.corridor_code}</div>
                <div style={{ fontWeight: 600, fontSize: 14 }}>{active.route_name}</div>
              </div>
              <RiskBadge status={active.risk_category} />
            </div>
            <HorizontalBarChart
              data={breakdownData}
              labelKey="label"
              valueKey="value"
              color={(item) => (item.value >= 75 ? '#E05252' : item.value >= 50 ? '#D98B36' : '#4C9BD6')}
              maxValue={100}
              height={180}
            />
            <div style={{ marginTop: 12, padding: 10, background: '#151F2B', borderRadius: 4, borderLeft: '3px solid #D98B36', fontSize: 12 }}>
              <b>Causal Risk Explanation:</b> {active.explanation_summary}
            </div>
            <div style={{ marginTop: 8, padding: 10, background: '#151F2B', borderRadius: 4, borderLeft: '3px solid #46B783', fontSize: 12 }}>
              <b>Recommended Mitigation:</b> {active.mitigation_recommendation}
            </div>
          </div>

          <div className="panel-elevated">
            <div className="panel-header">
              <div>
                <div className="panel-title">ML Climate-Corridor Explainability (TreeSHAP)</div>
                <div className="panel-sub">
                  {active.shap_available
                    ? `Trained XGBoost attribution for exposed segment ${active.shap_segment_id} (${active.shap_segment_name})`
                    : 'No trained Central India railway segment linked to this corridor — SHAP omitted (never fabricated)'}
                </div>
              </div>
            </div>
            {active.shap_available ? (
              <ShapBarChart contributions={active.shap_contributions} />
            ) : (
              <div className="panel" style={{ color: '#91A0AF', fontSize: 12 }}>
                Per RailENSO analytical standards, SHAP feature attributions are displayed exclusively when a corridor traverses a railway segment scored by the trained XGBoost climate-hazard model (`models/risk_model.pkl`).
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
