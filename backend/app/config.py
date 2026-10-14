import os
import sys
from dotenv import load_dotenv

# Path to the .env file in the backend root
env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
load_dotenv(env_path)

class Settings:
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development").lower()
    MONGODB_URI: str = os.getenv("MONGODB_URI", "mongodb://localhost:27017/")
    DATABASE_NAME: str = os.getenv("DATABASE_NAME", "ayurverify")

    # Retrieve JWT secret without hardcoded production fallback
    _raw_jwt_secret: str = os.getenv("JWT_SECRET", "").strip()
    if not _raw_jwt_secret:
        if ENVIRONMENT == "production":
            raise RuntimeError("CRITICAL CONFIGURATION ERROR: JWT_SECRET environment variable is missing in production mode.")
        # Sensible, documented default for isolated local development only
        JWT_SECRET: str = "dev_only_ayurverify_local_secret_key_change_in_production_123456"
    else:
        JWT_SECRET: str = _raw_jwt_secret

    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "120"))

    # Allowed CORS origins
    _allowed_origins_raw: str = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000")
    ALLOWED_ORIGINS: list[str] = [origin.strip() for origin in _allowed_origins_raw.split(",") if origin.strip()]

    # Upload limits
    MAX_UPLOAD_SIZE_MB: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10"))
    MAX_UPLOAD_SIZE_BYTES: int = MAX_UPLOAD_SIZE_MB * 1024 * 1024

    # Model configuration
    YOLO_WEIGHTS_PATH: str = os.getenv("YOLO_WEIGHTS_PATH", "")

settings = Settings()
