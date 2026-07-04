"""
Best-effort README fetching for use as a third semantic-similarity signal
alongside repo description and topics. This is explicitly optional: if
GitHub is slow, the repo has no README, or the fetch fails for any reason,
callers get an empty string back and the ranking pipeline simply weights
that signal at zero rather than failing.
"""
from __future__ import annotations

import hashlib
import logging
import re

import httpx

from app.core.config import get_settings
from app.utils.cache import readme_cache

logger = logging.getLogger("app.services.readme")
settings = get_settings()

_MARKDOWN_NOISE_RE = re.compile(r"[`*_#>\[\]\(\)!]|<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")


def _clean_markdown(raw: str) -> str:
    text = _MARKDOWN_NOISE_RE.sub(" ", raw)
    text = _WHITESPACE_RE.sub(" ", text).strip()
    return text


def _cache_key(full_name: str) -> str:
    return hashlib.sha256(f"readme::{full_name.lower()}".encode("utf-8")).hexdigest()


class ReadmeService:
    def __init__(self) -> None:
        self._headers = {
            "Accept": "application/vnd.github.raw+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "repo-recommender-app",
        }
        if settings.GITHUB_TOKEN:
            self._headers["Authorization"] = f"Bearer {settings.GITHUB_TOKEN}"

    async def fetch_summary(self, client: httpx.AsyncClient, full_name: str) -> str:
        """
        Returns a cleaned, truncated README excerpt for `full_name`, or an
        empty string if unavailable for any reason. Never raises.
        """
        if not settings.README_FETCH_ENABLED:
            return ""

        cache_key = _cache_key(full_name)
        if cache_key in readme_cache:
            return readme_cache[cache_key]

        summary = ""
        try:
            url = f"{settings.GITHUB_API_BASE}/repos/{full_name}/readme"
            resp = await client.get(url, headers=self._headers, timeout=6.0)
            if resp.status_code == 200:
                raw_text = resp.text
                cleaned = _clean_markdown(raw_text)
                summary = cleaned[: settings.README_SUMMARY_MAX_CHARS]
            elif resp.status_code == 404:
                logger.debug("No README found for %s", full_name)
            else:
                logger.debug("README fetch for %s returned status=%s", full_name, resp.status_code)
        except Exception as exc:  # noqa: BLE001
            logger.debug("README fetch failed for %s (%s); continuing without it.", full_name, exc)

        readme_cache[cache_key] = summary
        return summary


readme_service = ReadmeService()
