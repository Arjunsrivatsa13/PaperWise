from __future__ import annotations

import os
from pathlib import Path
from typing import List, Optional, Tuple

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "PAPERWISE"
    APP_ENV: str = "development"
    SECRET_KEY: str = "paperwise-dev-secret-change-in-production-min-32-chars"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174,https://paper-wise-seven.vercel.app"
    CORS_ORIGIN_REGEX: str = r"https://.*\.vercel\.app"

    DATABASE_URL: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'paperwise.db').as_posix()}"
    UPLOAD_DIR: str = str(BACKEND_DIR / "data" / "uploads")
    CHROMA_DIR: str = str(BACKEND_DIR / "data" / "chroma")
    MAX_UPLOAD_SIZE_MB: int = 50

    # LLM Provider Configuration
    LLM_PROVIDER: str = "gemini"  # gemini | openai | groq | ollama
    LLM_MODEL: str = "gemini-3-flash-preview"
    LLM_FALLBACK_MODELS: str = "gemini-3.1-flash-lite,gemini-3.1-flash-lite-preview"
    LLM_TEMPERATURE: float = 0.2
    LLM_MAX_TOKENS: int = 8192
    LLM_TIMEOUT_SECONDS: int = 90
    LLM_MAX_RETRIES: int = 3

    GEMINI_API_KEY: str = ""
    GOOGLE_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    GROQ_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    OLLAMA_BASE_URL: str = "http://localhost:11434"

    # Embeddings & RAG
    EMBEDDING_PROVIDER: str = "sentence_transformers"  # sentence_transformers | gemini | openai
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    CHUNK_SIZE_TOKENS: int = 450
    CHUNK_OVERLAP_TOKENS: int = 75
    RAG_TOP_K: int = 8
    RAG_MAX_CONTEXT_TOKENS: int = 10000

    # Rate Limiting
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 120
    LLM_RATE_LIMIT_PER_MINUTE: int = 30

    @model_validator(mode="after")
    def _configure_render_safe_embeddings(self) -> "Settings":
        # Render free-tier containers have 512 MB RAM; loading PyTorch + sentence-transformers
        # during PDF indexing causes an OOM crash. Use Gemini embeddings automatically on Render
        # unless EMBEDDING_PROVIDER was explicitly configured.
        if (
            os.getenv("RENDER", "").lower() == "true"
            and "EMBEDDING_PROVIDER" not in os.environ
            and self.EMBEDDING_PROVIDER == "sentence_transformers"
            and self.effective_gemini_api_key
        ):
            self.EMBEDDING_PROVIDER = "gemini"
            if "EMBEDDING_MODEL" not in os.environ:
                self.EMBEDDING_MODEL = "gemini-embedding-001"
        return self

    @property
    def effective_gemini_api_key(self) -> str:
        return (self.GEMINI_API_KEY or self.GOOGLE_API_KEY or "").strip()

    @property
    def fallback_model_list(self) -> List[str]:
        if self.LLM_PROVIDER.lower().strip() != "gemini":
            return []
        primary = self.LLM_MODEL.strip()
        return [m.strip() for m in self.LLM_FALLBACK_MODELS.split(",") if m.strip() and m.strip() != primary]

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip().rstrip("/") for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    def ensure_directories(self) -> None:
        Path(self.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
        Path(self.CHROMA_DIR).mkdir(parents=True, exist_ok=True)
        if self.DATABASE_URL.startswith("sqlite:///"):
            db_path = Path(self.DATABASE_URL.replace("sqlite:///", "", 1))
            if not db_path.is_absolute():
                db_path = BACKEND_DIR / db_path
            db_path.parent.mkdir(parents=True, exist_ok=True)


_ENV_FILES = (PROJECT_ROOT / ".env", BACKEND_DIR / ".env")
_cached_settings: Optional[Settings] = None
_cached_mtimes: Optional[Tuple[Optional[float], Optional[float]]] = None


def _current_env_mtimes() -> Tuple[Optional[float], Optional[float]]:
    return tuple(p.stat().st_mtime if p.exists() else None for p in _ENV_FILES)  # type: ignore[return-value]


def get_settings() -> Settings:
    global _cached_settings, _cached_mtimes
    mtimes = _current_env_mtimes()
    if _cached_settings is None or mtimes != _cached_mtimes:
        settings = Settings()
        settings.ensure_directories()
        _cached_settings = settings
        _cached_mtimes = mtimes
    return _cached_settings
