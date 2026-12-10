from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    # Database configuration
    database_host: str
    database_port: int
    database_name: str
    database_user: str
    database_password: str

    # JWT configuration
    SECRET_KEY: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    refresh_token_expire_days: int = 7

    # Redis configuration
    login_rate_limit: int = 5
    login_rate_window_seconds: int = 60
    redis_url: str
    cache_ttl_seconds: int = 60
    
    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()