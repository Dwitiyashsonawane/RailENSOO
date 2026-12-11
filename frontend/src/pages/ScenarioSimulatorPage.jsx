import React, { useEffect, useState } from 'react';
import { Play } from 'lucide-react';
import { RiskBadge } from '../components/DataTable';

export function ScenarioSimulatorPage({ mapData, savedScenarios, onRunScenario, climateSignal }) {
  const [scenarioType, setScenarioType] = useState('RAIL_DISRUPTION');
  const [targetId, setTargetId] = useState('RTE-WAR-SAT-GHAT');
  const [durationDays, setDurationDays] = useState(5);
  const [disruptionPct, setDisruptionPct] = useState(100);
  const [ensoIdx, setEnsoIdx] = useState(0);
  const [iodIdx, setIodIdx] = useState(0);
  const [rainAno, setRainAno] = useState(0);
  const [tempAno, setTempAno] = useState(0);
  useEffect(() => {
    if (climateSignal) {
      setEnsoIdx(climateSignal.oni_enso_index ?? 0);
      setIodIdx(climateSignal.iod_dmi_index ?? 0);
    }
  }, [climateSignal?.issued_date]);
  const [result, setResult] = useState(null);
  const [running, setRunning] = useState(false);

  const routes = mapData?.routes || [];
  const ports = mapData?.ports || [];
  const mines = mapData?.mines || [];
  const segments = mapData?.railway_segments || [];

  useEffect(() => {
    if (scenarioType === 'RAIL_DISRUPTION' && routes.length) setTargetId(routes[0].route_id);
    if (scenarioType === 'PORT_DELAY' && ports.length) setTargetId(ports[0].port_id);
    if (scenarioType === 'MINE_REDUCTION' && mines.length) setTargetId(mines[0].mine_id);
    if (scenarioType === 'CLIMATE_FORCING') setTargetId('ALL');
  }, [scenarioType, routes.length, ports.length, mines.length]);

  const handleRun = async () => {
    setRunning(true);
    try {
      const payload = {
        scenario_type: scenarioType,
        target_id: targetId,
        duration_days: durationDays,
        disruption_pct: disruptionPct,
        enso_index: scenarioType === 'CLIMATE_FORCING' ? ensoIdx : null,
        iod_index: scenarioType === 'CLIMATE_FORCING' ? iodIdx : null,
        rainfall_anomaly: scenarioType === 'CLIMATE_FORCING' ? rainAno : null,
        temperature_anomaly: scenarioType === 'CLIMATE_FORCING' ? tempAno : null,
      };
      const res = await onRunScenario(payload);
      setResult(res);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="provenance-strip">
        <span><b>WHAT-IF SIMULATION ENGINE:</b> Deterministic supply-balance & NetworkX rerouting computed from stored database relationships (Classification: 5_SCENARIO_ASSUMPTION).</span>
      </div>

      {/* Scenario Builder */}
      <div className="panel-elevated">
        <div className="panel-header">
          <div>
            <div className="panel-title">Configure Disruption Scenario</div>
            <div className="panel-sub">Select infrastructure node, climate forcing, duration & capacity drop</div>
          </div>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            <button className="btn btn-sm" onClick={() => { setScenarioType('RAIL_DISRUPTION'); setTargetId('RTE-WAR-SAT-GHAT'); setDurationDays(5); setDisruptionPct(100); }}>
              Preset: 5d Rail Outage
            </button>
            <button className="btn btn-sm" onClick={() => { setScenarioType('PORT_DELAY'); setTargetId('PORT-MUN-06'); setDurationDays(7); setDisruptionPct(80); }}>
              Preset: 7d Port Delay
            </button>
            <button className="btn btn-sm" onClick={() => { setScenarioType('MINE_REDUCTION'); setTargetId('MINE-KOR-06'); setDurationDays(10); setDisruptionPct(20); }}>
              Preset: 20% Mine Cut
            </button>
            <button className="btn btn-sm" onClick={() => { setScenarioType('CLIMATE_FORCING'); setTargetId('ALL'); setDurationDays(7); setEnsoIdx(-1.8); setIodIdx(0.85); setRainAno(2.4); }}>
              Hypothetical: Extreme La Niña Monsoon
            </button>
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 12, marginBottom: 12 }}>
          <label style={{ fontSize: 11.5 }}>
            Scenario Type
            <select className="select" style={{ width: '100%', marginTop: 4 }} value={scenarioType} onChange={(e) => setScenarioType(e.target.value)}>
              <option value="RAIL_DISRUPTION">1. Railway Corridor / Segment Disruption</option>
              <option value="PORT_DELAY">2. Port Operational Delay</option>
              <option value="MINE_REDUCTION">3. Mine Dispatch Reduction</option>
              <option value="CLIMATE_FORCING">4. Climate-Forced Corridor Disruption (ML)</option>
            </select>
          </label>

          <label style={{ fontSize: 11.5 }}>
            Target Facility / Corridor
            <select className="select" style={{ width: '100%', marginTop: 4 }} value={targetId} onChange={(e) => setTargetId(e.target.value)}>
              {scenarioType === 'RAIL_DISRUPTION' && (
                <>
                  {routes.map((r) => <option key={r.route_id} value={r.route_id}>{r.corridor_code}: {r.route_name}</option>)}
                  {segments.map((s) => <option key={s.segment_id} value={s.segment_id}>Segment {s.segment_id}: {s.name}</option>)}
                </>
              )}
              {scenarioType === 'PORT_DELAY' && ports.map((p) => <option key={p.port_id} value={p.port_id}>{p.name}</option>)}
              {scenarioType === 'MINE_REDUCTION' && mines.map((m) => <option key={m.mine_id} value={m.mine_id}>{m.name}</option>)}
              {scenarioType === 'CLIMATE_FORCING' && (
                <>
                  <option value="ALL">All Exposed Central India Rail Corridors</option>
                  {segments.map((s) => <option key={s.segment_id} value={s.segment_id}>{s.segment_id}: {s.name}</option>)}
                </>
              )}
            </select>
          </label>

          <label style={{ fontSize: 11.5 }}>
            Duration (Days)
            <input className="input mono" type="number" min="1" max="60" style={{ width: '100%', marginTop: 4 }} value={durationDays} onChange={(e) => setDurationDays(Number(e.target.value))} />
          </label>

          {scenarioType !== 'CLIMATE_FORCING' ? (
            <label style={{ fontSize: 11.5 }}>
              Flow Reduction (%)
              <input className="input mono" type="number" min="5" max="100" step="5" style={{ width: '100%', marginTop: 4 }} value={disruptionPct} onChange={(e) => setDisruptionPct(Number(e.target.value))} />
            </label>
          ) : (
            <label style={{ fontSize: 11.5 }}>
              Rainfall Anomaly (σ)
              <input className="input mono" type="number" min="-2.5" max="3.5" step="0.2" style={{ width: '100%', marginTop: 4 }} value={rainAno} onChange={(e) => setRainAno(Number(e.target.value))} />
            </label>
          )}
        </div>

        {scenarioType === 'CLIMATE_FORCING' && (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 12, marginBottom: 12 }}>
            <label style={{ fontSize: 11.5 }}>ENSO ONI: <input className="input mono" type="number" step="0.1" min="-4" max="4" style={{ width: '100%', marginTop: 4 }} value={ensoIdx} onChange={(e) => setEnsoIdx(Number(e.target.value))} /></label>
            <label style={{ fontSize: 11.5 }}>IOD DMI: <input className="input mono" type="number" step="0.1" min="-1.5" max="1.5" style={{ width: '100%', marginTop: 4 }} value={iodIdx} onChange={(e) => setIodIdx(Number(e.target.value))} /></label>
            <label style={{ fontSize: 11.5 }}>Temp Anomaly (°C): <input className="input mono" type="number" step="0.1" min="-2.0" max="3.5" style={{ width: '100%', marginTop: 4 }} value={tempAno} onChange={(e) => setTempAno(Number(e.target.value))} /></label>
          </div>
        )}

        <button className="btn btn-primary" disabled={running} onClick={handleRun}>
          <Play size={14} /> {running ? 'Simulating Network Impact...' : 'Run What-If Simulation'}
        </button>
      </div>

      {/* Simulation Result */}
      {result && (
        <>
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">Affected Power Plants</div>
              <div className="kpi-value">{result.baseline.affected_plants_count}</div>
              <div className="kpi-meta">{result.simulated.plants_dropping_critical} dropping into Critical (&lt;3d)</div>
            </div>
            <div className="kpi-card critical">
              <div className="kpi-label">Disrupted Coal Volume</div>
              <div className="kpi-value">{Number(result.simulated.total_disrupted_tonnes).toLocaleString()} t</div>
              <div className="kpi-meta">Expected supply gap: {Number(result.simulated.total_supply_gap_tonnes).toLocaleString()} t</div>
            </div>
            <div className="kpi-card warning">
              <div className="kpi-label">Inventory Cover Shift</div>
              <div className="kpi-value">{result.baseline.avg_inventory_days}d → {result.simulated.avg_inventory_days}d</div>
              <div className="kpi-meta mono">Delta: {result.difference.inventory_days_change} days</div>
            </div>
            <div className="kpi-card coal">
              <div className="kpi-label">Composite Risk Shift</div>
              <div className="kpi-value">{result.baseline.avg_risk_score} → {result.simulated.avg_risk_score}</div>
              <div className="kpi-meta mono">Delta: +{result.difference.risk_score_change} pts</div>
            </div>
          </div>

          <div className="panel">
            <div className="panel-header"><div className="panel-title">Affected Power Plants — Baseline vs Simulated Impact</div></div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr><th>Plant</th><th>State</th><th>Baseline Cover</th><th>Simulated Cover</th><th>Disrupted (t)</th><th>Supply Gap (t)</th><th>Alt Spare (t/d)</th><th>Reroutable</th><th>Post Status</th></tr>
                </thead>
                <tbody>
                  {result.affected_plants.map((ap) => (
                    <tr key={ap.plant_id}>
                      <td>{ap.plant_name}</td>
                      <td>{ap.state}</td>
                      <td className="mono">{ap.baseline_coverage_days} d</td>
                      <td className="mono" style={{ color: ap.simulated_coverage_days < 3 ? '#E05252' : '#EAB54D' }}>{ap.simulated_coverage_days} d</td>
                      <td className="mono">{Number(ap.total_disrupted_tonnes).toLocaleString()}</td>
                      <td className="mono">{Number(ap.expected_supply_gap_tonnes).toLocaleString()}</td>
                      <td className="mono">{Number(ap.alternative_spare_capacity_tpd).toLocaleString()}</td>
                      <td className="mono">{ap.reroutable_pct}%</td>
                      <td><RiskBadge status={ap.post_scenario_status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="grid-2">
            <div className="panel">
              <div className="panel-header"><div className="panel-title">Mitigation Recommendations</div></div>
              {result.mitigation_recommendations.map((m, i) => (
                <div key={i} style={{ padding: '7px 10px', marginBottom: 6, background: '#1C2936', borderLeft: '3px solid #46B783', borderRadius: 3, fontSize: 12 }}>
                  {m}
                </div>
              ))}
            </div>
            <div className="panel">
              <div className="panel-header"><div className="panel-title">Explicit Scenario Assumptions</div></div>
              {result.assumptions.map((a, i) => (
                <div key={i} style={{ padding: '6px 0', borderBottom: '1px solid #243344', fontSize: 12, color: '#91A0AF' }}>
                  • {a}
                </div>
              ))}
            </div>
          </div>
        </>
      )}

      {savedScenarios?.length > 0 && (
        <div className="panel">
          <div className="panel-header"><div className="panel-title">Saved Simulation Log ({savedScenarios.length})</div></div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr><th>ID</th><th>Scenario Name</th><th>Type</th><th>Disrupted (t)</th><th>Supply Gap (t)</th><th>Inv Days Δ</th><th>Risk Δ</th></tr>
              </thead>
              <tbody>
                {savedScenarios.map((s) => (
                  <tr key={s.scenario_id} className="clickable" onClick={() => setResult(s)}>
                    <td className="mono">{s.scenario_id}</td>
                    <td>{s.scenario_name}</td>
                    <td><span className="badge badge-blue">{s.scenario_type}</span></td>
                    <td className="mono">{Number(s.simulated.total_disrupted_tonnes).toLocaleString()}</td>
                    <td className="mono">{Number(s.simulated.total_supply_gap_tonnes).toLocaleString()}</td>
                    <td className="mono">{s.difference.inventory_days_change} d</td>
                    <td className="mono">+{s.difference.risk_score_change}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
