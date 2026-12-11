const BASE = '/api';

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      msg = err.detail || msg;
    } catch (_) {}
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  health: () => request('/health'),
  search: (q) => request(`/search?q=${encodeURIComponent(q)}`),
  refresh: () => request('/refresh', { method: 'POST' }),
  overview: (startMonth, endMonth) => {
    const params = new URLSearchParams();
    if (startMonth) params.set('start_month', startMonth);
    if (endMonth) params.set('end_month', endMonth);
    const qs = params.toString();
    return request(`/overview${qs ? `?${qs}` : ''}`);
  },
  mapData: (filters = {}) => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([k, v]) => {
      if (v && v !== 'ALL') params.set(k, v);
    });
    const qs = params.toString();
    return request(`/map${qs ? `?${qs}` : ''}`);
  },
  origins: () => request('/origins'),
  plants: (thresholds = {}) => {
    const params = new URLSearchParams();
    Object.entries(thresholds).forEach(([k, v]) => {
      if (v !== undefined && v !== null) params.set(k, v);
    });
    const qs = params.toString();
    return request(`/plants${qs ? `?${qs}` : ''}`);
  },
  plantDetail: (id) => request(`/plants/${encodeURIComponent(id)}`),
  transportation: () => request('/transportation'),
  inventory: (plantId, horizonDays = 14, modelChoice = 'ridge_regression') => {
    const params = new URLSearchParams({ horizon_days: horizonDays, model_choice: modelChoice });
    if (plantId) params.set('plant_id', plantId);
    return request(`/inventory?${params.toString()}`);
  },
  risk: () => request('/risk'),
  updateRiskConfig: (payload) => request('/risk/config', { method: 'PUT', body: JSON.stringify(payload) }),
  climate: () => request('/climate'),
  climateHorizonShift: (payload) => request('/climate/horizon-shift', { method: 'POST', body: JSON.stringify(payload) }),
  scenarios: () => request('/scenarios'),
  runScenario: (payload) => request('/scenarios/run', { method: 'POST', body: JSON.stringify(payload) }),
  reportTypes: () => request('/reports/types'),
  reportPreview: (reportType, state = 'ALL') =>
    request(`/reports/preview?report_type=${encodeURIComponent(reportType)}&state=${encodeURIComponent(state)}`),
  reportCsvUrl: (reportType, state = 'ALL') =>
    `${BASE}/reports/export/csv?report_type=${encodeURIComponent(reportType)}&state=${encodeURIComponent(state)}`,
  reportPdfUrl: (reportType, state = 'ALL') =>
    `${BASE}/reports/export/pdf?report_type=${encodeURIComponent(reportType)}&state=${encodeURIComponent(state)}`,
};
