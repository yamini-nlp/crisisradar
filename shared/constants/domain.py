EVENT_TYPES = [
    "earthquake", "wildfire", "flood", "hurricane", "tornado",
    "tsunami", "volcanic", "drought", "landslide", "conflict",
    "epidemic", "industrial", "unknown",
]

INGESTION_SOURCES = ["usgs", "nasa_eonet", "reliefweb", "twitter", "manual"]

SEVERITY_LEVELS = ["critical", "high", "medium", "low", "minimal"]

EVENT_STATUSES = ["active", "monitoring", "resolved", "archived"]

SEVERITY_THRESHOLDS = {
    "critical": 8.0,
    "high": 6.0,
    "medium": 4.0,
    "low": 2.0,
    "minimal": 0.0,
}

HIGH_RISK_COUNTRIES_BY_TYPE = {
    "earthquake": ["JP", "TR", "ID", "CL", "US", "CN", "IR", "PH", "NZ", "GR", "IT", "MX"],
    "wildfire":   ["AU", "US", "CA", "RU", "BR", "PT", "GR", "TR"],
    "flood":      ["BD", "IN", "PK", "CN", "NG", "ET", "MZ", "VN", "MM", "KH"],
    "hurricane":  ["US", "PH", "JM", "CU", "HT", "MX", "BD", "IN", "JP", "VN"],
    "epidemic":   ["CD", "NG", "ET", "SD", "SO", "YE", "AF", "SS", "CF", "ML"],
}

POPULATION_DENSITY_BY_TYPE = {
    "earthquake": 1.0,
    "wildfire":   0.3,
    "flood":      0.8,
    "hurricane":  0.9,
    "tsunami":    1.2,
    "volcanic":   0.6,
    "epidemic":   1.5,
    "conflict":   1.0,
    "drought":    0.5,
    "landslide":  0.4,
    "tornado":    0.7,
    "industrial": 0.5,
    "unknown":    0.3,
}

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200
DEFAULT_CACHE_TTL_SECONDS = 300
DEFAULT_INGESTION_INTERVAL_SECONDS = 900
MIN_CLUSTER_SIZE = 3
MAX_CLUSTER_RADIUS_KM = 500.0
EARTH_RADIUS_KM = 6371.0
