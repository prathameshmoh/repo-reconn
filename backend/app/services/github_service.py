"""
Talks to the GitHub REST Search API. Handles:
  - domain -> topic qualifier mapping (used only as *soft* free-text steering,
    never as a hard `topic:` filter -- most repos don't set GitHub Topics,
    so requiring them was silently starving the candidate pool)
  - multi-query generation from natural language (see utils/keyword_extractor)
  - parallel async fetch of each query variation, each paginated
  - automatic broadening retry if the merged candidate pool is too small
  - deduplication of repositories across query variations
  - retry with exponential backoff on rate-limit/server errors (tenacity)
  - TTL caching of raw results to respect rate limits
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
from typing import Any, Dict, List

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.core.config import get_settings
from app.schemas.search import Domain
from app.utils.cache import github_search_cache
from app.utils.keyword_extractor import build_query_variations

logger = logging.getLogger("app.services.github")
settings = get_settings()

# Domain -> soft topic hints. These are folded into query variations as
# free-text words (not `topic:` qualifiers), per the requirement that we
# never hard-depend on GitHub Topics unless the user explicitly filters by
# one -- most quality repos simply don't set the Topics field.
DOMAIN_TOPIC_MAP: Dict[Domain, List[str]] = {
    Domain.AI: ["artificial-intelligence", "ai", "llm", "generative-ai"],
    Domain.MACHINE_LEARNING: ["machine-learning", "deep-learning", "ml", "neural-network"],
    Domain.WEB_DEVELOPMENT: ["web-development", "frontend", "backend", "fullstack"],
    Domain.MOBILE_DEVELOPMENT: ["mobile", "android", "ios", "react-native", "flutter"],
    Domain.CYBERSECURITY: ["security", "cybersecurity", "pentesting", "infosec"],
    Domain.DATA_ENGINEERING: ["data-engineering", "etl", "data-pipeline", "big-data"],
    Domain.DEVOPS_CLOUD: ["devops", "cloud", "kubernetes", "ci-cd", "infrastructure"],
    Domain.GAME_DEVELOPMENT: ["game-development", "gamedev", "game-engine"],
    Domain.BLOCKCHAIN: ["blockchain", "web3", "smart-contracts", "cryptocurrency"],
    Domain.EMBEDDED_IOT: ["embedded", "iot", "firmware", "microcontroller"],
}

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class GitHubRateLimitOrServerError(Exception):
    pass


class GitHubService:
    def __init__(self) -> None:
        self._headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "repo-recommender-app",
        }
        if settings.GITHUB_TOKEN:
            self._headers["Authorization"] = f"Bearer {settings.GITHUB_TOKEN}"

    def _cache_key(self, query_text: str, per_page: int, page: int) -> str:
        raw = f"{query_text.strip().lower()}::{per_page}::{page}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def build_query_variations(self, domain: Domain, description: str) -> List[str]:
        """
        Returns query strings of decreasing specificity, derived from
        intelligently extracted technical keywords rather than the raw
        first-N-words of the sentence. See utils/keyword_extractor for the
        extraction logic and rationale.
        """
        topics = DOMAIN_TOPIC_MAP.get(domain, [])
        readable_topics = [t.replace("-", " ") for t in topics]
        variations = build_query_variations(
            description, readable_topics, max_variations=settings.MAX_QUERY_VARIATIONS
        )
        logger.info("Generated %d query variation(s) for domain=%s: %s", len(variations), domain.value, variations)
        return variations

    @retry(
        retry=retry_if_exception_type(GitHubRateLimitOrServerError),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        stop=stop_after_attempt(4),
        reraise=True,
    )
    async def _search_page(self, client: httpx.AsyncClient, query: str, per_page: int, page: int) -> Dict[str, Any]:
        url = f"{settings.GITHUB_API_BASE}/search/repositories"
        params = {"q": query, "per_page": per_page, "page": page, "sort": "stars", "order": "desc"}
        resp = await client.get(url, headers=self._headers, params=params)

        if resp.status_code in RETRYABLE_STATUS_CODES:
            remaining = resp.headers.get("x-ratelimit-remaining")
            if resp.status_code == 429 or remaining == "0":
                logger.warning("GitHub rate limit hit (status=%s, remaining=%s) for query=%r", resp.status_code, remaining, query)
            else:
                logger.warning("GitHub API returned %s, will retry: %s", resp.status_code, resp.text[:200])
            raise GitHubRateLimitOrServerError(f"status={resp.status_code}")

        resp.raise_for_status()
        return resp.json()

    async def _fetch_query_paginated(
        self, client: httpx.AsyncClient, query: str, per_page: int, max_pages: int
    ) -> List[Dict[str, Any]]:
        """Fetches up to `max_pages` pages for a single query, using cache per page."""
        collected: List[Dict[str, Any]] = []
        for page in range(1, max_pages + 1):
            cache_key = self._cache_key(query, per_page, page)
            if cache_key in github_search_cache:
                items = github_search_cache[cache_key]
            else:
                try:
                    data = await self._search_page(client, query, per_page, page)
                    items = data.get("items", [])
                    github_search_cache[cache_key] = items
                except Exception as exc:  # noqa: BLE001
                    logger.warning("GitHub search failed for query=%r page=%d (%s). Stopping pagination for this query.", query, page, exc)
                    break

            collected.extend(items)
            if len(items) < per_page:
                break  # no more pages available
        return collected

    @staticmethod
    def _dedupe(repos: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        seen = set()
        deduped = []
        for repo in repos:
            full_name = repo.get("full_name")
            if not full_name or full_name in seen:
                continue
            seen.add(full_name)
            deduped.append(repo)
        return deduped

    async def search_repositories(self, domain: Domain, description: str) -> List[Dict[str, Any]]:
        """
        Returns a deduplicated candidate pool of raw repo dicts from GitHub's
        search API, built from multiple query variations fetched in parallel
        and paginated. Automatically broadens (adds/relies on later, looser
        variations) if the merged pool is too small. Never raises -- an
        unreachable/rate-limited GitHub degrades to an empty list.
        """
        per_page = min(settings.GITHUB_RESULTS_PER_PAGE, 100)
        max_pages = settings.GITHUB_MAX_PAGES_PER_QUERY
        variations = self.build_query_variations(domain, description)

        all_repos: List[Dict[str, Any]] = []
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Try variations progressively: fire the top (most specific) ones
            # in parallel first; only reach for the broadest fallback query if
            # we still don't have enough candidates.
            primary_variations = variations[:2]
            results = await asyncio.gather(
                *[self._fetch_query_paginated(client, q, per_page, max_pages) for q in primary_variations],
                return_exceptions=True,
            )
            for q, r in zip(primary_variations, results):
                if isinstance(r, Exception):
                    logger.warning("Query variation %r failed entirely: %s", q, r)
                    continue
                all_repos.extend(r)

            merged = self._dedupe(all_repos)
            logger.info("After %d primary quer(y/ies): %d unique candidates", len(primary_variations), len(merged))

            if len(merged) < settings.MIN_CANDIDATES_BEFORE_BROADENING and len(variations) > len(primary_variations):
                broadening_queries = variations[len(primary_variations):]
                logger.info(
                    "Candidate pool (%d) below threshold (%d); broadening with %d more quer(y/ies): %s",
                    len(merged), settings.MIN_CANDIDATES_BEFORE_BROADENING, len(broadening_queries), broadening_queries,
                )
                broaden_results = await asyncio.gather(
                    *[self._fetch_query_paginated(client, q, per_page, max_pages) for q in broadening_queries],
                    return_exceptions=True,
                )
                for q, r in zip(broadening_queries, broaden_results):
                    if isinstance(r, Exception):
                        logger.warning("Broadening query %r failed entirely: %s", q, r)
                        continue
                    all_repos.extend(r)
                merged = self._dedupe(all_repos)
                logger.info("After broadening: %d unique candidates", len(merged))

        if not merged:
            logger.warning(
                "GitHub search returned zero candidates for domain=%s description=%r across %d quer(y/ies). "
                "Likely GitHub unreachable/rate-limited, or an extremely narrow description.",
                domain.value, description, len(variations),
            )

        return merged


github_service = GitHubService()
