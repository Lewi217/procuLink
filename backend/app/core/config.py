from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str = "ProcuLink"
    ENVIRONMENT: str = "development"  # development | production
    DATABASE_URL: str
    # "auto" → SSL for remote hosts, plain TCP for localhost. Or force "require" / "disable".
    DATABASE_SSL: str = "auto"
    SECRET_KEY: str
    REDIS_URL: str = "redis://redis:6379/0"

    # Auth
    ACCESS_TOKEN_EXPIRE_SECONDS: int = 3600
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    MAX_FAILED_LOGINS: int = 5
    ACCOUNT_LOCK_MINUTES: int = 15
    OTP_EXPIRE_MINUTES: int = 10

    # Shared secret for internal callers (USSD gateway, schedulers) — sent as X-Internal-Key
    INTERNAL_API_KEY: str = ""

    # Background pool-lock sweep interval (seconds); 0 disables it
    POOL_LOCK_SWEEP_SECONDS: int = 60

    # Azure OpenAI
    AZURE_OPENAI_API_KEY: str = ""
    AZURE_OPENAI_ENDPOINT: str = ""
    AZURE_OPENAI_CHAT_DEPLOYMENT: str = "gpt-4.1"
    AZURE_OPENAI_EMBEDDING_DEPLOYMENT: str = "text-embedding-3-large"
    AZURE_OPENAI_API_VERSION: str = "2024-12-01-preview"

    @property
    def is_development(self) -> bool:
        return self.ENVIRONMENT.lower() in ("development", "dev", "local", "test")

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
