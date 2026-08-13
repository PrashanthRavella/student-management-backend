from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Prashanth — Student Management Portal API"
    app_env: str = "development"
    database_url: str
    cors_origins: str = "http://localhost:5173"
    session_cookie_name: str = "student_portal_session"
    csrf_cookie_name: str = "student_portal_csrf"
    session_hours: int = 8
    release_version: str = "2.0.0-dev"
    release_commit: str = "unknown"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def secure_cookies(self) -> bool:
        return self.app_env.lower() not in {"development", "test"}


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
