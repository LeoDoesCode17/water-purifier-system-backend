# app/core/config.py
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # generate with: openssl rand -hex 32
    secret_key: str
    jwt_algorithm: str 
    access_token_expire_minutes: int = 1
    refresh_token_expire_days: int = 7


settings = Settings()