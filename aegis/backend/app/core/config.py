from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    PROJECT_NAME: str = "AI Based Malware Detection"
    ENVIRONMENT: str = "development"

    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    REDIS_URL: str = "redis://localhost:6379/0"
    CORS_ORIGINS: str = "http://localhost:3000"

    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE_MB: int = 100

    # Extensions the scan endpoint will accept (app/services/file_storage.py).
    # Kept intentionally narrow -- these are the container formats the
    # static-analysis pipeline actually knows how to parse (PE binaries,
    # common script/dropper vectors, archives, generic containers).
    ALLOWED_EXTENSIONS: str = "exe,dll,sys,scr,ocx,cpl,bin,msi,ps1,vbs,js,bat,jar,apk,zip,rar,7z,pdf,doc,docx,xls,xlsx"

    # Directory app/services/yara_engine.py compiles *.yar/*.yara rules from.
    YARA_RULES_DIR: str = "app/yara_rules"

    # ==== Email (app/services/email_service.py) ====
    # Leave SMTP_HOST unset for the zero-config dev experience (emails are
    # logged instead of sent). Set it to enable real delivery.
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USE_TLS: bool = True
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_ADDRESS: str = "AI Based Malware Detection <no-reply@ai-malware-detection.local>"

    # Used to build links inside emails (password reset, scan-complete).
    FRONTEND_URL: str = "http://localhost:3000"

    # ==== Rate limiting (app/core/rate_limit.py) ====
    RATE_LIMIT_DEFAULT: str = "120/minute"
    RATE_LIMIT_AUTH: str = "10/minute"
    RATE_LIMIT_UPLOAD: str = "20/minute"
    RATE_LIMIT_ENABLED: bool = True

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def allowed_extensions_list(self) -> set[str]:
        return {ext.strip().lower() for ext in self.ALLOWED_EXTENSIONS.split(",") if ext.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
