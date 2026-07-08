from prometheus_client import Counter, Gauge, Histogram, Info

APP_INFO = Info(
    "crisisradar_app",
    "CrisisRadar application metadata",
)

HTTP_REQUESTS_TOTAL = Counter(
    "crisisradar_http_requests_total",
    "Total HTTP requests processed",
    ["method", "endpoint", "status_code"],
)

HTTP_REQUEST_DURATION = Histogram(
    "crisisradar_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "endpoint"],
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
)

EVENTS_INGESTED_TOTAL = Counter(
    "crisisradar_events_ingested_total",
    "Total crisis events ingested",
    ["source"],
)

INGESTION_ERRORS_TOTAL = Counter(
    "crisisradar_ingestion_errors_total",
    "Total ingestion errors by source",
    ["source", "error_type"],
)

INGESTION_DURATION = Histogram(
    "crisisradar_ingestion_duration_seconds",
    "Ingestion task duration",
    ["source"],
    buckets=[1.0, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0],
)

EVENTS_SCORED_TOTAL = Counter(
    "crisisradar_events_scored_total",
    "Total events that received severity scores",
)

PREDICTIONS_MADE_TOTAL = Counter(
    "crisisradar_predictions_made_total",
    "Total escalation predictions computed",
)

ANOMALIES_DETECTED_TOTAL = Counter(
    "crisisradar_anomalies_detected_total",
    "Total anomalies detected",
    ["anomaly_type"],
)

ML_SCORING_DURATION = Histogram(
    "crisisradar_ml_scoring_duration_seconds",
    "Time to compute ML severity score for a single event",
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0],
)

WEBSOCKET_CONNECTIONS_ACTIVE = Gauge(
    "crisisradar_websocket_connections_active",
    "Number of active WebSocket connections",
)

WEBSOCKET_MESSAGES_SENT = Counter(
    "crisisradar_websocket_messages_sent_total",
    "Total WebSocket messages broadcast",
    ["message_type"],
)

ALERTS_TRIGGERED_TOTAL = Counter(
    "crisisradar_alerts_triggered_total",
    "Total alerts triggered",
    ["severity", "rule_type"],
)

ALERTS_DELIVERED_TOTAL = Counter(
    "crisisradar_alerts_delivered_total",
    "Total alerts successfully delivered",
    ["channel"],
)

CIRCUIT_BREAKER_OPEN = Gauge(
    "crisisradar_circuit_breaker_open",
    "Whether a source circuit breaker is open (1) or closed (0)",
    ["source"],
)

SOURCE_CONSECUTIVE_FAILURES = Gauge(
    "crisisradar_source_consecutive_failures",
    "Consecutive ingestion failures per source",
    ["source"],
)

SOURCE_RESPONSE_TIME_MS = Gauge(
    "crisisradar_source_response_time_ms",
    "Average response time in ms per source",
    ["source"],
)

DATA_QUALITY_SCORE = Gauge(
    "crisisradar_data_quality_score",
    "Data quality score per source (0.0-1.0)",
    ["source", "dimension"],
)

ACTIVE_EVENTS_GAUGE = Gauge(
    "crisisradar_active_events",
    "Current count of active crisis events",
    ["event_type"],
)

CLUSTER_COUNT = Gauge(
    "crisisradar_cluster_count",
    "Number of active geospatial clusters",
)

DB_QUERY_DURATION = Histogram(
    "crisisradar_db_query_duration_seconds",
    "Database query duration",
    ["operation", "table"],
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0, 5.0],
)

CACHE_HITS_TOTAL = Counter(
    "crisisradar_cache_hits_total",
    "Total Redis cache hits",
    ["cache_key_prefix"],
)

CACHE_MISSES_TOTAL = Counter(
    "crisisradar_cache_misses_total",
    "Total Redis cache misses",
    ["cache_key_prefix"],
)

MODEL_DRIFT_SCORE = Gauge(
    "crisisradar_model_drift_score",
    "ML model drift score (0.0 = no drift, 1.0 = severe drift)",
    ["model_name"],
)

NLP_PROCESSING_DURATION = Histogram(
    "crisisradar_nlp_processing_duration_seconds",
    "NLP processing duration per event",
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0],
)


def initialize_app_info(version: str, environment: str) -> None:
    APP_INFO.info(
        {
            "version": version,
            "environment": environment,
            "python_runtime": "3.12",
            "framework": "fastapi",
        }
    )


def record_ingestion(source: str, count: int, duration_seconds: float, success: bool) -> None:
    if success:
        EVENTS_INGESTED_TOTAL.labels(source=source).inc(count)
    INGESTION_DURATION.labels(source=source).observe(duration_seconds)


def record_source_health(source: str, is_open: bool, failures: int, response_ms: float) -> None:
    CIRCUIT_BREAKER_OPEN.labels(source=source).set(1.0 if is_open else 0.0)
    SOURCE_CONSECUTIVE_FAILURES.labels(source=source).set(failures)
    SOURCE_RESPONSE_TIME_MS.labels(source=source).set(response_ms)


def record_data_quality(
    source: str, completeness: float, freshness: float, consistency: float, validity: float
) -> None:
    DATA_QUALITY_SCORE.labels(source=source, dimension="completeness").set(completeness)
    DATA_QUALITY_SCORE.labels(source=source, dimension="freshness").set(freshness)
    DATA_QUALITY_SCORE.labels(source=source, dimension="consistency").set(consistency)
    DATA_QUALITY_SCORE.labels(source=source, dimension="validity").set(validity)
