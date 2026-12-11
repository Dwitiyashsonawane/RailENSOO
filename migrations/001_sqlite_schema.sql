-- RailENSO Intelligence: SQLite Operational Schema (Migration 001)
-- Compatible with relational coal supply-chain analytics and geospatial GeoJSON/coordinate indexing.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    description TEXT NOT NULL,
    applied_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 1. Coal Mines
CREATE TABLE IF NOT EXISTS coal_mines (
    mine_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    coalfield TEXT NOT NULL,
    state TEXT NOT NULL,
    district TEXT,
    operator TEXT NOT NULL,
    coal_type TEXT NOT NULL DEFAULT 'Thermal (Non-Coking)',
    grade TEXT,
    latitude REAL NOT NULL CHECK (latitude BETWEEN 6.0 AND 38.0),
    longitude REAL NOT NULL CHECK (longitude BETWEEN 68.0 AND 98.0),
    production_capacity_mtpa REAL NOT NULL CHECK (production_capacity_mtpa >= 0),
    actual_production_mtpa REAL,
    daily_dispatch_tonnes REAL NOT NULL DEFAULT 0,
    rail_loading_point TEXT,
    supplier_status TEXT NOT NULL DEFAULT 'CANDIDATE', -- VERIFIED_ACTIVE, CANDIDATE, ILLUSTRATIVE
    source TEXT NOT NULL,
    collection_date TEXT NOT NULL,
    observation_period TEXT NOT NULL,
    units TEXT NOT NULL DEFAULT 'MTPA / tonnes per day',
    data_classification TEXT NOT NULL,
    data_status TEXT NOT NULL DEFAULT 'ACTIVE',
    last_updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_mines_state ON coal_mines(state);
CREATE INDEX IF NOT EXISTS idx_mines_coords ON coal_mines(latitude, longitude);

-- 2. Ports & Import Terminals
CREATE TABLE IF NOT EXISTS ports (
    port_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    state TEXT NOT NULL,
    coast TEXT NOT NULL, -- East Coast / West Coast
    port_type TEXT NOT NULL DEFAULT 'Import Coal Terminal',
    operator TEXT,
    latitude REAL NOT NULL CHECK (latitude BETWEEN 6.0 AND 38.0),
    longitude REAL NOT NULL CHECK (longitude BETWEEN 68.0 AND 98.0),
    handling_capacity_mtpa REAL NOT NULL CHECK (handling_capacity_mtpa >= 0),
    import_volume_mtpa REAL NOT NULL DEFAULT 0,
    daily_dispatch_tonnes REAL NOT NULL DEFAULT 0,
    import_origins TEXT, -- JSON list of origin countries (Indonesia, South Africa, Australia, etc.)
    congestion_index REAL NOT NULL DEFAULT 0.2 CHECK (congestion_index BETWEEN 0 AND 1),
    rail_connected INTEGER NOT NULL DEFAULT 1,
    source TEXT NOT NULL,
    collection_date TEXT NOT NULL,
    observation_period TEXT NOT NULL,
    units TEXT NOT NULL DEFAULT 'MTPA / tonnes per day',
    data_classification TEXT NOT NULL,
    data_status TEXT NOT NULL DEFAULT 'ACTIVE',
    last_updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ports_state ON ports(state);
CREATE INDEX IF NOT EXISTS idx_ports_coords ON ports(latitude, longitude);

-- 3. Thermal Power Plants
CREATE TABLE IF NOT EXISTS power_plants (
    plant_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    operator TEXT NOT NULL,
    state TEXT NOT NULL,
    region TEXT,
    plant_type TEXT NOT NULL DEFAULT 'Pithead / Supercritical Thermal',
    latitude REAL NOT NULL CHECK (latitude BETWEEN 6.0 AND 38.0),
    longitude REAL NOT NULL CHECK (longitude BETWEEN 68.0 AND 98.0),
    installed_capacity_mw REAL NOT NULL CHECK (installed_capacity_mw > 0),
    daily_consumption_tonnes REAL NOT NULL CHECK (daily_consumption_tonnes > 0),
    normative_stock_days REAL NOT NULL DEFAULT 15.0,
    critical_threshold_days REAL NOT NULL DEFAULT 3.0,
    high_risk_threshold_days REAL NOT NULL DEFAULT 5.0,
    moderate_threshold_days REAL NOT NULL DEFAULT 10.0,
    primary_coal_mode TEXT NOT NULL DEFAULT 'Domestic Rail',
    source TEXT NOT NULL,
    collection_date TEXT NOT NULL,
    observation_period TEXT NOT NULL,
    units TEXT NOT NULL DEFAULT 'MW / tonnes per day',
    data_classification TEXT NOT NULL,
    data_status TEXT NOT NULL DEFAULT 'ACTIVE',
    last_updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_plants_state ON power_plants(state);
CREATE INDEX IF NOT EXISTS idx_plants_coords ON power_plants(latitude, longitude);

-- 4. Railway Stations & Loading Points
CREATE TABLE IF NOT EXISTS railway_stations (
    station_id TEXT PRIMARY KEY,
    station_code TEXT NOT NULL,
    name TEXT NOT NULL,
    state TEXT NOT NULL,
    zone TEXT NOT NULL, -- CR, SECR, WCR, SCR, ECoR, ECR, WR
    station_role TEXT NOT NULL, -- Loading Siding, Junction Hub, Interchange, Port Railhead, Plant MGR
    latitude REAL NOT NULL CHECK (latitude BETWEEN 6.0 AND 38.0),
    longitude REAL NOT NULL CHECK (longitude BETWEEN 68.0 AND 98.0),
    rakes_per_day_capacity INTEGER DEFAULT 12,
    source TEXT NOT NULL,
    collection_date TEXT NOT NULL,
    observation_period TEXT NOT NULL,
    units TEXT NOT NULL DEFAULT 'rakes/day',
    data_classification TEXT NOT NULL,
    data_status TEXT NOT NULL DEFAULT 'ACTIVE',
    last_updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_stations_coords ON railway_stations(latitude, longitude);

-- 5. Coal Stockyards & Logistics Hubs
CREATE TABLE IF NOT EXISTS logistics_hubs (
    hub_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    hub_type TEXT NOT NULL, -- Coal Stockyard, Railway Washery/Siding, Coastal Transshipment
    state TEXT NOT NULL,
    latitude REAL NOT NULL CHECK (latitude BETWEEN 6.0 AND 38.0),
    longitude REAL NOT NULL CHECK (longitude BETWEEN 68.0 AND 98.0),
    storage_capacity_tonnes REAL NOT NULL CHECK (storage_capacity_tonnes >= 0),
    current_inventory_tonnes REAL NOT NULL DEFAULT 0,
    connected_corridor TEXT,
    source TEXT NOT NULL,
    collection_date TEXT NOT NULL,
    observation_period TEXT NOT NULL,
    units TEXT NOT NULL DEFAULT 'tonnes',
    data_classification TEXT NOT NULL,
    data_status TEXT NOT NULL DEFAULT 'ACTIVE',
    last_updated TEXT NOT NULL
);

-- Existing 36 Climate-Railway Pilot Segments (preserved from initial RailENSO)
CREATE TABLE IF NOT EXISTS railway_segments (
    segment_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    state TEXT NOT NULL,
    region TEXT,
    corridor TEXT,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    geometry_geojson TEXT NOT NULL,
    rainfall REAL NOT NULL,
    rainfall_anomaly REAL NOT NULL,
    temperature REAL NOT NULL,
    temperature_anomaly REAL NOT NULL,
    enso_index REAL NOT NULL,
    enso_state TEXT NOT NULL,
    iod_index REAL NOT NULL,
    elevation REAL NOT NULL,
    slope REAL NOT NULL,
    flood_frequency INTEGER NOT NULL,
    landslide_frequency INTEGER NOT NULL,
    heat_exposure REAL NOT NULL,
    population_exposure REAL NOT NULL,
    track_length REAL NOT NULL,
    asset_criticality REAL NOT NULL,
    risk_score REAL NOT NULL,
    risk_level TEXT NOT NULL,
    data_classification TEXT NOT NULL DEFAULT '4_SYNTHETIC_DEMONSTRATION',
    source TEXT NOT NULL DEFAULT 'RailENSO Central India Pilot GeoJSON',
    last_updated TEXT NOT NULL
);

-- 6. Transport Routes (Explicit Multimodal Coal Logistics Corridors)
CREATE TABLE IF NOT EXISTS transport_routes (
    route_id TEXT PRIMARY KEY,
    route_name TEXT NOT NULL,
    corridor_code TEXT NOT NULL,
    origin_type TEXT NOT NULL CHECK (origin_type IN ('MINE', 'PORT', 'HUB')),
    origin_id TEXT NOT NULL,
    destination_type TEXT NOT NULL CHECK (destination_type IN ('PLANT', 'PORT', 'HUB')),
    destination_id TEXT NOT NULL,
    transport_mode TEXT NOT NULL CHECK (transport_mode IN ('RAIL', 'ROAD', 'MULTIMODAL_RAIL_SEA', 'MGR_RAIL')),
    coal_source_type TEXT NOT NULL CHECK (coal_source_type IN ('DOMESTIC', 'IMPORTED')),
    distance_km REAL NOT NULL CHECK (distance_km > 0),
    estimated_transit_hours REAL NOT NULL CHECK (estimated_transit_hours > 0),
    avg_delay_hours REAL NOT NULL DEFAULT 0,
    on_time_pct REAL NOT NULL DEFAULT 85.0,
    daily_volume_tonnes REAL NOT NULL DEFAULT 0,
    max_capacity_tonnes REAL NOT NULL DEFAULT 0,
    cost_per_tonne_inr REAL,
    alternative_routes_count INTEGER NOT NULL DEFAULT 1,
    is_verified_corridor INTEGER NOT NULL DEFAULT 0,
    geometry_geojson TEXT NOT NULL,
    source TEXT NOT NULL,
    collection_date TEXT NOT NULL,
    observation_period TEXT NOT NULL,
    units TEXT NOT NULL DEFAULT 'km / hours / tonnes per day',
    data_classification TEXT NOT NULL,
    data_status TEXT NOT NULL DEFAULT 'ACTIVE',
    last_updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_routes_origin ON transport_routes(origin_type, origin_id);
CREATE INDEX IF NOT EXISTS idx_routes_dest ON transport_routes(destination_type, destination_id);
CREATE INDEX IF NOT EXISTS idx_routes_mode ON transport_routes(transport_mode);

-- 7. Route Segments (Links Transport Routes to Geographical / Railway Segments)
CREATE TABLE IF NOT EXISTS route_segments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_id TEXT NOT NULL REFERENCES transport_routes(route_id) ON DELETE CASCADE,
    sequence_order INTEGER NOT NULL,
    segment_id TEXT REFERENCES railway_segments(segment_id),
    segment_name TEXT NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('RAIL', 'ROAD', 'SEA', 'CONVEYOR')),
    distance_km REAL NOT NULL,
    transit_hours REAL NOT NULL,
    start_lat REAL NOT NULL,
    start_lon REAL NOT NULL,
    end_lat REAL NOT NULL,
    end_lon REAL NOT NULL,
    climate_exposure_zone TEXT
);
CREATE INDEX IF NOT EXISTS idx_route_segments_route ON route_segments(route_id, sequence_order);
CREATE INDEX IF NOT EXISTS idx_route_segments_seg ON route_segments(segment_id);

-- 8. Coal Suppliers (Corporate / Subsidiary Entities)
CREATE TABLE IF NOT EXISTS coal_suppliers (
    supplier_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    short_code TEXT NOT NULL,
    supplier_type TEXT NOT NULL CHECK (supplier_type IN ('DOMESTIC_PSU', 'DOMESTIC_CAPTIVE', 'IMPORT_TRADER')),
    parent_organization TEXT,
    headquarters_state TEXT,
    reliability_index REAL DEFAULT 0.85,
    source TEXT NOT NULL,
    data_classification TEXT NOT NULL,
    last_updated TEXT NOT NULL
);

-- 9. Supply Relationships (Explicit Origin -> Route -> Plant linkages)
CREATE TABLE IF NOT EXISTS supply_relationships (
    relationship_id TEXT PRIMARY KEY,
    supplier_id TEXT REFERENCES coal_suppliers(supplier_id),
    origin_type TEXT NOT NULL CHECK (origin_type IN ('MINE', 'PORT')),
    origin_id TEXT NOT NULL,
    plant_id TEXT NOT NULL REFERENCES power_plants(plant_id) ON DELETE CASCADE,
    route_id TEXT NOT NULL REFERENCES transport_routes(route_id) ON DELETE CASCADE,
    contracted_daily_tonnes REAL NOT NULL CHECK (contracted_daily_tonnes >= 0),
    actual_avg_daily_tonnes REAL NOT NULL CHECK (actual_avg_daily_tonnes >= 0),
    supply_share_pct REAL NOT NULL CHECK (supply_share_pct BETWEEN 0 AND 100),
    relationship_status TEXT NOT NULL DEFAULT 'ILLUSTRATIVE', -- VERIFIED_PUBLIC, ILLUSTRATIVE, ALTERNATIVE_BACKUP
    priority_tier TEXT NOT NULL DEFAULT 'PRIMARY', -- PRIMARY, SECONDARY, BACKUP
    source TEXT NOT NULL,
    collection_date TEXT NOT NULL,
    observation_period TEXT NOT NULL,
    units TEXT NOT NULL DEFAULT 'tonnes/day & %',
    data_classification TEXT NOT NULL,
    last_updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_supply_plant ON supply_relationships(plant_id);
CREATE INDEX IF NOT EXISTS idx_supply_route ON supply_relationships(route_id);
CREATE INDEX IF NOT EXISTS idx_supply_origin ON supply_relationships(origin_type, origin_id);

-- 10. Coal Dispatches (Monthly / Daily Historical Dispatch Volumes)
CREATE TABLE IF NOT EXISTS coal_dispatches (
    dispatch_id INTEGER PRIMARY KEY AUTOINCREMENT,
    origin_type TEXT NOT NULL CHECK (origin_type IN ('MINE', 'PORT')),
    origin_id TEXT NOT NULL,
    route_id TEXT REFERENCES transport_routes(route_id),
    period_month TEXT NOT NULL, -- YYYY-MM
    dispatched_tonnes REAL NOT NULL CHECK (dispatched_tonnes >= 0),
    planned_tonnes REAL NOT NULL CHECK (planned_tonnes >= 0),
    rakes_loaded INTEGER,
    avg_delay_hours REAL DEFAULT 0,
    source TEXT NOT NULL,
    data_classification TEXT NOT NULL,
    last_updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_dispatch_period ON coal_dispatches(period_month, origin_id);

-- 11. Coal Inventory (Plant Stock Snapshots & Daily History)
CREATE TABLE IF NOT EXISTS coal_inventory (
    inventory_id INTEGER PRIMARY KEY AUTOINCREMENT,
    plant_id TEXT NOT NULL REFERENCES power_plants(plant_id) ON DELETE CASCADE,
    observation_date TEXT NOT NULL, -- YYYY-MM-DD
    stock_tonnes REAL NOT NULL CHECK (stock_tonnes >= 0),
    incoming_tonnes REAL NOT NULL DEFAULT 0,
    coverage_days REAL NOT NULL CHECK (coverage_days >= 0),
    inventory_status TEXT NOT NULL CHECK (inventory_status IN ('CRITICAL', 'HIGH_RISK', 'MODERATE', 'HEALTHY')),
    is_latest INTEGER NOT NULL DEFAULT 0,
    source TEXT NOT NULL,
    data_classification TEXT NOT NULL,
    last_updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_inventory_plant_date ON coal_inventory(plant_id, observation_date);
CREATE INDEX IF NOT EXISTS idx_inventory_latest ON coal_inventory(is_latest);

-- 12. Plant Consumption (Historical Daily/Monthly Consumption)
CREATE TABLE IF NOT EXISTS plant_consumption (
    consumption_id INTEGER PRIMARY KEY AUTOINCREMENT,
    plant_id TEXT NOT NULL REFERENCES power_plants(plant_id) ON DELETE CASCADE,
    period_date TEXT NOT NULL, -- YYYY-MM-DD or YYYY-MM
    granularity TEXT NOT NULL DEFAULT 'DAILY', -- DAILY / MONTHLY
    coal_consumed_tonnes REAL NOT NULL CHECK (coal_consumed_tonnes >= 0),
    expected_requirement_tonnes REAL NOT NULL CHECK (expected_requirement_tonnes >= 0),
    plf_pct REAL, -- Plant Load Factor %
    source TEXT NOT NULL,
    data_classification TEXT NOT NULL,
    last_updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_consumption_plant_date ON plant_consumption(plant_id, period_date);

-- 13. Climate Indicators (ENSO ONI, SOI, IOD Monthly Series & 1-6 Month Horizon)
CREATE TABLE IF NOT EXISTS climate_indicators (
    indicator_id INTEGER PRIMARY KEY AUTOINCREMENT,
    period_month TEXT NOT NULL UNIQUE, -- YYYY-MM
    oni_enso_index REAL NOT NULL,
    soi_index REAL,
    iod_dmi_index REAL NOT NULL,
    enso_phase TEXT NOT NULL,
    horizon_type TEXT NOT NULL DEFAULT 'HISTORICAL', -- HISTORICAL, FORECAST_1_6M
    confidence_low REAL,
    confidence_high REAL,
    source TEXT NOT NULL,
    data_classification TEXT NOT NULL,
    last_updated TEXT NOT NULL
);

-- 14. Climate Observations (Regional Exposure linked to Corridors/Mines/Ports)
CREATE TABLE IF NOT EXISTS climate_observations (
    observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    region_name TEXT NOT NULL,
    state TEXT NOT NULL,
    period_month TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    rainfall_mm REAL NOT NULL,
    rainfall_anomaly_sigma REAL NOT NULL,
    temperature_c REAL NOT NULL,
    temperature_anomaly_c REAL NOT NULL,
    flood_exposure_idx REAL NOT NULL CHECK (flood_exposure_idx BETWEEN 0 AND 1),
    heatwave_exposure_idx REAL NOT NULL CHECK (heatwave_exposure_idx BETWEEN 0 AND 1),
    cyclone_port_exposure_idx REAL NOT NULL DEFAULT 0 CHECK (cyclone_port_exposure_idx BETWEEN 0 AND 1),
    source TEXT NOT NULL,
    data_classification TEXT NOT NULL,
    last_updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_clim_obs_state ON climate_observations(state, period_month);

-- 15. Disruption Events (Historical / Active / Simulated Freight Disruptions)
CREATE TABLE IF NOT EXISTS disruption_events (
    event_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    event_type TEXT NOT NULL, -- MONSOON_INUNDATION, TRACK_MAINTENANCE, PORT_CONGESTION, CYCLONE_WARNING, HEAT_BUCKLING, RAKE_SHORTAGE
    severity TEXT NOT NULL CHECK (severity IN ('LOW', 'MODERATE', 'HIGH', 'CRITICAL')),
    affected_route_id TEXT REFERENCES transport_routes(route_id),
    affected_segment_id TEXT REFERENCES railway_segments(segment_id),
    affected_port_id TEXT REFERENCES ports(port_id),
    affected_mine_id TEXT REFERENCES coal_mines(mine_id),
    start_date TEXT NOT NULL,
    expected_duration_days REAL NOT NULL,
    capacity_reduction_pct REAL NOT NULL CHECK (capacity_reduction_pct BETWEEN 0 AND 100),
    status TEXT NOT NULL DEFAULT 'ACTIVE', -- ACTIVE, RESOLVED, HISTORICAL, ADVISORY
    description TEXT NOT NULL,
    source TEXT NOT NULL,
    data_classification TEXT NOT NULL,
    last_updated TEXT NOT NULL
);

-- 16. Route Risk Scores (Transparent 6-Component Analytical Output)
CREATE TABLE IF NOT EXISTS route_risk_scores (
    risk_id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_id TEXT NOT NULL REFERENCES transport_routes(route_id) ON DELETE CASCADE,
    plant_id TEXT REFERENCES power_plants(plant_id),
    computed_at TEXT NOT NULL,
    climate_risk REAL,
    transport_risk REAL,
    inventory_risk REAL,
    supplier_dependency_risk REAL,
    demand_pressure_risk REAL,
    alt_route_vulnerability REAL,
    composite_score REAL NOT NULL CHECK (composite_score BETWEEN 0 AND 100),
    risk_category TEXT NOT NULL CHECK (risk_category IN ('LOW', 'MODERATE', 'HIGH', 'CRITICAL')),
    data_completeness_pct REAL NOT NULL DEFAULT 100.0,
    missing_inputs_json TEXT,
    explanation_summary TEXT NOT NULL,
    mitigation_recommendation TEXT NOT NULL,
    ml_climate_corridor_prob REAL,
    is_latest INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS idx_route_risk_latest ON route_risk_scores(is_latest, route_id);

-- 17. Scenario Results (Saved What-If Simulation Runs)
CREATE TABLE IF NOT EXISTS scenario_results (
    scenario_id TEXT PRIMARY KEY,
    scenario_name TEXT NOT NULL,
    scenario_type TEXT NOT NULL, -- RAIL_DISRUPTION, PORT_DELAY, MINE_REDUCTION, CLIMATE_FORCING
    target_entity_type TEXT NOT NULL,
    target_entity_id TEXT NOT NULL,
    parameters_json TEXT NOT NULL,
    baseline_summary_json TEXT NOT NULL,
    simulated_summary_json TEXT NOT NULL,
    impact_delta_json TEXT NOT NULL,
    affected_plants_json TEXT NOT NULL,
    mitigation_plan_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    data_classification TEXT NOT NULL DEFAULT '5_SCENARIO_ASSUMPTION'
);

-- Configurable Thresholds & Risk Weights
CREATE TABLE IF NOT EXISTS risk_config (
    config_key TEXT PRIMARY KEY,
    config_value TEXT NOT NULL,
    description TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
