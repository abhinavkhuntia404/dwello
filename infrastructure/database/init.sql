CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS projects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS simulations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID REFERENCES projects(id),
    name TEXT NOT NULL,
    seed BIGINT NOT NULL,
    status TEXT NOT NULL,
    tick BIGINT DEFAULT 0,
    tick_duration_ms INTEGER DEFAULT 1000,
    speed_multiplier NUMERIC DEFAULT 1,
    configuration JSONB NOT NULL,
    started_at TIMESTAMPTZ,
    ended_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS zones (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    simulation_id UUID REFERENCES simulations(id),
    name TEXT NOT NULL,
    zone_type TEXT NOT NULL,
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    metadata JSONB DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS assets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    simulation_id UUID REFERENCES simulations(id),
    zone_id UUID REFERENCES zones(id),
    name TEXT NOT NULL,
    asset_type TEXT NOT NULL,
    capacity_kw DOUBLE PRECISION,
    capacity_kwh DOUBLE PRECISION,
    parameters JSONB DEFAULT '{}',
    status TEXT DEFAULT 'available'
);

CREATE TABLE IF NOT EXISTS grid_nodes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    simulation_id UUID REFERENCES simulations(id),
    name TEXT NOT NULL,
    nominal_voltage_kv DOUBLE PRECISION,
    node_type TEXT NOT NULL,
    parameters JSONB DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS grid_edges (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    simulation_id UUID REFERENCES simulations(id),
    from_node UUID REFERENCES grid_nodes(id),
    to_node UUID REFERENCES grid_nodes(id),
    edge_type TEXT NOT NULL,
    parameters JSONB DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS weather_observations (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    simulation_id UUID REFERENCES simulations(id),
    observed_at TIMESTAMPTZ NOT NULL,
    simulation_tick BIGINT,
    source TEXT NOT NULL,
    temperature_c DOUBLE PRECISION,
    humidity_percent DOUBLE PRECISION,
    cloud_cover_percent DOUBLE PRECISION,
    precipitation_mm DOUBLE PRECISION,
    wind_speed_ms DOUBLE PRECISION,
    shortwave_radiation_wm2 DOUBLE PRECISION,
    raw_payload JSONB
);

CREATE TABLE IF NOT EXISTS simulation_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    simulation_id UUID REFERENCES simulations(id),
    tick BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    severity DOUBLE PRECISION,
    duration_ticks BIGINT,
    affected_zone UUID REFERENCES zones(id),
    parameters JSONB DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS telemetry (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    simulation_id UUID REFERENCES simulations(id),
    tick BIGINT NOT NULL,
    asset_id UUID REFERENCES assets(id),
    zone_id UUID REFERENCES zones(id),
    metric TEXT NOT NULL,
    value DOUBLE PRECISION NOT NULL,
    unit TEXT NOT NULL,
    UNIQUE (simulation_id, tick, asset_id, metric)
);

CREATE TABLE IF NOT EXISTS agent_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    simulation_id UUID REFERENCES simulations(id),
    tick BIGINT NOT NULL,
    sender TEXT NOT NULL,
    recipient TEXT NOT NULL,
    message_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS control_decisions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    simulation_id UUID REFERENCES simulations(id),
    tick BIGINT NOT NULL,
    proposed_by TEXT NOT NULL,
    decision_type TEXT NOT NULL,
    proposal JSONB NOT NULL,
    validation_status TEXT NOT NULL,
    rejection_reason TEXT,
    execution_result JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS twin_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    simulation_id UUID REFERENCES simulations(id),
    version_number INTEGER NOT NULL,
    model_type TEXT NOT NULL,
    parameters JSONB NOT NULL,
    validation_metrics JSONB,
    approved BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (simulation_id, model_type, version_number)
);

CREATE TABLE IF NOT EXISTS experiments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID REFERENCES projects(id),
    name TEXT NOT NULL,
    seed BIGINT NOT NULL,
    scenario JSONB NOT NULL,
    controller_type TEXT NOT NULL,
    results JSONB,
    status TEXT DEFAULT 'pending',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS checkpoints (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    simulation_id UUID REFERENCES simulations(id),
    tick BIGINT NOT NULL,
    label TEXT,
    state_snapshot JSONB NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_telemetry_sim_tick ON telemetry(simulation_id, tick);
CREATE INDEX IF NOT EXISTS idx_weather_sim_time ON weather_observations(simulation_id, observed_at);
CREATE INDEX IF NOT EXISTS idx_events_sim_tick ON simulation_events(simulation_id, tick);
CREATE INDEX IF NOT EXISTS idx_decisions_sim_tick ON control_decisions(simulation_id, tick);
