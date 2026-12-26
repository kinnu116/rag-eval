import os
from pathlib import Path
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "RAGLens"
    API_V1_STR: str = "/api"
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    ENVIRONMENT: str = "development"
    FRONTEND_ORIGIN: str = "http://localhost:5173"
    
    # Database
    DATABASE_URL: str = "sqlite:///./raglens.db"
    
    # Storage and safety limits
    STORAGE_DIR: str = "./storage"
    MAX_UPLOAD_SIZE_MB: int = 50
    MAX_UNCOMPRESSED_SIZE_MB: int = 150
    MAX_FILE_COUNT: int = 1000
    
    # Secret Key (dummy default for dev)
    SECRET_KEY: str = "raglens-dev-secret-key-3.12"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

settings = Settings()

# Ensure storage directory exists
storage_path = Path(settings.STORAGE_DIR).resolve()
storage_path.mkdir(parents=True, exist_ok=True)
