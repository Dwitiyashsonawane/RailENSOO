import React, { useState } from 'react';

export function HorizontalBarChart({ data = [], labelKey = 'label', valueKey = 'value', color = '#D98B36', unit = '', maxValue = null, height = 240 }) {
  const [hoverIdx, setHoverIdx] = useState(null);
  if (!data.length) return <div className="panel-sub">No chart data available.</div>;

  const maxVal = maxValue ?? Math.max(...data.map((d) => Number(d[valueKey]) || 0), 1);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 7, maxHeight: height, overflowY: 'auto', paddingRight: 4 }}>
      {data.map((item, idx) => {
        const val = Number(item[valueKey]) || 0;
        const pct = Math.max(2, Math.min(100, (val / maxVal) * 100));
        const barColor = typeof color === 'function' ? color(item) : color;
        return (
          <div
            key={`${item[labelKey]}-${idx}`}
            onMouseEnter={() => setHoverIdx(idx)}
            onMouseLeave={() => setHoverIdx(null)}
            style={{
              display: 'grid',
              gridTemplateColumns: '145px 1fr 78px',
              alignItems: 'center',
              gap: 8,
              padding: '2px 4px',
              background: hoverIdx === idx ? 'rgba(76,155,214,0.08)' : 'transparent',
              borderRadius: 3,
            }}
          >
            <div title={String(item[labelKey])} style={{ fontSize: 11.5, color: '#CBD5E1', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
              {item[labelKey]}
            </div>
            <div style={{ height: 10, background: '#0B1017', borderRadius: 2, border: '1px solid #243344', overflow: 'hidden' }}>
              <div style={{ width: `${pct}%`, height: '100%', background: barColor }} />
            </div>
            <div className="mono" style={{ fontSize: 11.5, textAlign: 'right', color: '#EDF2F7' }}>
              {val.toLocaleString(undefined, { maximumFractionDigits: 1 })}{unit}
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function StackedMonthlyChart({ data = [], height = 220 }) {
  const [hover, setHover] = useState(null);
  if (!data.length) return <div className="panel-sub">No monthly dispatch data in range.</div>;

  const w = 640;
  const h = height;
  const pad = { top: 18, right: 14, bottom: 32, left: 48 };
  const plotW = w - pad.left - pad.right;
  const plotH = h - pad.top - pad.bottom;

  const maxTotal = Math.max(...data.map((d) => Number(d.total_tonnes) || 0), 1);
  const barW = Math.max(6, (plotW / data.length) * 0.66);
  const stepX = plotW / data.length;

  return (
    <div style={{ position: 'relative' }}>
      <svg viewBox={`0 0 ${w} ${h}`} style={{ width: '100%', height: 'auto', display: 'block' }}>
        {[0, 0.25, 0.5, 0.75, 1].map((t) => {
          const y = pad.top + plotH * (1 - t);
          return (
            <g key={t}>
              <line x1={pad.left} x2={w - pad.right} y1={y} y2={y} stroke="#243344" strokeDasharray="3,3" />
              <text x={pad.left - 6} y={y + 3} textAnchor="end" fill="#91A0AF" fontSize="9.5" fontFamily="IBM Plex Mono">
                {((maxTotal * t) / 1e6).toFixed(1)}M
              </text>
            </g>
          );
        })}

        {data.map((d, i) => {
          const x = pad.left + i * stepX + (stepX - barW) / 2;
          const domH = ((Number(d.domestic_tonnes) || 0) / maxTotal) * plotH;
          const impH = ((Number(d.imported_tonnes) || 0) / maxTotal) * plotH;
          const yDom = pad.top + plotH - domH;
          const yImp = yDom - impH;
          return (
            <g key={d.period_month} onMouseEnter={() => setHover({ ...d, idx: i })} onMouseLeave={() => setHover(null)}>
              <rect x={x} y={yDom} width={barW} height={Math.max(1, domH)} fill="#D98B36" rx="1" />
              <rect x={x} y={yImp} width={barW} height={Math.max(0, impH)} fill="#4C9BD6" rx="1" />
              {(i % 2 === 0 || data.length <= 10) && (
                <text x={x + barW / 2} y={h - 10} textAnchor="middle" fill="#91A0AF" fontSize="9" fontFamily="IBM Plex Mono">
                  {d.period_month.slice(2)}
                </text>
              )}
            </g>
          );
        })}
      </svg>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 11, color: '#91A0AF', marginTop: 4 }}>
        <div style={{ display: 'flex', gap: 14 }}>
          <span><span style={{ color: '#D98B36' }}>■</span> Domestic Rail/MGR</span>
          <span><span style={{ color: '#4C9BD6' }}>■</span> Imported Port-Rail</span>
        </div>
        {hover && (
          <div className="mono" style={{ color: '#EDF2F7' }}>
            {hover.period_month}: {(hover.total_tonnes / 1e6).toFixed(2)} Mt (Dom {(hover.domestic_tonnes / 1e6).toFixed(2)} / Imp {(hover.imported_tonnes / 1e6).toFixed(2)})
          </div>
        )}
      </div>
    </div>
  );
}

export function MultiSeriesLineChart({
  series = [],
  xKey = 'date',
  zeroLine = false,
  height = 220,
  yUnit = '',
  splitAfterIndex = null,
}) {
  const [hoverIdx, setHoverIdx] = useState(null);
  const pointsCount = series[0]?.data?.length || 0;
  if (!pointsCount) return <div className="panel-sub">No time-series records available.</div>;

  const w = 680;
  const h = height;
  const pad = { top: 18, right: 16, bottom: 30, left: 52 };
  const plotW = w - pad.left - pad.right;
  const plotH = h - pad.top - pad.bottom;

  const allVals = series.flatMap((s) => s.data.map((d) => Number(d[s.key]))).filter((v) => !Number.isNaN(v));
  let minV = Math.min(...allVals);
  let maxV = Math.max(...allVals);
  if (zeroLine) {
    minV = Math.min(minV, -0.5);
    maxV = Math.max(maxV, 0.5);
  }
  const span = Math.max(maxV - minV, 1e-3);
  const mapX = (i) => pad.left + (i / Math.max(pointsCount - 1, 1)) * plotW;
  const mapY = (v) => pad.top + ((maxV - v) / span) * plotH;

  return (
    <div>
      <svg viewBox={`0 0 ${w} ${h}`} style={{ width: '100%', height: 'auto', display: 'block' }}>
        {[0, 0.25, 0.5, 0.75, 1].map((t) => {
          const val = minV + span * t;
          const y = mapY(val);
          return (
            <g key={t}>
              <line x1={pad.left} x2={w - pad.right} y1={y} y2={y} stroke="#243344" strokeDasharray="3,3" />
              <text x={pad.left - 6} y={y + 3} textAnchor="end" fill="#91A0AF" fontSize="9.5" fontFamily="IBM Plex Mono">
                {Math.abs(val) >= 1000 ? `${(val / 1000).toFixed(1)}k` : val.toFixed(1)}{yUnit}
              </text>
            </g>
          );
        })}

        {zeroLine && (
          <line x1={pad.left} x2={w - pad.right} y1={mapY(0)} y2={mapY(0)} stroke="#546E87" strokeWidth="1.2" />
        )}

        {splitAfterIndex !== null && splitAfterIndex > 0 && splitAfterIndex < pointsCount && (
          <g>
            <rect
              x={mapX(splitAfterIndex)}
              y={pad.top}
              width={w - pad.right - mapX(splitAfterIndex)}
              height={plotH}
              fill="rgba(76,155,214,0.07)"
            />
            <line
              x1={mapX(splitAfterIndex)}
              x2={mapX(splitAfterIndex)}
              y1={pad.top}
              y2={pad.top + plotH}
              stroke="#4C9BD6"
              strokeDasharray="4,3"
            />
          </g>
        )}

        {series.map((s) => {
          const pts = s.data
            .map((d, i) => {
              const v = Number(d[s.key]);
              if (Number.isNaN(v)) return null;
              return `${mapX(i).toFixed(1)},${mapY(v).toFixed(1)}`;
            })
            .filter(Boolean)
            .join(' ');
          return (
            <polyline
              key={s.label}
              fill="none"
              stroke={s.color}
              strokeWidth={s.width || 2}
              strokeDasharray={s.dashed ? '5,4' : undefined}
              points={pts}
            />
          );
        })}

        {/* Hover targets */}
        {series[0].data.map((d, i) => (
          <rect
            key={i}
            x={mapX(i) - plotW / (pointsCount * 2)}
            y={pad.top}
            width={plotW / Math.max(pointsCount, 1)}
            height={plotH}
            fill="transparent"
            onMouseEnter={() => setHoverIdx(i)}
            onMouseLeave={() => setHoverIdx(null)}
          />
        ))}

        {hoverIdx !== null && (
          <line x1={mapX(hoverIdx)} x2={mapX(hoverIdx)} y1={pad.top} y2={pad.top + plotH} stroke="#EDF2F7" strokeOpacity="0.4" />
        )}

        {/* X axis ticks */}
        {series[0].data.map((d, i) => {
          const step = Math.max(1, Math.floor(pointsCount / 7));
          if (i % step !== 0 && i !== pointsCount - 1) return null;
          return (
            <text key={i} x={mapX(i)} y={h - 8} textAnchor="middle" fill="#91A0AF" fontSize="9" fontFamily="IBM Plex Mono">
              {String(d[xKey]).slice(-7)}
            </text>
          );
        })}
      </svg>
      <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10, fontSize: 11, color: '#91A0AF', marginTop: 4 }}>
        <div style={{ display: 'flex', gap: 14, flexWrap: 'wrap' }}>
          {series.map((s) => (
            <span key={s.label}>
              <span style={{ color: s.color }}>━</span> {s.label}
            </span>
          ))}
        </div>
        {hoverIdx !== null && (
          <div className="mono" style={{ color: '#EDF2F7' }}>
            {series[0].data[hoverIdx][xKey]} |{' '}
            {series.map((s) => `${s.label}: ${Number(s.data[hoverIdx]?.[s.key] ?? 0).toLocaleString()}`).join(' | ')}
          </div>
        )}
      </div>
    </div>
  );
}

export function ShapBarChart({ contributions = [] }) {
  if (!contributions.length) return null;
  const maxAbs = Math.max(...contributions.map((c) => Math.abs(c.shap_value)), 0.05);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      {contributions.map((c) => {
        const wPct = Math.min(100, (Math.abs(c.shap_value) / maxAbs) * 100);
        const pos = c.shap_value >= 0;
        return (
          <div key={c.feature} style={{ display: 'grid', gridTemplateColumns: '175px 1fr 68px', alignItems: 'center', gap: 8 }}>
            <div style={{ fontSize: 11.5, color: '#CBD5E1', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
              {c.display_name}
            </div>
            <div style={{ height: 11, background: '#0B1017', border: '1px solid #243344', borderRadius: 2, overflow: 'hidden' }}>
              <div style={{ width: `${Math.max(4, wPct)}%`, height: '100%', background: pos ? '#E05252' : '#46B783' }} />
            </div>
            <div className="mono" style={{ fontSize: 11.5, textAlign: 'right', color: pos ? '#F07575' : '#63CF9D' }}>
              {c.formatted_contribution}
            </div>
          </div>
        );
      })}
    </div>
  );
}
