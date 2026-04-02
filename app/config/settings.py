from pydantic_settings import BaseSettings
from pydantic import Field
from functools import lru_cache
from typing import List


class Settings(BaseSettings):
    # Application
    app_name: str = Field(default="BPM Notification Service", env="APP_NAME")
    app_version: str = Field(default="1.0.0", env="APP_VERSION")
    app_env: str = Field(default="development", env="APP_ENV")
    debug: bool = Field(default=True, env="DEBUG")

    # Security
    secret_key: str = Field(default="change-this-in-production-must-be-32chars", env="SECRET_KEY")
    algorithm: str = Field(default="HS256", env="ALGORITHM")
    access_token_expire_minutes: int = Field(default=30, env="ACCESS_TOKEN_EXPIRE_MINUTES")

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://postgres:password@localhost:5432/bpm_db",
        env="DATABASE_URL",
    )

    # Redis
    redis_url: str = Field(default="redis://localhost:6379/0", env="REDIS_URL")

    # Firebase FCM
    firebase_credentials_path: str = Field(
        default="./firebase-credentials.json", env="FIREBASE_CREDENTIALS_PATH"
    )
    firebase_project_id: str = Field(default="", env="FIREBASE_PROJECT_ID")

    # BPM
    bpm_max_retries: int = Field(default=3, env="BPM_MAX_RETRIES")
    bpm_retry_delay_seconds: int = Field(default=5, env="BPM_RETRY_DELAY_SECONDS")
    bpm_task_timeout_seconds: int = Field(default=300, env="BPM_TASK_TIMEOUT_SECONDS")
    bpm_default_priority: int = Field(default=5, env="BPM_DEFAULT_PRIORITY")

    # WebSocket
    ws_heartbeat_interval: int = Field(default=30, env="WS_HEARTBEAT_INTERVAL")
    ws_max_connections_per_tenant: int = Field(default=100, env="WS_MAX_CONNECTIONS_PER_TENANT")

    # Notification
    notification_batch_size: int = Field(default=100, env="NOTIFICATION_BATCH_SIZE")
    notification_ttl_days: int = Field(default=30, env="NOTIFICATION_TTL_DAYS")

    # CORS
    allowed_origins: List[str] = Field(
        default=["http://localhost:3000", "http://localhost:8080"],
    )

    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
