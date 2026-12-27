"""
Centralized application configuration using pydantic-settings.
Single source of truth for all secrets, feature flags, and operational settings.
"""
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_INSECURE_SECRET_VALUES = {
    "",
    "CHANGE-ME-IN-PRODUCTION",
    "generate_a_secure_random_key_here",
    "secret",
    "changeme",
    "dev-secret",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="ignore",
    )

    # Environment
    APP_ENV: str = "development"  # development | test | production
    APP_NAME: str = "SmartAttend"
    APP_VERSION: str = "1.0.0"
    APP_TIMEZONE: str = "Asia/Kolkata"
    LOG_LEVEL: str = "INFO"
    DEMO_MODE: bool = False

    # Database
    DATABASE_URL: str = ""
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "smartattend"
    POSTGRES_PORT: str = "5433"
    POSTGRES_HOST: str = "127.0.0.1"

    # JWT & Cookies
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_SECURE: bool = False  # Set true in production (HTTPS)
    COOKIE_SAMESITE: str = "lax"  # lax | strict | none
    COOKIE_DOMAIN: str = ""

    # Password reset tokens
    RESET_TOKEN_EXPIRATION_MINUTES: int = 15

    # CORS & URLs
    CORS_ORIGINS: str = "http://localhost:5173"
    FRONTEND_URL: str = "http://localhost:5173"

    # Rate Limiting & Proxy Trust
    REDIS_URL: str = ""
    TRUSTED_PROXIES: str = ""  # Comma-separated IPs/CIDRs allowed to set X-Forwarded-For

    # SMTP Email
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@smartattend.example.edu"
    SMTP_USE_TLS: bool = True

    # Face Recognition & Privacy
    FACE_RECOGNITION_THRESHOLD: float = 0.45
    FACE_UNCERTAIN_THRESHOLD: float = 0.35
    FACE_DUPLICATE_THRESHOLD: float = 0.60
    FACE_MIN_REG_FRAMES: int = 3
    FACE_MAX_UPLOAD_BYTES: int = 5 * 1024 * 1024  # 5 MB
    FACE_MAX_IMAGE_DIMENSION: int = 4096
    FACE_RETENTION_DAYS: int = 365
    BIOMETRIC_CONSENT_VERSION: str = "1.0"
    ALLOW_SELF_ENROLL_REREGISTER: bool = False

    # Attendance policy
    SHORTAGE_THRESHOLD_PERCENT: float = 75.0

    @field_validator("APP_ENV")
    @classmethod
    def validate_app_env(cls, v: str) -> str:
        val = v.strip().lower()
        if val not in {"development", "test", "production"}:
            raise ValueError("APP_ENV must be one of: development, test, production")
        return val

    @field_validator("COOKIE_SAMESITE")
    @classmethod
    def validate_samesite(cls, v: str) -> str:
        val = v.strip().lower()
        if val not in {"lax", "strict", "none"}:
            raise ValueError("COOKIE_SAMESITE must be one of: lax, strict, none")
        return val

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        if "*" in origins:
            raise ValueError("Wildcard '*' CORS origin is not permitted when credentials are enabled")
        return origins

    @property
    def trusted_proxies_list(self) -> List[str]:
        return [p.strip() for p in self.TRUSTED_PROXIES.split(",") if p.strip()]

    @property
    def database_url(self) -> str:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return (
            f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    def validate_startup_secrets(self) -> None:
        """Refuse to start if JWT_SECRET_KEY is missing, default, or under 32 chars."""
        secret = (self.JWT_SECRET_KEY or "").strip()
        if not secret or secret in _INSECURE_SECRET_VALUES or len(secret) < 32:
            raise RuntimeError(
                "Refusing to start: JWT_SECRET_KEY must be set to a random value of at least 32 characters "
                "and must not use a default/placeholder value."
            )
        if self.is_production and not self.COOKIE_SECURE:
            raise RuntimeError("Refusing to start in production with COOKIE_SECURE=false.")
        if self.COOKIE_SAMESITE == "none" and not self.COOKIE_SECURE:
            raise RuntimeError("COOKIE_SAMESITE=none requires COOKIE_SECURE=true.")


settings = Settings()
