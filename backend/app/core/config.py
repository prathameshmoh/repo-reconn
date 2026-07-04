"""
Application configuration loaded from environment variables / .env file.
"""
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "GitHub Repo Recommender"
    ENV: str = "development"

    # --- GitHub ---
    GITHUB_TOKEN: str | None = None
    GITHUB_API_BASE: str = "https://api.github.com"

    # --- Database (cache / analytics layer only, app must survive it being down) ---
    DATABASE_URL: str | None = None  # e.g. postgresql+asyncpg://user:pass@localhost:5432/repos

    # --- Groq (optional; falls back to templated explanations if unset) ---
    GROQ_API_KEY: str | None = None
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    GROQ_API_BASE: str = "https://api.groq.com/openai/v1/chat/completions"

    # --- Embeddings ---
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"

    # --- CORS ---
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # --- Caching / behavior tuning ---
    GITHUB_CACHE_TTL_SECONDS: int = 300
    EMBEDDING_CACHE_TTL_SECONDS: int = 3600
    README_CACHE_TTL_SECONDS: int = 86400
    EXPLANATION_CACHE_TTL_SECONDS: int = 86400
    GITHUB_CANDIDATES_PER_SEARCH: int = 40
    MAX_RESULTS_RETURNED: int = 25

    # --- Retrieval strategy (multi-query, pagination, broadening retries) ---
    GITHUB_RESULTS_PER_PAGE: int = 50
    GITHUB_MAX_PAGES_PER_QUERY: int = 2
    MAX_QUERY_VARIATIONS: int = 3
    MIN_CANDIDATES_BEFORE_BROADENING: int = 8
    MIN_ACCEPTABLE_CANDIDATES: int = 1
    LOW_CONFIDENCE_SIMILARITY_THRESHOLD: float = 0.45

    # --- README fetching (best-effort signal for weighted similarity) ---
    README_FETCH_ENABLED: bool = True
    README_FETCH_MAX_CONCURRENCY: int = 8
    README_SUMMARY_MAX_CHARS: int = 600

    # --- Weighted semantic similarity components (should sum to ~1.0) ---
    SIMILARITY_WEIGHT_DESCRIPTION: float = 0.5
    SIMILARITY_WEIGHT_TOPICS: float = 0.2
    SIMILARITY_WEIGHT_README: float = 0.3

    # --- Final composite ranking weights (should sum to ~1.0) ---
    RANK_WEIGHT_SIMILARITY: float = 0.35
    RANK_WEIGHT_STARS: float = 0.15
    RANK_WEIGHT_HEALTH: float = 0.20
    RANK_WEIGHT_RECENCY: float = 0.10
    RANK_WEIGHT_ISSUES: float = 0.05
    RANK_WEIGHT_DOCS: float = 0.05
    RANK_WEIGHT_LICENSE: float = 0.05
    RANK_WEIGHT_LANGUAGE_MATCH: float = 0.05

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
