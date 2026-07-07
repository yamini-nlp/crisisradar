from functools import lru_cache
from typing import List, Optional
from pydantic import field_validator, PostgresDsn, RedisDsn, AmqpDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore")

    APP_NAME: str = "CrisisRadar"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "production"

    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    API_KEY_HEADER: str = "X-API-Key"

    DATABASE_URL: PostgresDsn
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 10
    DATABASE_ECHO: bool = False

    REDIS_URL: RedisDsn
    REDIS_CACHE_TTL: int = 300

    RABBITMQ_URL: AmqpDsn
    CELERY_BROKER_URL: str
    CELERY_RESULT_BACKEND: str

    USGS_API_URL: str = "https://earthquake.usgs.gov/fdsnws/event/1"
    NASA_EONET_API_URL: str = "https://eonet.gsfc.nasa.gov/api/v3"
    RELIEFWEB_API_URL: str = "https://api.reliefweb.int/v1"

    INGESTION_INTERVAL_SECONDS: int = 900
    MAX_CONCURRENT_INGESTIONS: int = 5
    CIRCUIT_BREAKER_FAILURE_THRESHOLD: int = 5
    CIRCUIT_BREAKER_TIMEOUT_SECONDS: int = 60

    MAPBOX_PUBLIC_TOKEN: str = ""

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    ALERT_FROM_EMAIL: str = "alerts@crisisradar.io"

    SLACK_WEBHOOK_URL: Optional[str] = None

    ALLOWED_ORIGINS: List[str] = ["http://localhost:3000"]
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_PERIOD_SECONDS: int = 60

    ML_MODEL_DIR: str = "/app/ml/models"
    FEATURE_STORE_PATH: str = "/app/ml/feature_store"
    MODEL_RETRAIN_INTERVAL_DAYS: int = 30

    PROMETHEUS_ENABLED: bool = True
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"

    WEBSOCKET_HEARTBEAT_INTERVAL: int = 30
    MAX_WEBSOCKET_CONNECTIONS: int = 1000

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
