import React, { useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Search } from 'lucide-react';

export function RiskBadge({ status }) {
  const s = String(status || 'MODERATE').toUpperCase();
  if (s === 'CRITICAL') return <span className="badge badge-critical">CRITICAL</span>;
  if (s === 'HIGH' || s === 'HIGH_RISK') return <span className="badge badge-high">{s.replace('_', ' ')}</span>;
  if (s === 'MODERATE' || s === 'MEDIUM' || s === 'ADVISORY') return <span className="badge badge-moderate">{s}</span>;
  if (s === 'LOW' || s === 'HEALTHY' || s === 'VERIFIED_ACTIVE' || s === 'VERIFIED_PUBLIC') {
    return <span className="badge badge-healthy">{s.replace('_', ' ')}</span>;
  }
  return <span className="badge badge-neutral">{s.replace('_', ' ')}</span>;
}

export function DataTable({
  columns,
  rows = [],
  pageSize = 8,
  searchPlaceholder = 'Filter table...',
  onRowClick = null,
  initialSortKey = null,
  initialSortDir = 'desc',
}) {
  const [query, setQuery] = useState('');
  const [sortKey, setSortKey] = useState(initialSortKey);
  const [sortDir, setSortDir] = useState(initialSortDir);
  const [page, setPage] = useState(1);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return rows;
    return rows.filter((r) =>
      columns.some((c) => String(r[c.key] ?? '').toLowerCase().includes(q))
    );
  }, [rows, columns, query]);

  const sorted = useMemo(() => {
    if (!sortKey) return filtered;
    const copy = [...filtered];
    copy.sort((a, b) => {
      const va = a[sortKey];
      const vb = b[sortKey];
      const na = Number(va);
      const nb = Number(vb);
      let cmp = 0;
      if (!Number.isNaN(na) && !Number.isNaN(nb) && va !== '' && vb !== '' && va !== null && vb !== null) {
        cmp = na - nb;
      } else {
        cmp = String(va ?? '').localeCompare(String(vb ?? ''));
      }
      return sortDir === 'asc' ? cmp : -cmp;
    });
    return copy;
  }, [filtered, sortKey, sortDir]);

  const totalPages = Math.max(1, Math.ceil(sorted.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const pageRows = sorted.slice((safePage - 1) * pageSize, safePage * pageSize);

  const toggleSort = (key) => {
    if (sortKey === key) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortKey(key);
      setSortDir('desc');
    }
    setPage(1);
  };

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10, gap: 10, flexWrap: 'wrap' }}>
        <div style={{ position: 'relative', width: 250 }}>
          <Search size={13} style={{ position: 'absolute', left: 9, top: 9, color: '#91A0AF' }} />
          <input
            className="search-input"
            style={{ paddingLeft: 28 }}
            value={query}
            placeholder={searchPlaceholder}
            onChange={(e) => {
              setQuery(e.target.value);
              setPage(1);
            }}
          />
        </div>
        <div className="mono" style={{ fontSize: 11, color: '#91A0AF' }}>
          Showing {pageRows.length} of {sorted.length} records
        </div>
      </div>

      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              {columns.map((c) => (
                <th key={c.key} onClick={() => toggleSort(c.key)}>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                    {c.label}
                    {sortKey === c.key && (sortDir === 'asc' ? <ArrowUp size={11} /> : <ArrowDown size={11} />)}
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {pageRows.length === 0 ? (
              <tr>
                <td colSpan={columns.length} style={{ textAlign: 'center', color: '#91A0AF', padding: 20 }}>
                  No matching records found.
                </td>
              </tr>
            ) : (
              pageRows.map((row, idx) => (
                <tr
                  key={row.id || row.plant_id || row.route_id || row.mine_id || row.port_id || idx}
                  className={onRowClick ? 'clickable' : ''}
                  onClick={() => onRowClick && onRowClick(row)}
                >
                  {columns.map((c) => (
                    <td key={c.key} className={c.mono ? 'mono' : ''}>
                      {c.render ? c.render(row[c.key], row) : (row[c.key] ?? '—')}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {totalPages > 1 && (
        <div style={{ display: 'flex', justifyContent: 'flex-end', alignItems: 'center', gap: 8, marginTop: 8 }}>
          <button className="btn btn-sm" disabled={safePage <= 1} onClick={() => setPage((p) => p - 1)}>
            <ChevronLeft size={13} /> Prev
          </button>
          <span className="mono" style={{ fontSize: 11.5, color: '#91A0AF' }}>
            Page {safePage} / {totalPages}
          </span>
          <button className="btn btn-sm" disabled={safePage >= totalPages} onClick={() => setPage((p) => p + 1)}>
            Next <ChevronRight size={13} />
          </button>
        </div>
      )}
    </div>
  );
}
