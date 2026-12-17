export type EventType =
  | "earthquake"
  | "wildfire"
  | "flood"
  | "hurricane"
  | "tornado"
  | "tsunami"
  | "volcanic"
  | "drought"
  | "landslide"
  | "conflict"
  | "epidemic"
  | "industrial"
  | "unknown";

export type EventStatus = "active" | "monitoring" | "resolved" | "archived";
export type SeverityLevel = "critical" | "high" | "medium" | "low" | "minimal";
export type IngestionSource = "usgs" | "nasa_eonet" | "reliefweb" | "twitter" | "manual";

export interface GeoPoint {
  latitude: number;
  longitude: number;
  altitude_meters?: number;
}

export interface SeverityScore {
  id: string;
  score: number;
  confidence_lower: number;
  confidence_upper: number;
  severity_level: SeverityLevel;
  feature_contributions: Record<string, number>;
  model_version: string;
  computed_at: string;
  explanation: Record<string, unknown>;
}

export interface EscalationPrediction {
  id: string;
  probability_7d: number;
  confidence: number;
  top_factors: Array<{
    factor: string;
    technical_name: string;
    contribution: number;
    direction: string;
    magnitude: number;
    method: "shap_tree_explainer" | "rule_based_additive_contribution";
  }>;
  shap_values: Record<string, number>;
  model_version: string;
  predicted_at: string;
  reasoning: string;
  limitations: string[];
}

export interface AnomalyDetection {
  id: string;
  anomaly_score: number;
  is_anomaly: boolean;
  anomaly_type: string;
  contributing_features: Record<string, number>;
  detected_at: string;
  description: string;
}

export interface NLPSummary {
  id: string;
  summary_text: string;
  entities: Array<{ text: string; label: string; description: string }>;
  keywords: string[];
  sentiment_score: number;
  sentiment_label: string;
  detected_language: string;
  processed_at: string;
}

export interface CrisisEvent {
  id: string;
  external_id: string;
  source: IngestionSource;
  event_type: EventType;
  status: EventStatus;
  title: string;
  description?: string;
  location: GeoPoint | null;
  location_name: string;
  country_code: string;
  region: string;
  magnitude: number | null;
  magnitude_unit: string;
  affected_area_km2?: number | null;
  affected_population: number | null;
  casualty_count: number | null;
  displacement_count?: number | null;
  confidence_score: number;
  source_url: string;
  occurred_at: string;
  ingested_at: string;
  updated_at?: string;
  severity_score: SeverityScore | null;
  escalation_prediction?: EscalationPrediction | null;
  anomaly_detection?: AnomalyDetection | null;
  nlp_summary?: NLPSummary | null;
  tags: string[];
  cluster_id: string | null;
  raw_data?: Record<string, unknown>;
}

export interface CrisisCluster {
  id: string;
  cluster_label: number;
  centroid: GeoPoint;
  event_count: number;
  radius_km: number;
  dominant_event_type: EventType;
  average_severity: number;
  bounding_box?: {
    min_latitude: number;
    min_longitude: number;
    max_latitude: number;
    max_longitude: number;
  };
  created_at: string;
  updated_at: string;
}

export interface Alert {
  id: string;
  rule_id: string;
  event_id: string | null;
  title: string;
  message: string;
  severity: SeverityLevel;
  triggered_at: string;
  delivery_status: string;
  acknowledged: boolean;
  acknowledged_by: string | null;
  reasoning: Record<string, unknown>;
  cluster_id?: string | null;
  delivered_at?: string | null;
  acknowledged_at?: string | null;
}

export interface AlertRule {
  id: string;
  name: string;
  description: string;
  rule_type: string;
  conditions: Record<string, unknown>;
  notification_channels: string[];
  is_active: boolean;
  cooldown_minutes: number;
  created_at: string;
}

export interface ModelVersion {
  id: string;
  model_name: string;
  version: string;
  model_type: string;
  metrics: Record<string, number>;
  feature_importance: Record<string, number>;
  training_samples: number;
  training_duration_seconds?: number;
  is_active: boolean;
  created_at: string;
  deployed_at: string | null;
}

export interface SourceHealth {
  source: IngestionSource;
  is_healthy: boolean;
  last_successful_fetch: string | null;
  last_failed_fetch?: string | null;
  consecutive_failures: number;
  average_response_ms: number;
  events_ingested_24h: number;
  circuit_breaker_open: boolean;
  checked_at: string;
  error_message: string | null;
}

export interface DataQuality {
  source: IngestionSource;
  completeness_score: number;
  freshness_score: number;
  consistency_score: number;
  validity_score: number;
  overall_score: number;
  record_count: number;
  null_rate: number;
  duplicate_rate: number;
  schema_drift_detected: boolean;
  measured_at: string;
}

export interface EventStats {
  total_events: number;
  active_events: number;
  events_last_24h: number;
  events_last_7d: number;
  average_severity: number;
  critical_events: number;
  events_by_type: Record<string, number>;
  events_by_source: Record<string, number>;
  top_affected_countries: Array<{ country_code: string; count: number }>;
  anomaly_rate: number;
  high_escalation_count: number;
}

export interface TimeSeriesPoint {
  timestamp: string;
  count: number;
  average_severity?: number;
}

export interface TrendAnalysis {
  interval: string;
  event_type?: string;
  start_date: string;
  end_date: string;
  series: TimeSeriesPoint[];
  total_events: number;
  trend_direction: string;
  trend_percentage_change: number;
  anomaly_periods: string[];
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface EventFilters {
  page?: number;
  page_size?: number;
  event_types?: EventType[];
  sources?: IngestionSource[];
  status?: EventStatus;
  min_severity?: number;
  max_severity?: number;
  start_date?: string;
  end_date?: string;
  country_code?: string;
  search_query?: string;
  sort_by?: string;
  sort_desc?: boolean;
  min_lat?: number;
  max_lat?: number;
  min_lon?: number;
  max_lon?: number;
}

export interface WSMessage {
  type:
    | "initial_state"
    | "new_event"
    | "severity_update"
    | "alert"
    | "heartbeat"
    | "refresh"
    | "pong"
    | "subscription_ack";
  events?: CrisisEvent[];
  event?: CrisisEvent;
  event_id?: string;
  severity?: Partial<SeverityScore>;
  alert?: Alert;
  timestamp: string;
  connection_count?: number;
}

export interface MapViewState {
  longitude: number;
  latitude: number;
  zoom: number;
  pitch?: number;
  bearing?: number;
}

export const SEVERITY_COLORS: Record<SeverityLevel, string> = {
  critical: "#ef4444",
  high: "#f97316",
  medium: "#eab308",
  low: "#22c55e",
  minimal: "#6b7280",
};

export const EVENT_TYPE_COLORS: Record<EventType, string> = {
  earthquake: "#ef4444",
  wildfire: "#f97316",
  flood: "#3b82f6",
  hurricane: "#8b5cf6",
  tornado: "#a855f7",
  tsunami: "#06b6d4",
  volcanic: "#dc2626",
  drought: "#d97706",
  landslide: "#92400e",
  conflict: "#991b1b",
  epidemic: "#15803d",
  industrial: "#374151",
  unknown: "#6b7280",
};

export const EVENT_TYPE_ICONS: Record<EventType, string> = {
  earthquake: "🌍",
  wildfire: "🔥",
  flood: "🌊",
  hurricane: "🌀",
  tornado: "🌪️",
  tsunami: "🌊",
  volcanic: "🌋",
  drought: "☀️",
  landslide: "⛰️",
  conflict: "⚔️",
  epidemic: "🦠",
  industrial: "🏭",
  unknown: "❓",
};
