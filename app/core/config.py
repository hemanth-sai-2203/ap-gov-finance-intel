import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    PROJECT_NAME: str = "AP Government Finance Intelligence"
    
    DATABASE_URL: Optional[str] = None
    SUPABASE_URL: Optional[str] = None
    SUPABASE_KEY: Optional[str] = None
    ALLOW_SQLITE_FALLBACK: bool = False
    DATABASE_AUTO_CREATE: bool = False
    
    WEAVIATE_URL: Optional[str] = None
    WEAVIATE_API_KEY: Optional[str] = None
    WEAVIATE_INDEX_NAME: str = "GovIntelDocument"
    WEAVIATE_MINIMUM_VERSION: str = "1.29.0"
    
    EMBEDDING_MODEL_NAME: str = "BAAI/bge-base-en-v1.5"
    EMBEDDING_DIMENSION: int = 768
    HF_TOKEN: Optional[str] = None
    HUGGINGFACE_API_KEY: Optional[str] = None
    USE_LOCAL_EMBEDDER: bool = False
    ALLOW_LOCAL_EMBEDDER_FALLBACK: bool = False
    USE_LOCAL_RERANKER: bool = False
    
    GEMINI_API_KEY: Optional[str] = None
    GOOGLE_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-3.6-flash"
    LLM_PROVIDER: str = "gemini"

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8501,http://127.0.0.1:8501"
    ADMIN_API_KEY: Optional[str] = None
    MAX_REQUEST_BODY_BYTES: int = 2_000_000

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

settings = Settings()
