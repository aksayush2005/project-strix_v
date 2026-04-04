from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AegisGuard++"
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    database_url: str = "sqlite:///./data/aegisguard.db"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"
    redis_url: str = "redis://localhost:6379/0"
    media_storage_path: str = "./data/media"
    q_table_path: str = "./data/q_table.json"
    default_watermark_profile: str = "premium-release"
    default_policy_name: str = "adaptive-v1"
    web_user_agent: str = "AegisGuardBot/1.0 (+https://example.com/security)"
    youtube_api_key: str | None = None
    discord_bot_token: str | None = None
    telegram_bot_token: str | None = None
    secret_key: str = "your-secret-key-here-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
