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
    # Supports MySQL with SQLite fallback for zero-dependency local runs & testing
    MYSQL_URL: str = os.getenv("DATABASE_URL", "mysql+pymysql://root:password@localhost:3306/jalsetu")
    SQLITE_URL: str = "sqlite:///./jalsetu.db"
    
    # If explicitly set or if MySQL connection is not configured, fallback to SQLite
    USE_SQLITE: bool = os.getenv("USE_SQLITE", "true").lower() in ("true", "1", "t")

    @property
    def DATABASE_URL(self) -> str:
        if self.USE_SQLITE:
            return self.SQLITE_URL
        return self.MYSQL_URL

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

    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
