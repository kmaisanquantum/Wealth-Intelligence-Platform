from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")
    app_env: str = "development"
    database_url: str = ""
    redis_url: str = ""
    oidc_issuer: str = ""
    oidc_audience: str = "kayem-api"
    oidc_jwks_url: str = ""
    metrics_token: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
