# app/core/config.py
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # generate with: openssl rand -hex 32
    secret_key: str
    jwt_algorithm: str
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    mqtt_host: str
    mqtt_username: str
    mqtt_password: str
    mqtt_port: int
    wp_reading_topic: str
    wp_session_topic: str
    database_url: str


settings = Settings()
