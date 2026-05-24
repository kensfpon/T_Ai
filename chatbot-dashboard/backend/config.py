"""
Configuration Module
Development Comment: Centralized configuration management following pydantic-settings.
Loads from .env and provides type-safe defaults. Supports multiple environments (dev, prod, test).
"""

from pydantic_settings import BaseSettings
from typing import Optional, List
import os


class Settings(BaseSettings):
    """
    Application Settings
    - Database: PostgreSQL with async support (asyncpg)
    - Vector DB: ChromaDB for semantic search
    - File Upload: Configurable directory and size limits
    - AI Provider: Abstracted (Gemini or Ollama)
    """
    
    # Database
    database_url: str = "postgresql://user:password@localhost:5432/rag_chatbot"
    
    # API Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    debug: bool = False
    api_cors_origins: List[str] = ["*"]
    
    # AI Model Configuration
    gemini_api_key: Optional[str] = None
    ollama_url: str = "http://localhost:11434"
    ai_provider: str = "gemini"  # Options: gemini, ollama
    
    # Vector DB Configuration
    chroma_persist_directory: str = "./data/chroma_db"
    
    # File Upload Configuration
    upload_directory: str = "./uploads"
    max_file_size_mb: int = 1000
    allowed_extensions: List[str] = ["pdf", "txt", "docx", "xlsx", "jpg", "png", "jpeg", "bmp", "tiff", "tif", "webp", "gif"]
    
    # Data Source Types
    enabled_source_types: List[str] = [
        "pdf",
        "excel",
        "word",
        "image",
        "ocr",
        "sop",
        "maintenance_log",
        "plc_comment",
        "scada_alarm"
    ]

    # Tesseract path (optional, for legacy pytesseract fallback)
    tesseract_cmd: Optional[str] = None
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


# Global settings instance
settings = Settings()
