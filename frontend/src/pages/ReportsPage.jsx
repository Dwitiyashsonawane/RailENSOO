import React, { useEffect, useState } from 'react';
import { Download, FileText } from 'lucide-react';
import { api } from '../api/client';
import { HorizontalBarChart } from '../components/Charts';

export function ReportsPage({ reportTypes, states = [] }) {
  const [reportType, setReportType] = useState('power_plant_risk');
  const [stateFilter, setStateFilter] = useState('ALL');
  const [preview, setPreview] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api.reportPreview(reportType, stateFilter)
      .then((res) => { if (active) setPreview(res); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [reportType, stateFilter]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="panel" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
          <label style={{ fontSize: 12 }}>
            Report Type:{' '}
            <select className="select" value={reportType} onChange={(e) => setReportType(e.target.value)}>
              {reportTypes.map((rt) => (
                <option key={rt.id} value={rt.id}>{rt.title}</option>
              ))}
            </select>
          </label>
          <label style={{ fontSize: 12 }}>
            State Filter:{' '}
            <select className="select" value={stateFilter} onChange={(e) => setStateFilter(e.target.value)}>
              <option value="ALL">All India / Network</option>
              {states.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </label>
        </div>

        <div style={{ display: 'flex', gap: 8 }}>
          <a className="btn" href={api.reportCsvUrl(reportType, stateFilter)} download>
            <Download size={14} /> Export CSV
          </a>
          <a className="btn btn-primary" href={api.reportPdfUrl(reportType, stateFilter)} download>
            <FileText size={14} /> Export PDF Report
          </a>
        </div>
      </div>

      {loading && <div className="panel">Generating report preview...</div>}

      {preview && !loading && (
        <div className="panel-elevated" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={{ borderBottom: '1px solid #243344', paddingBottom: 10 }}>
            <div className="mono" style={{ fontSize: 10.5, color: '#D98B36' }}>RAILENSO INTELLIGENCE REPORT PREVIEW</div>
            <h3 style={{ fontSize: 17, marginTop: 2 }}>{preview.title}</h3>
            <div className="mono" style={{ fontSize: 11, color: '#91A0AF', marginTop: 4 }}>
              Generated: {preview.generated_at} · Filter: {preview.applied_filters.state} · Coverage: {preview.data_coverage}
            </div>
          </div>

          <div className="grid-2">
            <div className="panel">
              <div className="panel-header"><div className="panel-title">Main Analytical Findings</div></div>
              {preview.main_findings.map((f, i) => (
                <div key={i} style={{ fontSize: 12.5, marginBottom: 6 }}>• {f}</div>
              ))}
              <div style={{ marginTop: 12, paddingTop: 8, borderTop: '1px solid #243344', fontSize: 11.5, color: '#91A0AF' }}>
                <b>Methodology:</b> {preview.methodology}
              </div>
              <div style={{ marginTop: 6, fontSize: 11.5, color: '#EAB54D' }}>
                <b>Limitations:</b> {preview.limitations}
              </div>
            </div>

            <div className="panel">
              <div className="panel-header"><div className="panel-title">{preview.chart.title}</div></div>
              <HorizontalBarChart
                data={(preview.chart.labels || []).map((lbl, idx) => ({ label: lbl, value: preview.chart.values[idx] }))}
                labelKey="label"
                valueKey="value"
                color="#D98B36"
                height={220}
              />
            </div>
          </div>

          <div className="panel">
            <div className="panel-header"><div className="panel-title">Report Data Table ({preview.rows.length} rows)</div></div>
            <div className="table-wrap">
              {preview.rows.length > 0 ? (
                <table className="data-table">
                  <thead>
                    <tr>{Object.keys(preview.rows[0]).map((k) => <th key={k}>{k}</th>)}</tr>
                  </thead>
                  <tbody>
                    {preview.rows.map((r, i) => (
                      <tr key={i}>
                        {Object.values(r).map((val, j) => <td key={j} className={typeof val === 'number' ? 'mono' : ''}>{String(val)}</td>)}
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <div style={{ padding: 16, color: '#91A0AF' }}>No records match the selected filter.</div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
