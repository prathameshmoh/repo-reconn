"""
Simple shared in-process TTL cache instances, used to respect GitHub's rate
limits and to avoid recomputing embeddings for repeated repo text.
"""
from cachetools import TTLCache

from app.core.config import get_settings

settings = get_settings()

# full-text GitHub search results, keyed by (domain, query) -> list[dict]
github_search_cache: TTLCache = TTLCache(maxsize=512, ttl=settings.GITHUB_CACHE_TTL_SECONDS)

# embeddings keyed by a hash of the input text -> np.ndarray
embedding_cache: TTLCache = TTLCache(maxsize=4096, ttl=settings.EMBEDDING_CACHE_TTL_SECONDS)

# README summaries keyed by "readme::{full_name}" hash -> cleaned excerpt string.
# READMEs change rarely, so this gets a much longer TTL than search/embedding caches.
readme_cache: TTLCache = TTLCache(maxsize=2048, ttl=settings.README_CACHE_TTL_SECONDS)

# LLM ("why this matches") explanations keyed by hash of (full_name, description,
# similarity bucket) -> (explanation_text, source). Avoids paying for a fresh
# Groq call every time the same repo surfaces for a similar query.
explanation_cache: TTLCache = TTLCache(maxsize=4096, ttl=settings.EXPLANATION_CACHE_TTL_SECONDS)
