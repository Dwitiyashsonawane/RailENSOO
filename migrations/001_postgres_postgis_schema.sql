-- RailENSO Intelligence: PostgreSQL + PostGIS Production Schema (Migration 001)
-- Target spatial schema for Pan-India deployment when DATABASE_URL points to PostgreSQL/PostGIS.

CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS schema_migrations (
    version VARCHAR(64) PRIMARY KEY,
    description TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS coal_mines (
    mine_id VARCHAR(64) PRIMARY KEY,
    name TEXT NOT NULL,
    coalfield TEXT NOT NULL,
    state TEXT NOT NULL,
    district TEXT,
    operator TEXT NOT NULL,
    coal_type TEXT NOT NULL DEFAULT 'Thermal (Non-Coking)',
    grade TEXT,
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN 6.0 AND 38.0),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN 68.0 AND 98.0),
    geom GEOGRAPHY(Point, 4326) GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography) STORED,
    production_capacity_mtpa DOUBLE PRECISION NOT NULL CHECK (production_capacity_mtpa >= 0),
    actual_production_mtpa DOUBLE PRECISION,
    daily_dispatch_tonnes DOUBLE PRECISION NOT NULL DEFAULT 0,
    rail_loading_point TEXT,
    supplier_status VARCHAR(32) NOT NULL DEFAULT 'CANDIDATE',
    source TEXT NOT NULL,
    collection_date DATE NOT NULL,
    observation_period TEXT NOT NULL,
    units TEXT NOT NULL,
    data_classification VARCHAR(48) NOT NULL,
    data_status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
    last_updated TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_pg_mines_geom ON coal_mines USING GIST(geom);

CREATE TABLE IF NOT EXISTS ports (
    port_id VARCHAR(64) PRIMARY KEY,
    name TEXT NOT NULL,
    state TEXT NOT NULL,
    coast VARCHAR(32) NOT NULL,
    port_type TEXT NOT NULL,
    operator TEXT,
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN 6.0 AND 38.0),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN 68.0 AND 98.0),
    geom GEOGRAPHY(Point, 4326) GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography) STORED,
    handling_capacity_mtpa DOUBLE PRECISION NOT NULL,
    import_volume_mtpa DOUBLE PRECISION NOT NULL DEFAULT 0,
    daily_dispatch_tonnes DOUBLE PRECISION NOT NULL DEFAULT 0,
    import_origins JSONB,
    congestion_index DOUBLE PRECISION NOT NULL DEFAULT 0.2,
    rail_connected BOOLEAN NOT NULL DEFAULT TRUE,
    source TEXT NOT NULL,
    collection_date DATE NOT NULL,
    observation_period TEXT NOT NULL,
    units TEXT NOT NULL,
    data_classification VARCHAR(48) NOT NULL,
    data_status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
    last_updated TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_pg_ports_geom ON ports USING GIST(geom);

CREATE TABLE IF NOT EXISTS power_plants (
    plant_id VARCHAR(64) PRIMARY KEY,
    name TEXT NOT NULL,
    operator TEXT NOT NULL,
    state TEXT NOT NULL,
    region TEXT,
    plant_type TEXT NOT NULL,
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN 6.0 AND 38.0),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN 68.0 AND 98.0),
    geom GEOGRAPHY(Point, 4326) GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography) STORED,
    installed_capacity_mw DOUBLE PRECISION NOT NULL CHECK (installed_capacity_mw > 0),
    daily_consumption_tonnes DOUBLE PRECISION NOT NULL CHECK (daily_consumption_tonnes > 0),
    normative_stock_days DOUBLE PRECISION NOT NULL DEFAULT 15.0,
    critical_threshold_days DOUBLE PRECISION NOT NULL DEFAULT 3.0,
    high_risk_threshold_days DOUBLE PRECISION NOT NULL DEFAULT 5.0,
    moderate_threshold_days DOUBLE PRECISION NOT NULL DEFAULT 10.0,
    primary_coal_mode TEXT NOT NULL,
    source TEXT NOT NULL,
    collection_date DATE NOT NULL,
    observation_period TEXT NOT NULL,
    units TEXT NOT NULL,
    data_classification VARCHAR(48) NOT NULL,
    data_status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
    last_updated TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_pg_plants_geom ON power_plants USING GIST(geom);

CREATE TABLE IF NOT EXISTS railway_stations (
    station_id VARCHAR(64) PRIMARY KEY,
    station_code VARCHAR(16) NOT NULL,
    name TEXT NOT NULL,
    state TEXT NOT NULL,
    zone VARCHAR(16) NOT NULL,
    station_role TEXT NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    geom GEOGRAPHY(Point, 4326) GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography) STORED,
    rakes_per_day_capacity INTEGER DEFAULT 12,
    source TEXT NOT NULL,
    collection_date DATE NOT NULL,
    observation_period TEXT NOT NULL,
    units TEXT NOT NULL,
    data_classification VARCHAR(48) NOT NULL,
    data_status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
    last_updated TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS logistics_hubs (
    hub_id VARCHAR(64) PRIMARY KEY,
    name TEXT NOT NULL,
    hub_type TEXT NOT NULL,
    state TEXT NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    geom GEOGRAPHY(Point, 4326) GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography) STORED,
    storage_capacity_tonnes DOUBLE PRECISION NOT NULL,
    current_inventory_tonnes DOUBLE PRECISION NOT NULL DEFAULT 0,
    connected_corridor TEXT,
    source TEXT NOT NULL,
    collection_date DATE NOT NULL,
    observation_period TEXT NOT NULL,
    units TEXT NOT NULL,
    data_classification VARCHAR(48) NOT NULL,
    data_status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
    last_updated TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS railway_segments (
    segment_id VARCHAR(64) PRIMARY KEY,
    name TEXT NOT NULL,
    state TEXT NOT NULL,
    region TEXT,
    corridor TEXT,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    geometry_geojson JSONB NOT NULL,
    rainfall DOUBLE PRECISION NOT NULL,
    rainfall_anomaly DOUBLE PRECISION NOT NULL,
    temperature DOUBLE PRECISION NOT NULL,
    temperature_anomaly DOUBLE PRECISION NOT NULL,
    enso_index DOUBLE PRECISION NOT NULL,
    enso_state VARCHAR(32) NOT NULL,
    iod_index DOUBLE PRECISION NOT NULL,
    elevation DOUBLE PRECISION NOT NULL,
    slope DOUBLE PRECISION NOT NULL,
    flood_frequency INTEGER NOT NULL,
    landslide_frequency INTEGER NOT NULL,
    heat_exposure DOUBLE PRECISION NOT NULL,
    population_exposure DOUBLE PRECISION NOT NULL,
    track_length DOUBLE PRECISION NOT NULL,
    asset_criticality DOUBLE PRECISION NOT NULL,
    risk_score DOUBLE PRECISION NOT NULL,
    risk_level VARCHAR(16) NOT NULL,
    data_classification VARCHAR(48) NOT NULL,
    source TEXT NOT NULL,
    last_updated TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS transport_routes (
    route_id VARCHAR(64) PRIMARY KEY,
    route_name TEXT NOT NULL,
    corridor_code VARCHAR(64) NOT NULL,
    origin_type VARCHAR(16) NOT NULL,
    origin_id VARCHAR(64) NOT NULL,
    destination_type VARCHAR(16) NOT NULL,
    destination_id VARCHAR(64) NOT NULL,
    transport_mode VARCHAR(32) NOT NULL,
    coal_source_type VARCHAR(16) NOT NULL,
    distance_km DOUBLE PRECISION NOT NULL,
    estimated_transit_hours DOUBLE PRECISION NOT NULL,
    avg_delay_hours DOUBLE PRECISION NOT NULL DEFAULT 0,
    on_time_pct DOUBLE PRECISION NOT NULL DEFAULT 85.0,
    daily_volume_tonnes DOUBLE PRECISION NOT NULL DEFAULT 0,
    max_capacity_tonnes DOUBLE PRECISION NOT NULL DEFAULT 0,
    cost_per_tonne_inr DOUBLE PRECISION,
    alternative_routes_count INTEGER NOT NULL DEFAULT 1,
    is_verified_corridor BOOLEAN NOT NULL DEFAULT FALSE,
    geometry_geojson JSONB NOT NULL,
    source TEXT NOT NULL,
    collection_date DATE NOT NULL,
    observation_period TEXT NOT NULL,
    units TEXT NOT NULL,
    data_classification VARCHAR(48) NOT NULL,
    data_status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
    last_updated TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS route_segments (
    id SERIAL PRIMARY KEY,
    route_id VARCHAR(64) NOT NULL REFERENCES transport_routes(route_id) ON DELETE CASCADE,
    sequence_order INTEGER NOT NULL,
    segment_id VARCHAR(64) REFERENCES railway_segments(segment_id),
    segment_name TEXT NOT NULL,
    mode VARCHAR(24) NOT NULL,
    distance_km DOUBLE PRECISION NOT NULL,
    transit_hours DOUBLE PRECISION NOT NULL,
    start_lat DOUBLE PRECISION NOT NULL,
    start_lon DOUBLE PRECISION NOT NULL,
    end_lat DOUBLE PRECISION NOT NULL,
    end_lon DOUBLE PRECISION NOT NULL,
    climate_exposure_zone TEXT
);

CREATE TABLE IF NOT EXISTS coal_suppliers (
    supplier_id VARCHAR(64) PRIMARY KEY,
    name TEXT NOT NULL,
    short_code VARCHAR(32) NOT NULL,
    supplier_type VARCHAR(32) NOT NULL,
    parent_organization TEXT,
    headquarters_state TEXT,
    reliability_index DOUBLE PRECISION DEFAULT 0.85,
    source TEXT NOT NULL,
    data_classification VARCHAR(48) NOT NULL,
    last_updated TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS supply_relationships (
    relationship_id VARCHAR(64) PRIMARY KEY,
    supplier_id VARCHAR(64) REFERENCES coal_suppliers(supplier_id),
    origin_type VARCHAR(16) NOT NULL,
    origin_id VARCHAR(64) NOT NULL,
    plant_id VARCHAR(64) NOT NULL REFERENCES power_plants(plant_id) ON DELETE CASCADE,
    route_id VARCHAR(64) NOT NULL REFERENCES transport_routes(route_id) ON DELETE CASCADE,
    contracted_daily_tonnes DOUBLE PRECISION NOT NULL,
    actual_avg_daily_tonnes DOUBLE PRECISION NOT NULL,
    supply_share_pct DOUBLE PRECISION NOT NULL,
    relationship_status VARCHAR(32) NOT NULL DEFAULT 'ILLUSTRATIVE',
    priority_tier VARCHAR(24) NOT NULL DEFAULT 'PRIMARY',
    source TEXT NOT NULL,
    collection_date DATE NOT NULL,
    observation_period TEXT NOT NULL,
    units TEXT NOT NULL,
    data_classification VARCHAR(48) NOT NULL,
    last_updated TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS coal_dispatches (
    dispatch_id SERIAL PRIMARY KEY,
    origin_type VARCHAR(16) NOT NULL,
    origin_id VARCHAR(64) NOT NULL,
    route_id VARCHAR(64) REFERENCES transport_routes(route_id),
    period_month VARCHAR(16) NOT NULL,
    dispatched_tonnes DOUBLE PRECISION NOT NULL,
    planned_tonnes DOUBLE PRECISION NOT NULL,
    rakes_loaded INTEGER,
    avg_delay_hours DOUBLE PRECISION DEFAULT 0,
    source TEXT NOT NULL,
    data_classification VARCHAR(48) NOT NULL,
    last_updated TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS coal_inventory (
    inventory_id SERIAL PRIMARY KEY,
    plant_id VARCHAR(64) NOT NULL REFERENCES power_plants(plant_id) ON DELETE CASCADE,
    observation_date DATE NOT NULL,
    stock_tonnes DOUBLE PRECISION NOT NULL,
    incoming_tonnes DOUBLE PRECISION NOT NULL DEFAULT 0,
    coverage_days DOUBLE PRECISION NOT NULL,
    inventory_status VARCHAR(24) NOT NULL,
    is_latest BOOLEAN NOT NULL DEFAULT FALSE,
    source TEXT NOT NULL,
    data_classification VARCHAR(48) NOT NULL,
    last_updated TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS plant_consumption (
    consumption_id SERIAL PRIMARY KEY,
    plant_id VARCHAR(64) NOT NULL REFERENCES power_plants(plant_id) ON DELETE CASCADE,
    period_date VARCHAR(16) NOT NULL,
    granularity VARCHAR(16) NOT NULL DEFAULT 'DAILY',
    coal_consumed_tonnes DOUBLE PRECISION NOT NULL,
    expected_requirement_tonnes DOUBLE PRECISION NOT NULL,
    plf_pct DOUBLE PRECISION,
    source TEXT NOT NULL,
    data_classification VARCHAR(48) NOT NULL,
    last_updated TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS climate_indicators (
    indicator_id SERIAL PRIMARY KEY,
    period_month VARCHAR(16) NOT NULL UNIQUE,
    oni_enso_index DOUBLE PRECISION NOT NULL,
    soi_index DOUBLE PRECISION,
    iod_dmi_index DOUBLE PRECISION NOT NULL,
    enso_phase VARCHAR(24) NOT NULL,
    horizon_type VARCHAR(24) NOT NULL DEFAULT 'HISTORICAL',
    confidence_low DOUBLE PRECISION,
    confidence_high DOUBLE PRECISION,
    source TEXT NOT NULL,
    data_classification VARCHAR(48) NOT NULL,
    last_updated TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS climate_observations (
    observation_id SERIAL PRIMARY KEY,
    region_name TEXT NOT NULL,
    state TEXT NOT NULL,
    period_month VARCHAR(16) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    rainfall_mm DOUBLE PRECISION NOT NULL,
    rainfall_anomaly_sigma DOUBLE PRECISION NOT NULL,
    temperature_c DOUBLE PRECISION NOT NULL,
    temperature_anomaly_c DOUBLE PRECISION NOT NULL,
    flood_exposure_idx DOUBLE PRECISION NOT NULL,
    heatwave_exposure_idx DOUBLE PRECISION NOT NULL,
    cyclone_port_exposure_idx DOUBLE PRECISION NOT NULL DEFAULT 0,
    source TEXT NOT NULL,
    data_classification VARCHAR(48) NOT NULL,
    last_updated TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS disruption_events (
    event_id VARCHAR(64) PRIMARY KEY,
    title TEXT NOT NULL,
    event_type VARCHAR(48) NOT NULL,
    severity VARCHAR(24) NOT NULL,
    affected_route_id VARCHAR(64) REFERENCES transport_routes(route_id),
    affected_segment_id VARCHAR(64) REFERENCES railway_segments(segment_id),
    affected_port_id VARCHAR(64) REFERENCES ports(port_id),
    affected_mine_id VARCHAR(64) REFERENCES coal_mines(mine_id),
    start_date DATE NOT NULL,
    expected_duration_days DOUBLE PRECISION NOT NULL,
    capacity_reduction_pct DOUBLE PRECISION NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'ACTIVE',
    description TEXT NOT NULL,
    source TEXT NOT NULL,
    data_classification VARCHAR(48) NOT NULL,
    last_updated TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS route_risk_scores (
    risk_id SERIAL PRIMARY KEY,
    route_id VARCHAR(64) NOT NULL REFERENCES transport_routes(route_id) ON DELETE CASCADE,
    plant_id VARCHAR(64) REFERENCES power_plants(plant_id),
    computed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    climate_risk DOUBLE PRECISION,
    transport_risk DOUBLE PRECISION,
    inventory_risk DOUBLE PRECISION,
    supplier_dependency_risk DOUBLE PRECISION,
    demand_pressure_risk DOUBLE PRECISION,
    alt_route_vulnerability DOUBLE PRECISION,
    composite_score DOUBLE PRECISION NOT NULL,
    risk_category VARCHAR(24) NOT NULL,
    data_completeness_pct DOUBLE PRECISION NOT NULL DEFAULT 100.0,
    missing_inputs_json JSONB,
    explanation_summary TEXT NOT NULL,
    mitigation_recommendation TEXT NOT NULL,
    ml_climate_corridor_prob DOUBLE PRECISION,
    is_latest BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS scenario_results (
    scenario_id VARCHAR(64) PRIMARY KEY,
    scenario_name TEXT NOT NULL,
    scenario_type VARCHAR(32) NOT NULL,
    target_entity_type VARCHAR(32) NOT NULL,
    target_entity_id VARCHAR(64) NOT NULL,
    parameters_json JSONB NOT NULL,
    baseline_summary_json JSONB NOT NULL,
    simulated_summary_json JSONB NOT NULL,
    impact_delta_json JSONB NOT NULL,
    affected_plants_json JSONB NOT NULL,
    mitigation_plan_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    data_classification VARCHAR(48) NOT NULL DEFAULT '5_SCENARIO_ASSUMPTION'
);

CREATE TABLE IF NOT EXISTS risk_config (
    config_key VARCHAR(64) PRIMARY KEY,
    config_value TEXT NOT NULL,
    description TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
