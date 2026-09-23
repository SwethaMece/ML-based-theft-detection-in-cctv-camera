from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Theft Detection Backend"
    app_env: str = "development"
    api_prefix: str = "/api"
    mongodb_uri: str
    mongodb_db: str = "theft_detection"
    ml_service_url: str = "http://localhost:8001"
    alert_confidence_threshold: float = 0.85
    alert_cooldown_seconds: int = 12
    prolonged_suspicion_minutes: int = 10
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    twilio_call_url: str = ""
    public_base_url: str = ""
    telegram_bot_token: str = ""
    cors_origins: str = "http://localhost:5173"
    jwt_secret_key: str = "change-this-in-production"
    jwt_algorithm: str = "HS256"
    jwt_exp_minutes: int = 60 * 12


@lru_cache
def get_settings() -> Settings:
    return Settings()
