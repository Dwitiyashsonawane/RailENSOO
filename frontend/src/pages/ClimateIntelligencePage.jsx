import React, { useEffect, useState } from 'react';
import { HorizontalBarChart, MultiSeriesLineChart } from '../components/Charts';
import { RiskBadge } from '../components/DataTable';

export function ClimateIntelligencePage({ climateData, onEvaluateShift }) {
  const [enso, setEnso] = useState(0);
  const [iod, setIod] = useState(0);
  const [rainAno, setRainAno] = useState(0);
  const [tempAno, setTempAno] = useState(0);
  const [shiftResult, setShiftResult] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (climateData?.current_signal) {
      setEnso(climateData.current_signal.oni_enso_index ?? 0);
      setIod(climateData.current_signal.iod_dmi_index ?? 0);
    }
  }, [climateData?.snapshot_date]);
  if (!climateData) return null;
  const { current_signal, historical_series, forecast_horizon_1_6m, regional_exposure, exposed_coal_routes, global_feature_importance, scientific_framing } = climateData;

  const combinedSeries = historical_series.map((h) => ({ period: h.period_month, oni: h.oni_enso_index, roni: h.roni_index }));
  const fmt = (v, digits = 2) => v == null ? 'Unavailable' : Number(v).toFixed(digits);

  const handleEvaluate = async () => {
    setLoading(true);
    try {
      const res = await onEvaluateShift({
        enso_index: enso,
        iod_index: iod,
        rainfall_anomaly: rainAno,
        temperature_anomaly: tempAno,
      });
      setShiftResult(res);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="provenance-strip">
        <span><b>SCIENTIFIC FRAMING:</b> {scientific_framing}</span>
        <span className="badge badge-blue">Snapshot: {climateData.snapshot_date || 'No verified import'}</span>
      </div>
      <div className="provenance-strip" role="status">
        <span>Official ENSO status issued {current_signal?.issued_date || 'Unavailable'}. {current_signal?.stale ? 'This advisory is stale; refresh the source data.' : 'Observed indices and published outlooks have separate dates.'}</span>
        {current_signal?.source_url && <a href={current_signal.source_url} target="_blank" rel="noreferrer">NOAA source</a>}
      </div>

      <div className="kpi-grid">
        <div className="kpi-card blue">
          <div className="kpi-label">Current ENSO Phase</div>
          <div className="kpi-value">{current_signal?.enso_phase || 'Unverified'}</div>
          <div className="kpi-meta mono">ONI {fmt(current_signal?.oni_enso_index)} °C, {current_signal?.oni_season || 'no observation'}</div>
        </div>
        <div className="kpi-card coal">
          <div className="kpi-label">Indian Ocean Dipole (DMI)</div>
          <div className="kpi-value">{fmt(current_signal?.iod_dmi_index)} °C</div>
          <div className="kpi-meta">Weekly DMI ending {current_signal?.dmi_observation?.period_end || 'Unavailable'} (BOM)</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Southern Oscillation (SOI)</div>
          <div className="kpi-value">{fmt(current_signal?.soi_index, 1)}</div>
          <div className="kpi-meta">30-day Troup SOI to {current_signal?.soi_observation?.period_end || 'Unavailable'} (BOM)</div>
        </div>
        <div className="kpi-card warning">
          <div className="kpi-label">Relative Oceanic Niño Index</div>
          <div className="kpi-value">{fmt(current_signal?.roni_index)} °C</div>
          <div className="kpi-meta mono">RONI, {current_signal?.roni_season || 'Unavailable'}. Distinct from ONI.</div>
        </div>
      </div>
      <div className="panel" style={{ padding: 14 }}>
        <div className="panel-title">Published ENSO outlook</div>
        <p>{climateData.outlook?.summary || 'No verified outlook has been imported.'}</p>
        <div className="panel-sub">{climateData.outlook?.note} Issued {climateData.outlook?.issued_date || 'Unavailable'}.</div>
      </div>

      <div className="grid-2">
        <div className="panel">
          <div className="panel-header">
            <div>
              <div className="panel-title">Observed NOAA ONI and RONI seasonal indices</div>
              <div className="panel-sub">Three-month means plotted by centre month. Only completed published seasons; no synthetic forecast continuation.</div>
            </div>
          </div>
          <MultiSeriesLineChart
            xKey="period"
            zeroLine={true}
            series={[
              { key: 'oni', label: 'ENSO ONI', color: '#4C9BD6', data: combinedSeries },
              { key: 'roni', label: 'ENSO RONI', color: '#D98B36', data: combinedSeries },
            ]}
          />
        </div>

        <div className="panel">
          <div className="panel-header">
            <div>
              <div className="panel-title">XGBoost Corridor Model Global Importance</div>
              <div className="panel-sub">14-feature prototype classifier; saved accuracy is from synthetic demonstration data.</div>
            </div>
          </div>
          <HorizontalBarChart data={global_feature_importance.slice(0, 10)} labelKey="feature" valueKey="importance" color="#4C9BD6" height={225} />
        </div>
      </div>

      {/* Interactive XGBoost Climate Horizon Stress Check */}
      <div className="panel-elevated">
        <div className="panel-header">
          <div>
            <div className="panel-title">Seasonal Climate-to-Corridor Exposure Evaluator (XGBoost Inference)</div>
            <div className="panel-sub">What-if inputs start with the imported ONI and DMI. Rainfall and temperature changes are scenario assumptions. {climateData.model_data_note}</div>
          </div>
          <button className="btn btn-primary btn-sm" disabled={loading} onClick={handleEvaluate}>
            {loading ? 'Running XGBoost...' : 'Evaluate 36 Corridors'}
          </button>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 12 }}>
          <label style={{ fontSize: 11.5 }}>ENSO ONI: <b className="mono">{enso}</b>
            <input type="range" min="-4" max="4" step="0.01" style={{ width: '100%' }} value={enso} onChange={(e) => setEnso(Number(e.target.value))} />
          </label>
          <label style={{ fontSize: 11.5 }}>IOD DMI: <b className="mono">{iod}</b>
            <input type="range" min="-1.4" max="1.4" step="0.1" style={{ width: '100%' }} value={iod} onChange={(e) => setIod(Number(e.target.value))} />
          </label>
          <label style={{ fontSize: 11.5 }}>Rainfall Anomaly (σ): <b className="mono">{rainAno}</b>
            <input type="range" min="-2.5" max="3.5" step="0.1" style={{ width: '100%' }} value={rainAno} onChange={(e) => setRainAno(Number(e.target.value))} />
          </label>
          <label style={{ fontSize: 11.5 }}>Temp Anomaly (°C): <b className="mono">{tempAno}</b>
            <input type="range" min="-2.0" max="3.5" step="0.1" style={{ width: '100%' }} value={tempAno} onChange={(e) => setTempAno(Number(e.target.value))} />
          </label>
        </div>
        {shiftResult && (
          <div style={{ marginTop: 12, paddingTop: 10, borderTop: '1px solid #243344', display: 'flex', gap: 20, flexWrap: 'wrap', alignItems: 'center' }}>
            <div className="mono">Baseline Avg Risk: <b>{shiftResult.avg_baseline_pct}%</b></div>
            <div className="mono">Scenario Avg Risk: <b style={{ color: '#D98B36' }}>{shiftResult.avg_scenario_pct}%</b></div>
            <div className="mono">High-Risk Corridors: <b style={{ color: '#E05252' }}>{shiftResult.high_risk_count} / 36</b></div>
            <div className="panel-sub">Top Shift: {shiftResult.segments[0]?.name} ({shiftResult.segments[0]?.delta_pts >= 0 ? '+' : ''}{shiftResult.segments[0]?.delta_pts} pts)</div>
          </div>
        )}
      </div>

      {/* Regional Coal Basin & Port Climate Exposure Table */}
      <div className="panel">
        <div className="panel-header"><div className="panel-title">Regional Climate Exposure Across Coal Basins, Ports & Rail Corridors</div></div>
        <div className="panel-sub" style={{ padding: '0 14px 12px' }}>{climateData.regional_data_note}</div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr><th>Region / period</th><th>State</th><th>Monthly Rain (mm)</th><th>Rain Ano (σ)</th><th>Mean Temp (°C)</th><th>Rainfall Proxy</th><th>Heat Proxy</th><th>Cyclone Data</th><th>Mines / Ports Exposed</th></tr>
            </thead>
            <tbody>
              {regional_exposure.map((r) => (
                <tr key={r.observation_id}>
                  <td>{r.region_name}<div className="panel-sub">{r.period_start} to {r.period_end}</div></td>
                  <td>{r.state}</td>
                  <td className="mono">{r.rainfall_mm}</td>
                  <td className="mono">{r.rainfall_anomaly_sigma >= 0 ? '+' : ''}{r.rainfall_anomaly_sigma}</td>
                  <td className="mono">{r.temperature_c}</td>
                  <td><RiskBadge status={r.flood_exposure_idx >= 0.65 ? 'HIGH' : r.flood_exposure_idx >= 0.45 ? 'MODERATE' : 'LOW'} /></td>
                  <td><RiskBadge status={r.heatwave_exposure_idx >= 0.65 ? 'HIGH' : r.heatwave_exposure_idx >= 0.45 ? 'MODERATE' : 'LOW'} /></td>
                  <td className="mono">{r.cyclone_port_exposure_idx == null ? 'Unavailable' : `${(r.cyclone_port_exposure_idx * 100).toFixed(0)}%`}</td>
                  <td style={{ fontSize: 11, color: '#91A0AF' }}>{[...r.mines_in_region, ...r.ports_in_region].join(', ') || 'Corridor Transit'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
