from functools import lru_cache

from pydantic import Field, PostgresDsn, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_SECRET_KEY_LENGTH = 32
MIN_PASSWORD_LENGTH = 12
MIN_API_KEY_LENGTH = 32
PLACEHOLDER_MARKERS = (
    "change-this",
    "change-me",
    "changeme",
    "change-in-production",
    "super-secret",
    "your-secret",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore"
    )

    APP_NAME: str = "CrisisRadar"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "production"

    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    API_KEY_HEADER: str = "X-API-Key"

    ADMIN_USERNAME: str | None = None
    ADMIN_PASSWORD: str | None = None
    ANALYST_USERNAME: str | None = None
    ANALYST_PASSWORD: str | None = None
    API_KEYS: str = ""

    LOGIN_RATE_LIMIT_ATTEMPTS: int = Field(default=10, ge=1)
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=60, ge=1)

    DATABASE_URL: PostgresDsn
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 10
    DATABASE_ECHO: bool = False

    CELERY_BROKER_URL: str
    CELERY_RESULT_BACKEND: str

    USGS_API_URL: str = "https://earthquake.usgs.gov/fdsnws/event/1"
    NASA_EONET_API_URL: str = "https://eonet.gsfc.nasa.gov/api/v3"
    RELIEFWEB_API_URL: str = "https://api.reliefweb.int/v1"

    INGESTION_INTERVAL_SECONDS: int = 900
    CIRCUIT_BREAKER_FAILURE_THRESHOLD: int = 5
    CIRCUIT_BREAKER_TIMEOUT_SECONDS: int = 60

    ALLOWED_ORIGINS: str = "http://localhost:3000"

    ML_MODEL_DIR: str = "/app/ml/models"

    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"

    METRICS_REFRESH_INTERVAL_SECONDS: int = Field(default=30, ge=5)

    WEBSOCKET_HEARTBEAT_INTERVAL: int = 30
    MAX_WEBSOCKET_CONNECTIONS: int = 1000

    @field_validator("SECRET_KEY")
    @classmethod
    def _validate_secret_key(cls, value: str) -> str:
        value = value.strip()
        if len(value) < MIN_SECRET_KEY_LENGTH:
            raise ValueError(f"SECRET_KEY must be at least {MIN_SECRET_KEY_LENGTH} characters")
        lowered = value.lower()
        if any(marker in lowered for marker in PLACEHOLDER_MARKERS):
            raise ValueError("SECRET_KEY must not be a placeholder value")
        return value

    @field_validator(
        "ADMIN_USERNAME", "ADMIN_PASSWORD", "ANALYST_USERNAME", "ANALYST_PASSWORD", mode="before"
    )
    @classmethod
    def _blank_to_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = str(value).strip()
        return value or None

    @field_validator("ADMIN_PASSWORD", "ANALYST_PASSWORD")
    @classmethod
    def _validate_password(cls, value: str | None) -> str | None:
        if value is not None and len(value) < MIN_PASSWORD_LENGTH:
            raise ValueError(f"passwords must be at least {MIN_PASSWORD_LENGTH} characters")
        return value

    @field_validator("API_KEYS")
    @classmethod
    def _validate_api_keys(cls, value: str) -> str:
        for key in (part.strip() for part in value.split(",")):
            if key and len(key) < MIN_API_KEY_LENGTH:
                raise ValueError(f"each API key must be at least {MIN_API_KEY_LENGTH} characters")
        return value

    @model_validator(mode="after")
    def _validate_users(self) -> "Settings":
        if bool(self.ADMIN_USERNAME) != bool(self.ADMIN_PASSWORD):
            raise ValueError("ADMIN_USERNAME and ADMIN_PASSWORD must be set together")
        if bool(self.ANALYST_USERNAME) != bool(self.ANALYST_PASSWORD):
            raise ValueError("ANALYST_USERNAME and ANALYST_PASSWORD must be set together")
        if self.ADMIN_USERNAME and self.ADMIN_USERNAME == self.ANALYST_USERNAME:
            raise ValueError("ADMIN_USERNAME and ANALYST_USERNAME must differ")
        return self

    @property
    def allowed_origins_list(self) -> list[str]:
        if not self.ALLOWED_ORIGINS.strip():
            return []
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]

    @property
    def api_keys_list(self) -> list[str]:
        return [key.strip() for key in self.API_KEYS.split(",") if key.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
