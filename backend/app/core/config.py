import os
from typing import List
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "JalSetu (जलसेतु)"
    PROJECT_DESCRIPTION: str = "Smart Water Governance & PAI Theme 4 Tracking Platform for Karasangal Gram Panchayat"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Secret Key for JWT
    SECRET_KEY: str = os.getenv("SECRET_KEY", "jalsetu-super-secret-jwt-key-karasangal-2024-panchayat-advancement")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 1 day
    
    # Database Configuration
    # Supports MySQL/PostgreSQL via DATABASE_URL with SQLite fallback.
    # On Vercel serverless environments, /var/task is read-only, so SQLite uses /tmp/jalsetu.db.
    MYSQL_URL: str = os.getenv("DATABASE_URL", "mysql+pymysql://root:password@localhost:3306/jalsetu")
    SQLITE_URL: str = (
        "sqlite:////tmp/jalsetu.db"
        if os.getenv("VERCEL")
        else "sqlite:///./jalsetu.db"
    )

    # Default to SQLite unless DATABASE_URL is explicitly configured or USE_SQLITE=false
    USE_SQLITE: bool = (
        os.getenv("USE_SQLITE", "false" if os.getenv("DATABASE_URL") else "true").lower()
        in ("true", "1", "t")
    )

    @property
    def DATABASE_URL(self) -> str:
        if self.USE_SQLITE:
            return self.SQLITE_URL
        url = self.MYSQL_URL
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        return url

    # CORS origins
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "*"
    ]

    # Pilot Village Metadata
    PILOT_GP_NAME: str = "Karasangal Gram Panchayat"
    PILOT_BLOCK: str = "Kundrathur"
    PILOT_DISTRICT: str = "Kancheepuram"
    PILOT_STATE: str = "Tamil Nadu"
    PILOT_LATITUDE: float = 12.9157
    PILOT_LONGITUDE: float = 80.0463
    PILOT_PINCODE: str = "601301"

    # Server-Side AI Assistant Configuration (NEVER use VITE_ / NEXT_PUBLIC_ / REACT_APP_ prefixes)
    AI_PROVIDER: str = os.getenv("AI_PROVIDER", "anthropic")
    AI_API_KEY: str = os.getenv("AI_API_KEY", "")
    AI_MODEL: str = os.getenv("AI_MODEL", "claude-3-5-sonnet-latest")
    AI_REQUEST_TIMEOUT_SECONDS: float = float(os.getenv("AI_REQUEST_TIMEOUT_SECONDS", "20.0"))
    AI_MAX_TOKENS: int = int(os.getenv("AI_MAX_TOKENS", "1024"))
    AI_MAX_INPUT_CHARS: int = int(os.getenv("AI_MAX_INPUT_CHARS", "2000"))
    AI_RATE_LIMIT_PER_MINUTE: int = int(os.getenv("AI_RATE_LIMIT_PER_MINUTE", "20"))

    # Phase M2: Roll-Up Fair Comparison & Scheduled Summary Config
    STALE_GP_THRESHOLD_DAYS: int = int(os.getenv("STALE_GP_THRESHOLD_DAYS", "30"))
    MANDATORY_INDICATOR_CODES: List[str] = ["IND_02", "IND_05", "IND_07"]
    ROLLUP_REFRESH_INTERVAL_SECONDS: int = int(os.getenv("ROLLUP_REFRESH_INTERVAL_SECONDS", "900"))

    # Phase M3: Onboarding, OTP Stub & Bulk Import Config
    OTP_PROVIDER: str = os.getenv("OTP_PROVIDER", "stub")
    OTP_EXPIRY_MINUTES: int = int(os.getenv("OTP_EXPIRY_MINUTES", "10"))
    MAX_IMPORT_FILE_SIZE_BYTES: int = int(os.getenv("MAX_IMPORT_FILE_SIZE_BYTES", str(5 * 1024 * 1024)))
    MAX_IMPORT_ROWS: int = int(os.getenv("MAX_IMPORT_ROWS", "5000"))
    PRIVACY_NOTICE_VERSION: str = "DPDP-2023-M3-v1"

    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
