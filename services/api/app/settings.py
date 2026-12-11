from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./nexora_council.db"
    session_cookie_name: str = "nexora_council_session"
    session_ttl_hours: int = 24
    cookie_secure: bool = False
    allowed_origins: str = "http://localhost:5173"
    chair_bootstrap_token: str = ""
    automation_job_token: str = ""
    reminder_window_hours: int = 24
    nexora_app_url: str = ""
    foundry_api_base_url: str = ""
    foundry_integration_secret: str = ""
    council_whatsapp_invite_url: str = ""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
