import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  Anchor,
  BarChart3,
  Box,
  ChevronLeft,
  ChevronRight,
  CloudRain,
  Compass,
  Factory,
  FileSpreadsheet,
  LayoutDashboard,
  Map as MapIcon,
  RefreshCw,
  Search,
  ShieldAlert,
  Sliders,
  Train,
} from 'lucide-react';
import { api } from './api/client';
import { ContainerDepot3D } from './components/ContainerDepot3D';
import { SupplyChainMap } from './components/SupplyChainMap';
import { ClimateIntelligencePage } from './pages/ClimateIntelligencePage';
import { CoalOriginsPage } from './pages/CoalOriginsPage';
import { InventoryDemandPage } from './pages/InventoryDemandPage';
import { OverviewPage } from './pages/OverviewPage';
import { PowerPlantsPage } from './pages/PowerPlantsPage';
import { ReportsPage } from './pages/ReportsPage';
import { RiskAnalysisPage } from './pages/RiskAnalysisPage';
import { ScenarioSimulatorPage } from './pages/ScenarioSimulatorPage';
import { TransportationPage } from './pages/TransportationPage';

const NAV_ITEMS = [
  { id: 'depot', label: 'Freight Depot (3D)', icon: Box },
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'map', label: 'Supply Chain Map', icon: MapIcon },
  { id: 'origins', label: 'Coal Origins', icon: Anchor },
  { id: 'plants', label: 'Power Plants', icon: Factory },
  { id: 'transportation', label: 'Transportation', icon: Train },
  { id: 'inventory', label: 'Inventory & Demand', icon: BarChart3 },
  { id: 'risk', label: 'Risk Analysis', icon: ShieldAlert },
  { id: 'climate', label: 'Climate Intelligence', icon: CloudRain },
  { id: 'simulator', label: 'Scenario Simulator', icon: Sliders },
  { id: 'reports', label: 'Reports', icon: FileSpreadsheet },
];

const DEFAULT_MAP_FILTERS = {
  state: 'ALL',
  mine_id: 'ALL',
  port_id: 'ALL',
  plant_id: 'ALL',
  transport_mode: 'ALL',
  coal_source_type: 'ALL',
  risk_category: 'ALL',
  climate_risk: 'ALL',
};

export function App() {
  const [page, setPage] = useState('depot');
  const [collapsed, setCollapsed] = useState(false);
  const [dateRange, setDateRange] = useState('18M');
  const [health, setHealth] = useState(null);
  const [overview, setOverview] = useState(null);
  const [mapData, setMapData] = useState(null);
  const [mapFilters, setMapFilters] = useState(DEFAULT_MAP_FILTERS);
  const [focusEntity, setFocusEntity] = useState(null);
  const [origins, setOrigins] = useState(null);
  const [plantsData, setPlantsData] = useState(null);
  const [selectedPlantDetail, setSelectedPlantDetail] = useState(null);
  const [transportData, setTransportData] = useState(null);
  const [inventoryData, setInventoryData] = useState(null);
  const [invParams, setInvParams] = useState({ plantId: null, modelChoice: 'ridge_regression' });
  const [riskData, setRiskData] = useState(null);
  const [climateData, setClimateData] = useState(null);
  const [savedScenarios, setSavedScenarios] = useState([]);
  const [reportTypes, setReportTypes] = useState([]);

  const [searchQ, setSearchQ] = useState('');
  const [searchResults, setSearchResults] = useState(null);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);

  const getStartMonth = useCallback((range) => {
    if (range === '6M') return '2026-07';
    if (range === '12M') return '2026-01';
    return '2025-07';
  }, []);

  const loadCore = useCallback(async (rangeVal = dateRange) => {
    setError(null);
    try {
      const [h, ov, mp] = await Promise.all([
        api.health(),
        api.overview(getStartMonth(rangeVal), '2026-12'),
        api.mapData(mapFilters),
      ]);
      setHealth(h);
      setOverview(ov);
      setMapData(mp);
    } catch (e) {
      setError(e.message);
    }
  }, [dateRange, getStartMonth, mapFilters]);

  useEffect(() => {
    loadCore(dateRange);
  }, [dateRange]);

  useEffect(() => {
    api.mapData(mapFilters).then(setMapData).catch((e) => setError(e.message));
  }, [mapFilters]);

  useEffect(() => {
    if (page === 'origins' && !origins) api.origins().then(setOrigins).catch((e) => setError(e.message));
    if (page === 'plants' && !plantsData) {
      api.plants().then((res) => {
        setPlantsData(res);
        if (res.plants?.[0] && !selectedPlantDetail) {
          api.plantDetail(res.plants[0].plant_id).then(setSelectedPlantDetail);
        }
      }).catch((e) => setError(e.message));
    }
    if (page === 'transportation' && !transportData) api.transportation().then(setTransportData).catch((e) => setError(e.message));
    if (page === 'inventory' && !inventoryData) api.inventory(invParams.plantId, 14, invParams.modelChoice).then(setInventoryData).catch((e) => setError(e.message));
    if (page === 'risk' && !riskData) api.risk().then(setRiskData).catch((e) => setError(e.message));
    if (page === 'climate' && !climateData) api.climate().then(setClimateData).catch((e) => setError(e.message));
    if (page === 'simulator') {
      api.scenarios().then((r) => setSavedScenarios(r.scenarios)).catch((e) => setError(e.message));
    }
    if (page === 'reports' && !reportTypes.length) {
      api.reportTypes().then((r) => setReportTypes(r.types)).catch((e) => setError(e.message));
    }
  }, [page]);

  // Global search debounce
  useEffect(() => {
    if (!searchQ.trim()) {
      setSearchResults(null);
      return;
    }
    const t = setTimeout(() => {
      api.search(searchQ).then(setSearchResults).catch(() => {});
    }, 180);
    return () => clearTimeout(t);
  }, [searchQ]);

  const handleRefresh = async () => {
    setRefreshing(true);
    setError(null);
    try {
      await api.refresh();
      await loadCore(dateRange);
      if (riskData) setRiskData(await api.risk());
      if (transportData) setTransportData(await api.transportation());
      if (plantsData) setPlantsData(await api.plants());
      if (climateData) setClimateData(await api.climate());
    } catch (e) {
      setError(e.message);
    } finally {
      setRefreshing(false);
    }
  };

  const handleSelectPlant = async (plantId) => {
    setPage('plants');
    if (!plantsData) setPlantsData(await api.plants());
    const detail = await api.plantDetail(plantId);
    setSelectedPlantDetail(detail);
  };

  const handleJumpSearch = (type, id) => {
    setSearchQ('');
    setSearchResults(null);
    setFocusEntity({ type, id, ts: Date.now() });
    setPage('map');
  };

  const activeNav = NAV_ITEMS.find((n) => n.id === page) || NAV_ITEMS[0];

  return (
    <div className="app-shell">
      {/* Sidebar */}
      <aside className={`sidebar ${collapsed ? 'collapsed' : ''}`}>
        <div className="sidebar-brand">
          <div className="brand-mark">
            <div className="brand-icon"><Compass size={17} /></div>
            {!collapsed && (
              <div>
                <div className="brand-title">RAILENSO</div>
                <div className="brand-sub">Coal Intelligence</div>
              </div>
            )}
          </div>
          <button className="btn btn-sm" onClick={() => setCollapsed((c) => !c)} title="Toggle Sidebar" style={{ padding: '4px 6px' }}>
            {collapsed ? <ChevronRight size={14} /> : <ChevronLeft size={14} />}
          </button>
        </div>

        <nav className="sidebar-nav">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                className={`nav-item ${page === item.id ? 'active' : ''}`}
                onClick={() => setPage(item.id)}
                title={item.label}
              >
                <Icon size={16} />
                {!collapsed && <span>{item.label}</span>}
              </button>
            );
          })}
        </nav>

        {!collapsed && (
          <div className="sidebar-footer">
            <div className="status-row">
              <span>Database</span>
              <span className="mono" style={{ color: health?.database?.connected ? '#46B783' : '#E05252' }}>
                <span className={`dot ${health?.database?.connected ? 'green' : 'red'}`} /> {health?.database?.connected ? 'CONNECTED' : 'OFFLINE'}
              </span>
            </div>
            <div className="status-row">
              <span>Data Mode</span>
              <span className="mono" style={{ color: '#D98B36' }}>REF + DEMO</span>
            </div>
            <div className="status-row">
              <span>Climate snapshot</span>
              <span className="mono">{health?.last_updated || 'Not imported'}</span>
            </div>
            <div style={{ marginTop: 6, paddingTop: 6, borderTop: '1px solid #243344', fontSize: 10 }}>
              RailENSO v2.0 · Climate-Aware Coal Supply Chain Platform
            </div>
          </div>
        )}
      </aside>

      {/* Main Content */}
      <div className="main-col">
        <header className="topbar">
          <div className="topbar-left">
            <div>
              <div className="page-title-badge">{activeNav.label}</div>
              <div className="mono" style={{ fontSize: 10, color: '#91A0AF' }}>
                RAILENSO INTELLIGENCE · CLIMATE-AWARE COAL SUPPLY CHAIN INTELLIGENCE
              </div>
            </div>
          </div>

          <div className="topbar-controls">
            {/* Global Search */}
            <div className="search-box">
              <Search size={13} style={{ position: 'absolute', left: 9, top: 9, color: '#91A0AF' }} />
              <input
                className="search-input"
                placeholder="Search mines, ports, plants, routes..."
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
              />
              {searchResults && (
                <div className="search-dropdown">
                  {[
                    ['mines', 'mine', 'Coal Mines'],
                    ['ports', 'port', 'Ports'],
                    ['plants', 'plant', 'Power Plants'],
                    ['routes', 'route', 'Transport Routes'],
                    ['segments', 'segment', 'Railway Segments'],
                  ].map(([key, kind, title]) =>
                    searchResults[key]?.length > 0 ? (
                      <div key={key}>
                        <div className="search-group-title">{title}</div>
                        {searchResults[key].map((item) => (
                          <div key={item.id} className="search-result-item" onClick={() => handleJumpSearch(kind, item.id)}>
                            <div>
                              <div style={{ fontSize: 12, fontWeight: 500 }}>{item.name}</div>
                              <div className="mono" style={{ fontSize: 10.5, color: '#91A0AF' }}>{item.subtitle}</div>
                            </div>
                            <span className="mono" style={{ fontSize: 10, color: '#4C9BD6' }}>{item.id}</span>
                          </div>
                        ))}
                      </div>
                    ) : null
                  )}
                </div>
              )}
            </div>

            {/* Date-Range Selector */}
            <select className="select mono" value={dateRange} onChange={(e) => setDateRange(e.target.value)} title="Observation Date Window">
              <option value="6M">2026-07 → 2026-12 (6M)</option>
              <option value="12M">2026-01 → 2026-12 (12M)</option>
              <option value="18M">2025-07 → 2026-12 (18M)</option>
            </select>

            {/* Refresh */}
            <button className="btn btn-sm" onClick={handleRefresh} disabled={refreshing}>
              <RefreshCw size={13} /> {refreshing ? 'Refreshing...' : 'Refresh'}
            </button>

            <span className="badge badge-neutral" style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <Activity size={12} color="#46B783" /> OPS CONTROL
            </span>
          </div>
        </header>

        <main className="workspace">
          {error && (
            <div style={{ background: 'rgba(224,82,82,0.14)', border: '1px solid #E05252', color: '#F07575', padding: '10px 14px', borderRadius: 4, marginBottom: 14 }}>
              <b>API Error:</b> {error}
            </div>
          )}

          {page === 'depot' && (
            <ContainerDepot3D overview={overview} onNavigate={setPage} />
          )}

          {page === 'overview' && (
            <OverviewPage overview={overview} mapData={mapData} onNavigate={setPage} onSelectPlant={handleSelectPlant} />
          )}

          {page === 'map' && (
            <SupplyChainMap
              mapData={mapData}
              filters={mapFilters}
              focusEntity={focusEntity}
              onFilterChange={(k, v) => setMapFilters((prev) => ({ ...prev, [k]: v }))}
              onResetFilters={() => setMapFilters(DEFAULT_MAP_FILTERS)}
            />
          )}

          {page === 'origins' && <CoalOriginsPage origins={origins} />}

          {page === 'plants' && (
            <PowerPlantsPage
              plantsData={plantsData}
              selectedPlantDetail={selectedPlantDetail}
              onSelectPlant={handleSelectPlant}
              onApplyThresholds={async (th) => {
                const updated = await api.plants(th);
                setPlantsData(updated);
                if (selectedPlantDetail) {
                  setSelectedPlantDetail(await api.plantDetail(selectedPlantDetail.plant_id));
                }
              }}
            />
          )}

          {page === 'transportation' && <TransportationPage transportData={transportData} />}

          {page === 'inventory' && (
            <InventoryDemandPage
              inventoryData={inventoryData}
              onFilterChange={async (patch) => {
                const next = { ...invParams, ...patch };
                setInvParams(next);
                setInventoryData(await api.inventory(next.plantId, 14, next.modelChoice));
              }}
            />
          )}

          {page === 'risk' && (
            <RiskAnalysisPage
              riskData={riskData}
              onUpdateConfig={async (payload) => {
                await api.updateRiskConfig(payload);
                setRiskData(await api.risk());
                await loadCore(dateRange);
              }}
            />
          )}

          {page === 'climate' && (
            <ClimateIntelligencePage
              climateData={climateData}
              onEvaluateShift={(payload) => api.climateHorizonShift(payload)}
            />
          )}

          {page === 'simulator' && (
            <ScenarioSimulatorPage
              climateSignal={overview?.climate_snapshot}
              mapData={mapData}
              savedScenarios={savedScenarios}
              onRunScenario={async (payload) => {
                const res = await api.runScenario(payload);
                const list = await api.scenarios();
                setSavedScenarios(list.scenarios);
                return res;
              }}
            />
          )}

          {page === 'reports' && (
            <ReportsPage
              reportTypes={reportTypes}
              states={mapData?.filter_options?.states || []}
            />
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
