from typing import List, Union
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "ERP Platform"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = Field(default="development", validation_alias="APP_ENV")
    DEBUG: bool = True

    HOST: str = "0.0.0.0"
    PORT: int = 8000

    DATABASE_URL: str = "postgresql://erp_user:erp_password@localhost:5432/erp_db"

    SECRET_KEY: str = "CHANGE_THIS_TO_A_LONG_RANDOM_SECRET_KEY_FOR_DEVELOPMENT"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    ADMIN_EMAIL: str = "admin@example.com"
    ADMIN_PASSWORD: str = "CHANGE_THIS_PASSWORD"

    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_URL: str = ""

    MAIL_HOST: str = "localhost"
    MAIL_PORT: int = 1025

    OPENAI_API_KEY: str = ""

    # --- PESAGE Licensing Platform R2 (client-side integration, see LICENSING_SETUP_GUIDE.md) ---
    # Licensing cannot be disabled when APP_ENV=production (enforced in app/licensing/licensing_config.py).
    LICENSING_ENABLED: bool = True
    # Base URL of the Licensing Authority (without /v1). HTTPS required; http:// only for localhost/127.0.0.1.
    LICENSING_API_URL: str = "http://127.0.0.1:8100"
    # Directory of pinned PUBLIC keys (<kid>_public.pem). Relative paths are resolved from apps/backend.
    LICENSING_TRUSTED_KEYS_DIR: str = "app/licensing/trusted_keys"
    # Company identity the signed tokens must carry (company_code and/or ICE). At least one is required.
    LICENSING_COMPANY_CODE: str = ""
    LICENSING_ICE_TAX_ID: str = ""
    # Disk anchor of the installation identity (persistent volume in Docker: /app/data is apps/backend/data).
    LICENSING_INSTALLATION_ID_FILE: str = "data/installation.id"
    LICENSING_VALIDATION_INTERVAL_HOURS: int = 24
    LICENSING_RETRY_INTERVAL_MINUTES: int = 60
    LICENSING_HTTP_TIMEOUT_SECONDS: float = 15.0
    # Optional text shown on the activation page (e.g. "support@pesage2000.ma — 05 22 00 00 00").
    LICENSING_SUPPORT_CONTACT: str = ""

    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:8000",
        "http://localhost:8001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "http://127.0.0.1:8000",
        "http://127.0.0.1:8001",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            trimmed = v.strip()
            if not trimmed:
                return []
            import json
            if trimmed.startswith("[") and trimmed.endswith("]"):
                try:
                    parsed = json.loads(trimmed)
                    if isinstance(parsed, list):
                        return [str(i).rstrip("/").strip() for i in parsed if str(i).strip()]
                except Exception:
                    pass
            return [i.rstrip("/").strip() for i in trimmed.split(",") if i.strip()]
        elif isinstance(v, list):
            return [str(i).rstrip("/").strip() for i in v if str(i).strip()]
        return v

    @field_validator("REDIS_URL", mode="before")
    @classmethod
    def assemble_redis_url(cls, v: str, info) -> str:
        if v and v.strip():
            return v
        host = info.data.get("REDIS_HOST", "localhost")
        port = info.data.get("REDIS_PORT", 6379)
        return f"redis://{host}:{port}/0"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()