import React from 'react';
import { MultiSeriesLineChart } from '../components/Charts';
import { RiskBadge } from '../components/DataTable';

export function InventoryDemandPage({ inventoryData, onFilterChange }) {
  if (!inventoryData || !inventoryData.selected_plant) return null;
  const { plants, selected_plant, backtest_actual_vs_predicted, forecast_series, model_evaluation, selected_model, recommended_model, methodology_note } = inventoryData;

  const combinedChartData = [
    ...backtest_actual_vs_predicted.map((b) => ({
      date: b.date,
      actual: b.actual_tonnes,
      predicted: b.predicted_tonnes,
      forecast: null,
    })),
    ...forecast_series.map((f) => ({
      date: f.date,
      actual: null,
      predicted: null,
      forecast: f.predicted_consumption_tonnes,
    })),
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="provenance-strip">
        <span><b>DISTINCTION NOTICE:</b> {methodology_note}</span>
        <span className="badge badge-blue">Recommended: {recommended_model.replace(/_/g, ' ')}</span>
      </div>

      {/* Controls */}
      <div className="panel" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
        <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
          <label style={{ fontSize: 12 }}>
            Thermal Plant:{' '}
            <select
              className="select"
              value={selected_plant.plant_id}
              onChange={(e) => onFilterChange({ plantId: e.target.value })}
            >
              {plants.map((p) => (
                <option key={p.plant_id} value={p.plant_id}>
                  {p.name} ({p.coverage_days}d)
                </option>
              ))}
            </select>
          </label>

          <label style={{ fontSize: 12 }}>
            Forecasting Model:{' '}
            <select
              className="select"
              value={selected_model}
              onChange={(e) => onFilterChange({ modelChoice: e.target.value })}
            >
              <option value="moving_average_7d">Baseline: 7-Day Moving Average</option>
              <option value="ridge_regression">Linear / Ridge Regression</option>
              <option value="random_forest">Random Forest Regressor</option>
            </select>
          </label>
        </div>

        <div className="mono" style={{ fontSize: 12 }}>
          Current Stock: <b>{Number(selected_plant.stock_tonnes).toLocaleString()} t</b> ({selected_plant.coverage_days} days){' '}
          <RiskBadge status={selected_plant.inventory_status} />
        </div>
      </div>

      {/* Model Evaluation Cards */}
      <div className="grid-3">
        {Object.entries(model_evaluation).map(([mName, mVals]) => (
          <div key={mName} className={`kpi-card ${mName === selected_model ? 'coal' : ''}`}>
            <div className="kpi-label">{mName.replace(/_/g, ' ')}</div>
            <div className="kpi-value">MAPE {mVals.mape_pct}%</div>
            <div className="kpi-meta mono">MAE: {mVals.mae} t/d · RMSE: {mVals.rmse} t/d</div>
          </div>
        ))}
      </div>

      <div className="grid-2">
        <div className="panel">
          <div className="panel-header">
            <div>
              <div className="panel-title">Historical Backtest vs Forward Consumption Forecast</div>
              <div className="panel-sub">Left: Historical actual vs fitted | Shaded Right: Forward model forecast</div>
            </div>
          </div>
          <MultiSeriesLineChart
            xKey="date"
            splitAfterIndex={backtest_actual_vs_predicted.length}
            series={[
              { key: 'actual', label: 'Historical Actual (t/d)', color: '#EDF2F7', data: combinedChartData },
              { key: 'predicted', label: 'Backtest Predicted (t/d)', color: '#EAB54D', dashed: true, data: combinedChartData },
              { key: 'forecast', label: 'Forecast Demand (t/d)', color: '#4C9BD6', data: combinedChartData },
            ]}
          />
        </div>

        <div className="panel">
          <div className="panel-header">
            <div>
              <div className="panel-title">14-Day Projected Coal Stock Trajectory</div>
              <div className="panel-sub">Scenario Assumption: trailing 14d incoming rake average persists</div>
            </div>
          </div>
          <MultiSeriesLineChart
            xKey="date"
            series={[
              { key: 'projected_coverage_days', label: 'Projected Stock Cover (Days)', color: '#46B783', data: forecast_series },
            ]}
          />
        </div>
      </div>

      <div className="panel">
        <div className="panel-header"><div className="panel-title">Plant Inventory Balance Sheet (All 14 Plants)</div></div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr><th>Plant</th><th>State</th><th>Stock (t)</th><th>Daily Burn (t)</th><th>Incoming (t/d)</th><th>Shortage (t/d)</th><th>Coverage (Days)</th><th>Status</th></tr>
            </thead>
            <tbody>
              {plants.map((p) => (
                <tr key={p.plant_id} className="clickable" onClick={() => onFilterChange({ plantId: p.plant_id })}>
                  <td>{p.name}</td>
                  <td>{p.state}</td>
                  <td className="mono">{Number(p.stock_tonnes).toLocaleString()}</td>
                  <td className="mono">{Number(p.daily_consumption_tonnes).toLocaleString()}</td>
                  <td className="mono">{Number(p.incoming_tonnes).toLocaleString()}</td>
                  <td className="mono" style={{ color: p.projected_shortage_tpd > 0 ? '#E05252' : '#46B783' }}>{p.projected_shortage_tpd}</td>
                  <td className="mono">{p.coverage_days}</td>
                  <td><RiskBadge status={p.inventory_status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
