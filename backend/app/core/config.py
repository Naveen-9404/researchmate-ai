from pathlib import Path
import secrets
from typing import Any, Optional, Union
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BASE_DIR / ".env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "ResearchMate AI"
    APP_ENV: str = "development"
    API_V1_PREFIX: str = "/api/v1"
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@127.0.0.1:5432/researchmate"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, v: Any) -> Any:
        if isinstance(v, str):
            u = v.strip()
            # Render PostgreSQL connection strings typically start with postgres:// or postgresql://
            # asyncpg requires the scheme to be postgresql+asyncpg://
            if u.startswith("postgres://"):
                u = "postgresql+asyncpg://" + u[len("postgres://") :]
            elif u.startswith("postgresql://") and not u.startswith("postgresql+asyncpg://"):
                u = "postgresql+asyncpg://" + u[len("postgresql://") :]
            # asyncpg expects 'ssl=' rather than 'sslmode=' in query parameters
            if "sslmode=require" in u:
                u = u.replace("sslmode=require", "ssl=require")
            elif "sslmode=prefer" in u:
                u = u.replace("sslmode=prefer", "ssl=prefer")
            elif "sslmode=disable" in u:
                u = u.replace("sslmode=disable", "ssl=disable")
            return u
        return v

    # JWT Authentication
    JWT_SECRET_KEY: Optional[str] = None
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # CORS
    CORS_ORIGINS: Union[list[str], str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # Uploads
    MAX_UPLOAD_SIZE_BYTES: int = 25 * 1024 * 1024  # 25 MB default
    UPLOAD_DIR: str = "uploads"

    # Rate Limiting & Presentation Hardening
    RATE_LIMIT_ENABLED: bool = True
    PRESENTATION_MODE: bool = False
    RATE_LIMIT_STRATEGY: str = "auto"
    RATE_LIMIT_DEFAULT: str = "120/minute"
    RATE_LIMIT_AUTH: str = "20/minute"
    RATE_LIMIT_UPLOAD: str = "15/minute"
    RATE_LIMIT_RAG: str = "30/minute"

    # Database Connection Pool (scaled for 50-60 concurrent users)
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 40
    DB_POOL_TIMEOUT: float = 30.0
    DB_POOL_RECYCLE: int = 1800

    # HTTP & Outbound LLM Concurrency
    LLM_MAX_CONCURRENCY: int = 5
    HTTPX_MAX_KEEPALIVE_CONNECTIONS: int = 20
    HTTPX_MAX_CONNECTIONS: int = 50

    # LLM Settings
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    OPENAI_CHAT_MODEL: str = "gemini-3.5-flash"
    OPENAI_EMBEDDING_MODEL: str = "gemini-embedding-001"
    OPENAI_EMBEDDING_DIMENSIONS: int = 1536

    @property
    def cors_origins_list(self) -> list[str]:
        default_origins = [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
        origins = []
        if isinstance(self.CORS_ORIGINS, list):
            origins = [str(origin).strip().strip("'\"") for origin in self.CORS_ORIGINS if str(origin).strip()]
        elif isinstance(self.CORS_ORIGINS, str):
            raw = self.CORS_ORIGINS.strip()
            if raw.startswith("[") and raw.endswith("]"):
                try:
                    import json
                    parsed = json.loads(raw)
                    if isinstance(parsed, list):
                        origins = [str(o).strip().strip("'\"") for o in parsed if str(o).strip()]
                except Exception:
                    pass
            if not origins and raw:
                origins = [origin.strip().strip("'\"") for origin in raw.split(",") if origin.strip()]

        if not origins:
            return default_origins

        return origins

    @property
    def upload_path(self) -> Path:
        p = Path(self.UPLOAD_DIR)
        if not p.is_absolute():
            p = BASE_DIR / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @model_validator(mode="after")
    def validate_security(self) -> "Settings":
        env = (self.APP_ENV or "development").strip().lower()
        # In production/staging, disallow default dev secret or missing secret
        if env in ("production", "prod", "staging"):
            if (
                not self.JWT_SECRET_KEY
                or not self.JWT_SECRET_KEY.strip()
                or self.JWT_SECRET_KEY == "dev-secret-key-change-in-production-32chars"
                or len(self.JWT_SECRET_KEY.strip()) < 32
            ):
                raise ValueError(
                    "JWT_SECRET_KEY must be explicitly set to a strong secret of at least 32 characters in production or staging environments."
                )
        elif not self.JWT_SECRET_KEY or not self.JWT_SECRET_KEY.strip():
            # Dev or test mode: generate a safe per-process fallback
            self.JWT_SECRET_KEY = secrets.token_urlsafe(32)
        return self


settings = Settings()
