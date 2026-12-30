from pydantic_settings import BaseSettings
from typing import List, Optional
import os


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "MIZANIFY"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "production"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Database
    DATABASE_URL: str = "sqlite:///./mizanify.db"

    # Security
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Password Hashing
    BCRYPT_ROUNDS: int = 12

    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:5173"]

    # Frontend production build (LAN-002 same-origin serving).
    # Empty = auto-detect <project>/frontend/dist relative to backend/.
    FRONTEND_DIST_DIR: str = ""

    # AI Provider selection
    AI_PROVIDER: str = "gemini"

    # AI (Gemini) - Optional
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-1.5-flash"

    # OpenAI (fallback, inactive)
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4o-mini"
    AI_ENABLED: bool = True

    # Logging
    LOG_LEVEL: str = "INFO"
    # LAN-003: writable log directory (empty = legacy backend/logs default).
    LOG_DIR: str = ""

    class Config:
        env_file = ".env"
        case_sensitive = True

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.SECRET_KEY:
            # Fallback only for dev; warn in production
            self.SECRET_KEY = os.urandom(32).hex()
        if len(self.SECRET_KEY) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters")


settings = Settings()