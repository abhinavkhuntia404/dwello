export interface HealthStatus {
  status: string;
  service: string;
  version: string;
  environment: string;
  database_connected: boolean;
  database_status: string;
  simulation_only: boolean;
  timestamp_utc: string;
}

export interface ZoneState {
  id: string;
  name: string;
  zone_type: string;
  latitude: number;
  longitude: number;
  base_demand_kw: number;
  max_capacity_kw: number;
  population_or_occupancy: number;
  current_demand_kw: number;
  baseline_kw: number;
  stochastic_kw: number;
  event_kw: number;
  provenance: string;
}

export interface SimulationEvent {
  id: string;
  event_type: string;
  affected_zone_id: string | NoneOrString;
  severity: number;
  start_tick: number;
  duration_ticks: number;
  end_tick: number;
  source: string;
  status: string;
  parameters: Record<string, unknown>;
  created_at: string;
}

type NoneOrString = string | null;

export interface TickTelemetryPoint {
  tick: number;
  simulated_time: string;
  total_demand_kw: number;
  total_solar_kw?: number;
  net_import_kw?: number;
  renewable_share_pct?: number;
  avg_battery_soc?: number;
  peak_demand_kw: number;
  zone_demands_kw: Record<string, number>;
  active_event_count: number;
}

export interface WeatherSnapshot {
  timestamp_utc: string;
  temperature_c: number;
  humidity_percent: number;
  cloud_cover_percent: number;
  precipitation_mm: number;
  wind_speed_ms: number;
  shortwave_radiation_wm2: number;
  source: string;
  provenance: string;
}

export interface WeatherForecast {
  latitude: number;
  longitude: number;
  provider_name: string;
  retrieved_at_utc: string;
  attribution: string;
  points: WeatherSnapshot[];
}

export interface SimulationState {
  id: string;
  name: string;
  seed: number;
  status: string;
  tick: number;
  tick_duration_ms: number;
  speed_multiplier: number;
  operating_mode: "AUTONOMOUS" | "MANUAL" | "OBSERVE_ONLY" | "EMERGENCY_SIMULATION";
  simulated_time: string;
  behind_ms: number;
  total_demand_kw: number;
  total_solar_kw: number;
  total_battery_power_kw: number;
  net_import_kw: number;
  renewable_share_pct: number;
  avg_battery_soc: number;
  peak_demand_kw: number;
  active_event_count: number;
  current_weather: WeatherSnapshot | null;
  zones: ZoneState[];
  active_events: SimulationEvent[];
  recent_history: TickTelemetryPoint[];
}

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

export const WS_BASE_URL =
  process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/api/v1/ws";

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });
  if (!response.ok) {
    const detail = await response.text().catch(() => "");
    throw new Error(`HTTP ${response.status}${detail ? `: ${detail}` : ""}`);
  }
  return (await response.json()) as T;
}

export function fetchHealth(): Promise<HealthStatus> {
  return requestJson<HealthStatus>("/health");
}

export function listSimulations(): Promise<SimulationState[]> {
  return requestJson<SimulationState[]>("/simulations");
}

export function createSimulation(payload?: {
  name?: string;
  seed?: number;
}): Promise<SimulationState> {
  return requestJson<SimulationState>("/simulations", {
    method: "POST",
    body: JSON.stringify(payload ?? {}),
  });
}

export function getSimulation(simId: string): Promise<SimulationState> {
  return requestJson<SimulationState>(`/simulations/${simId}`);
}

export function startSimulation(simId: string): Promise<SimulationState> {
  return requestJson<SimulationState>(`/simulations/${simId}/start`, {
    method: "POST",
  });
}

export function pauseSimulation(simId: string): Promise<SimulationState> {
  return requestJson<SimulationState>(`/simulations/${simId}/pause`, {
    method: "POST",
  });
}

export function stepSimulation(simId: string): Promise<SimulationState> {
  return requestJson<SimulationState>(`/simulations/${simId}/step`, {
    method: "POST",
  });
}

export function resetSimulation(simId: string): Promise<SimulationState> {
  return requestJson<SimulationState>(`/simulations/${simId}/reset`, {
    method: "POST",
  });
}

export function setSimulationSpeed(
  simId: string,
  speedMultiplier: number
): Promise<SimulationState> {
  return requestJson<SimulationState>(`/simulations/${simId}/speed`, {
    method: "POST",
    body: JSON.stringify({ speed_multiplier: speedMultiplier }),
  });
}

export function setOperatingMode(
  simId: string,
  mode: SimulationState["operating_mode"]
): Promise<SimulationState> {
  return requestJson<SimulationState>(`/simulations/${simId}/mode`, {
    method: "POST",
    body: JSON.stringify({ mode }),
  });
}

export function listEvents(simId: string): Promise<SimulationEvent[]> {
  return requestJson<SimulationEvent[]>(`/simulations/${simId}/events`);
}

export function injectEvent(
  simId: string,
  payload: {
    event_type: string;
    affected_zone_id: string | null;
    severity: number;
    start_tick: number | null;
    duration_ticks: number;
  }
): Promise<SimulationEvent> {
  return requestJson<SimulationEvent>(`/simulations/${simId}/events`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function cancelEvent(
  simId: string,
  eventId: string
): Promise<SimulationEvent> {
  return requestJson<SimulationEvent>(`/simulations/${simId}/events/${eventId}`, {
    method: "DELETE",
  });
}

export function fetchWeatherForecast(): Promise<WeatherForecast> {
  return requestJson<WeatherForecast>("/weather/forecast");
}

export function refreshWeather(): Promise<WeatherForecast> {
  return requestJson<WeatherForecast>("/weather/refresh", { method: "POST" });
}

export interface GridBusState {
  bus_id: number;
  name: string;
  vn_kv: number;
  vm_pu: number;
  va_degree: number;
  p_mw: number;
  zone_type: string;
  zone_id: string | null;
  status: "healthy" | "warning" | "violation";
}

export interface GridLineState {
  line_id: number;
  from_bus: number;
  to_bus: number;
  loading_percent: number;
  p_from_mw: number;
  p_to_mw: number;
  pl_mw: number;
  in_service: boolean;
  status: "healthy" | "warning" | "violation";
}

export interface GridPowerFlowState {
  converged: boolean;
  provenance: string;
  ext_grid_import_mw: number;
  total_load_mw: number;
  total_gen_mw: number;
  total_losses_mw: number;
  min_voltage_pu: number;
  max_voltage_pu: number;
  max_line_loading_pct: number;
  voltage_violations: Array<{ bus_id: number; vm_pu: number }>;
  thermal_violations: Array<{ line_id: number; loading_percent: number }>;
  buses: GridBusState[];
  lines: GridLineState[];
}

export function fetchGridState(simId: string): Promise<GridPowerFlowState> {
  return requestJson<GridPowerFlowState>(`/simulations/${simId}/grid/state`);
}

export interface TwinZoneMetrics {
  zone_id: string;
  zone_name: string;
  zone_type: string;
  sample_count: number;
  observed_kw: number;
  predicted_kw: number;
  residual_kw: number;
  mae_kw: number;
  rmse_kw: number;
  uncertainty_95_kw: number;
  scale_factor: number;
  drift_detected: boolean;
  drift_reason: string | null;
  recent_series: Array<{
    tick: number;
    observed_kw: number;
    predicted_kw: number;
    residual_kw: number;
  }>;
}

export interface TwinAssetLive {
  id: string;
  zone_id: string;
  name: string;
  asset_type: string;
  capacity_kw: number;
  capacity_kwh: number | null;
  status: string;
  provenance: string;
  actual_kw?: number;
  available_kw?: number;
  curtailed_kw?: number;
  soc?: number;
  power_kw?: number;
  available?: boolean;
  degradation_estimate_pct?: number;
  active_sessions?: number;
}

export interface TwinState {
  active_version: number;
  physical_model: {
    node_count: number;
    edge_count: number;
    immutable_to_behavioural_calibration: boolean;
    zone_bus_map: Record<string, number[]>;
    zone_der_bus: Record<string, number>;
  };
  any_drift_detected: boolean;
  zones: TwinZoneMetrics[];
  assets: TwinAssetLive[];
}

export interface TwinVersionRecord {
  version_number: number;
  model_type: string;
  zone_params: Record<string, Record<string, number>>;
  validation_metrics: Record<string, unknown>;
  approved: boolean;
  reason: string;
  is_active: boolean;
  created_at: string;
}

export function fetchTwinState(simId: string): Promise<TwinState> {
  return requestJson<TwinState>(`/simulations/${simId}/twin`);
}

export function fetchTwinVersions(simId: string): Promise<TwinVersionRecord[]> {
  return requestJson<TwinVersionRecord[]>(`/simulations/${simId}/twin/versions`);
}

export function calibrateTwin(simId: string): Promise<TwinVersionRecord> {
  return requestJson<TwinVersionRecord>(`/simulations/${simId}/twin/calibrate`, {
    method: "POST",
  });
}

export function rollbackTwin(
  simId: string,
  versionNumber: number
): Promise<{ active_version: number; restored_version: number }> {
  return requestJson(`/simulations/${simId}/twin/rollback/${versionNumber}`, {
    method: "POST",
  });
}

export interface AgentStatusItem {
  agent_id: string;
  role: string;
  status: string;
  last_tick: number;
  last_confidence: number | null;
  messages_sent: number;
  failure_count: number;
  last_error: string | null;
}

export interface AgentMessageItem {
  message_id: string;
  simulation_id: string;
  tick: number;
  sender: string;
  recipient: string;
  message_type: string;
  payload: Record<string, unknown>;
  timestamp: string;
}

export interface ForecastSnapshot {
  tick: number;
  horizon_seconds: number;
  weather_confidence: number | null;
  solar_forecast_kw: number;
  solar_confidence: number | null;
  zones: Array<{
    zone_id: string;
    zone_name: string;
    predicted_demand_kw: number;
    uncertainty_95_kw: number;
    confidence: number;
  }>;
}

export function fetchAgentsStatus(simId: string): Promise<AgentStatusItem[]> {
  return requestJson<AgentStatusItem[]>(`/simulations/${simId}/agents`);
}

export function fetchAgentMessages(
  simId: string,
  sender?: string
): Promise<AgentMessageItem[]> {
  const qs = sender ? `?sender=${encodeURIComponent(sender)}` : "";
  return requestJson<AgentMessageItem[]>(
    `/simulations/${simId}/agents/messages${qs}`
  );
}

export function fetchForecasts(simId: string): Promise<ForecastSnapshot> {
  return requestJson<ForecastSnapshot>(`/simulations/${simId}/forecasts`);
}

export interface AutomationStatus {
  operating_mode: SimulationState["operating_mode"];
  controller_type: "baseline" | "centralized" | "multi_agent";
  accepted_count: number;
  rejected_count: number;
  fallback_count: number;
  pending_approval_count: number;
  total_decisions: number;
}

export interface ControlDecisionItem {
  decision_id: string;
  tick: number;
  proposed_by: string;
  controller_type: string;
  operating_mode: string;
  triggering_observation: Record<string, unknown>;
  proposal: {
    solver_used?: string;
    battery_setpoints_kw?: Record<string, number>;
    ev_flex_curtail_kw?: Record<string, number>;
    notes?: string;
  };
  objective_value: number;
  constraints_checked: string[];
  validation_status: string;
  rejection_reason: string | null;
  fallback_used: boolean;
  before_state: Record<string, number>;
  after_state: Record<string, number>;
  created_at: string;
}

export function fetchAutomationStatus(simId: string): Promise<AutomationStatus> {
  return requestJson<AutomationStatus>(`/simulations/${simId}/automation`);
}

export function updateAutomationMode(
  simId: string,
  payload: {
    operating_mode?: SimulationState["operating_mode"];
    controller_type?: AutomationStatus["controller_type"];
  }
): Promise<AutomationStatus> {
  return requestJson<AutomationStatus>(`/simulations/${simId}/automation/mode`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchAutomationDecisions(
  simId: string
): Promise<ControlDecisionItem[]> {
  return requestJson<ControlDecisionItem[]>(
    `/simulations/${simId}/automation/decisions`
  );
}

export function approveAutomationDecision(
  simId: string,
  decisionId: string
): Promise<{ decision_id: string; status: string }> {
  return requestJson(
    `/simulations/${simId}/automation/decisions/${decisionId}/approve`,
    { method: "POST" }
  );
}

export interface AssetHealthItem {
  asset_id: string;
  zone_id: string;
  name: string;
  asset_type: string;
  available: boolean;
  loading_percent: number;
  ambient_temp_c: number;
  operating_hours: number;
  degradation_estimate_pct: number;
  health_score: number;
  anomaly_detected: boolean;
  maintenance_priority: "low" | "medium" | "high";
  explanation: string;
  provenance: string;
}

export interface ControllerBenchmarkMetrics {
  controller_type: string;
  peak_demand_kw: number;
  total_energy_kwh: number;
  energy_cost_usd: number;
  total_losses_kwh: number;
  voltage_violations: number;
  thermal_violations: number;
  violation_ticks: number;
  mae_kw: number;
  rmse_kw: number;
  battery_degradation_pct: number;
  accepted_decisions: number;
  rejected_proposals: number;
  fallback_activations: number;
  runtime_ms: number;
}

export interface ExperimentComparison {
  experiment_id: string;
  name: string;
  seed: number;
  duration_ticks: number;
  scenario_name: string;
  events: Array<Record<string, unknown>>;
  controllers: Record<string, ControllerBenchmarkMetrics>;
  created_at: string;
}

export function fetchAssetHealth(simId: string): Promise<AssetHealthItem[]> {
  return requestJson<AssetHealthItem[]>(`/simulations/${simId}/asset-health`);
}

export function runControllerComparison(payload: {
  name: string;
  seed: number;
  duration_ticks: number;
  scenario_name: string;
}): Promise<ExperimentComparison> {
  return requestJson<ExperimentComparison>("/experiments/compare", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listExperiments(): Promise<ExperimentComparison[]> {
  return requestJson<ExperimentComparison[]>("/experiments");
}

export function getExperimentExportUrl(
  expId: string,
  format: "csv" | "json"
): string {
  return `${API_BASE_URL}/experiments/${expId}/export?format=${format}`;
}
