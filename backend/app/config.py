from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "postgresql://flexshare:flexshare@localhost:5432/flexshare"
    session_cookie_name: str = "flexshare_session"
    csrf_cookie_name: str = "flexshare_csrf"
    session_ttl_hours: int = 24 * 14
    cors_origins: str = "http://localhost:3000"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
