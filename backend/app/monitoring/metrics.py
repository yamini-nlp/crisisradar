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

WEBSOCKET_CONNECTIONS_ACTIVE = Gauge(
    "crisisradar_websocket_connections_active",
    "Number of authenticated active WebSocket connections",
)

WEBSOCKET_MESSAGES_SENT = Counter(
    "crisisradar_websocket_messages_sent_total",
    "Total WebSocket messages sent to clients",
    ["message_type"],
)

ACTIVE_EVENTS_GAUGE = Gauge(
    "crisisradar_active_events",
    "Current count of active crisis events",
    ["event_type"],
)

EVENTS_INGESTED_24H = Gauge(
    "crisisradar_events_ingested_24h",
    "Events newly ingested in the last 24 hours",
    ["source"],
)

INGESTION_JOBS_24H = Gauge(
    "crisisradar_ingestion_jobs_24h",
    "Ingestion jobs started in the last 24 hours by outcome",
    ["source", "status"],
)

CLUSTER_COUNT = Gauge(
    "crisisradar_cluster_count",
    "Number of active geospatial clusters",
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
    "Last observed source response time in ms",
    ["source"],
)

DATA_QUALITY_SCORE = Gauge(
    "crisisradar_data_quality_score",
    "Latest data quality score per source (0.0-1.0)",
    ["source", "dimension"],
)

UNACKNOWLEDGED_ALERTS = Gauge(
    "crisisradar_unacknowledged_alerts",
    "Unacknowledged alerts by severity",
    ["severity"],
)

ANOMALIES_7D = Gauge(
    "crisisradar_anomalies_7d",
    "Anomalies detected in the last 7 days by type",
    ["anomaly_type"],
)


def initialize_app_info(version: str, environment: str) -> None:
    APP_INFO.info(
        {
            "version": version,
            "environment": environment,
            "framework": "fastapi",
        }
    )
