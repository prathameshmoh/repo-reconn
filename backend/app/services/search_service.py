"""
Orchestrates the full search pipeline:
  fetch candidates from GitHub (multi-query, paginated, deduped) -> fetch
  README excerpts (bounded concurrency) -> weighted semantic similarity ->
  compute health -> compute composite ranking score -> generate explanations
  (cached) -> filter -> sort -> truncate -> always return something useful.

This is the only service that routers should call directly for search.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import logging
from typing import Any, Dict, List

import httpx

from app.core.config import get_settings
from app.core.database import get_session
from app.models.repository import SearchQueryLog
from app.schemas.search import (
    Domain,
    RepositoryCard,
    SearchFilters,
    SearchResponse,
    SortOption,
)
from app.services.embedding_service import embedding_service
from app.services.github_service import github_service
from app.services.groq_service import generate_explanation
from app.services.health_service import compute_health
from app.services.ranking_service import compute_composite_score
from app.services.readme_service import readme_service

logger = logging.getLogger("app.services.search")
settings = get_settings()

LANGUAGE_COLORS = {
    "Python": "#3572A5",
    "TypeScript": "#3178c6",
    "JavaScript": "#f1e05a",
    "Go": "#00ADD8",
    "Rust": "#dea584",
    "Java": "#b07219",
    "C++": "#f34b7d",
    "C": "#555555",
    "C#": "#178600",
    "Ruby": "#701516",
    "PHP": "#4F5D95",
    "Swift": "#F05138",
    "Kotlin": "#A97BFF",
    "Dart": "#00B4AB",
    "Shell": "#89e051",
    "HTML": "#e34c26",
    "CSS": "#563d7c",
    "Solidity": "#AA6746",
    "Jupyter Notebook": "#DA5B0B",
}
DEFAULT_LANGUAGE_COLOR = "#8b949e"

SUGGESTION_MORE_DETAIL = "Try describing your project in more detail (e.g. the problem it solves, key features, or tech stack)."
SUGGESTION_DIFFERENT_DOMAIN = "Try a different or broader project domain tab."
SUGGESTION_LOOSEN_FILTERS = "Try loosening your filters (star range, license, or last-updated window)."


def _parse_dt(raw: str | None) -> dt.datetime | None:
    if not raw:
        return None
    try:
        return dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None


async def _fetch_readmes(raw_repos: List[Dict[str, Any]]) -> List[str]:
    """
    Fetches README excerpts for all candidates with bounded concurrency, so a
    large candidate pool (100-200 repos) doesn't fire 200 simultaneous
    requests at GitHub. Fully best-effort: any failure just yields "" for
    that repo (see readme_service), never raises.
    """
    if not settings.README_FETCH_ENABLED or not raw_repos:
        return ["" for _ in raw_repos]

    semaphore = asyncio.Semaphore(settings.README_FETCH_MAX_CONCURRENCY)

    async def _bounded_fetch(client: httpx.AsyncClient, full_name: str) -> str:
        async with semaphore:
            return await readme_service.fetch_summary(client, full_name)

    async with httpx.AsyncClient(timeout=8.0) as client:
        tasks = [_bounded_fetch(client, r.get("full_name", "")) for r in raw_repos]
        return await asyncio.gather(*tasks, return_exceptions=False)


def _to_card(
    repo: Dict[str, Any],
    similarity: float,
    composite_score: float,
    explanation: str,
    explanation_source: str,
) -> RepositoryCard:
    license_info = repo.get("license") or {}
    license_name = license_info.get("name") if isinstance(license_info, dict) else None
    language = repo.get("language")
    owner_login = (repo.get("owner") or {}).get("login", "")

    return RepositoryCard(
        full_name=repo.get("full_name", ""),
        owner=owner_login,
        name=repo.get("name", ""),
        description=repo.get("description"),
        html_url=repo.get("html_url", ""),
        language=language,
        language_color=LANGUAGE_COLORS.get(language, DEFAULT_LANGUAGE_COLOR) if language else None,
        topics=repo.get("topics") or [],
        stars=repo.get("stargazers_count") or 0,
        forks=repo.get("forks_count") or 0,
        open_issues=repo.get("open_issues_count") or 0,
        license_name=license_name,
        archived=bool(repo.get("archived", False)),
        pushed_at=_parse_dt(repo.get("pushed_at")),
        updated_at=_parse_dt(repo.get("updated_at")),
        similarity_score=round(similarity, 3),
        composite_score=round(composite_score, 3),
        health=compute_health(repo),
        explanation=explanation,
        explanation_source=explanation_source,
        is_fork=bool(repo.get("fork", False)),
    )


def _apply_filters(cards: List[RepositoryCard], filters: SearchFilters) -> List[RepositoryCard]:
    result = cards

    if filters.language:
        wanted = filters.language.lower()
        result = [c for c in result if (c.language or "").lower() == wanted]

    if filters.min_stars is not None:
        result = [c for c in result if c.stars >= filters.min_stars]

    if filters.max_stars is not None:
        result = [c for c in result if c.stars <= filters.max_stars]

    if filters.license:
        wanted_license = filters.license.lower()
        result = [c for c in result if (c.license_name or "").lower() == wanted_license]

    if filters.updated_within_days is not None:
        cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=filters.updated_within_days)
        result = [c for c in result if c.pushed_at and c.pushed_at >= cutoff]

    return result


def _sort_cards(cards: List[RepositoryCard], sort_by: SortOption) -> List[RepositoryCard]:
    if sort_by == SortOption.STARS:
        return sorted(cards, key=lambda c: c.stars, reverse=True)
    if sort_by == SortOption.RECENTLY_UPDATED:
        return sorted(cards, key=lambda c: c.pushed_at or dt.datetime.min.replace(tzinfo=dt.timezone.utc), reverse=True)
    if sort_by == SortOption.HEALTH:
        return sorted(cards, key=lambda c: c.health.total, reverse=True)
    # default: relevance -- now the blended composite score, not raw similarity alone.
    return sorted(cards, key=lambda c: c.composite_score, reverse=True)


async def _log_search(domain: Domain, description: str, result_count: int, used_groq: bool) -> None:
    """Best-effort analytics log; failures are swallowed so search never breaks."""
    try:
        async with get_session() as session:
            if session is None:
                return
            session.add(
                SearchQueryLog(
                    domain=domain.value,
                    query_text=description,
                    result_count=result_count,
                    used_groq=used_groq,
                )
            )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to log search analytics: %s", exc)


def _empty_response(domain: Domain, description: str, filters: SearchFilters, warnings: List[str]) -> SearchResponse:
    return SearchResponse(
        domain=domain,
        query=description,
        total_candidates=0,
        returned=0,
        results=[],
        filters_applied=filters,
        warnings=warnings,
        is_low_confidence=True,
        message="We couldn't reach GitHub or find any candidates for this search.",
        suggestions=[SUGGESTION_MORE_DETAIL, SUGGESTION_DIFFERENT_DOMAIN],
    )


async def run_search(domain: Domain, description: str, filters: SearchFilters) -> SearchResponse:
    warnings: List[str] = []

    raw_repos = await github_service.search_repositories(domain, description)
    logger.info("search_service: domain=%s candidates=%d description=%r", domain.value, len(raw_repos), description)

    if not raw_repos:
        warnings.append("GitHub search returned no candidates (rate-limited, unreachable, or an extremely narrow description).")
        await _log_search(domain, description, 0, used_groq=False)
        return _empty_response(domain, description, filters, warnings)

    # Fetch README excerpts (best-effort, bounded concurrency) to feed the
    # weighted similarity signal.
    readme_summaries = await _fetch_readmes(raw_repos)

    weighted_fields = [
        embedding_service.repo_to_weighted_fields(repo, readme)
        for repo, readme in zip(raw_repos, readme_summaries)
    ]

    try:
        similarities = embedding_service.rank_by_weighted_similarity(description, weighted_fields)
        logger.info(
            "search_service: similarity range for %d candidates -> min=%.3f max=%.3f avg=%.3f",
            len(similarities), min(similarities), max(similarities), sum(similarities) / len(similarities),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Weighted embedding ranking failed (%s); falling back to neutral similarity.", exc)
        warnings.append("Semantic ranking temporarily unavailable; showing unranked results.")
        similarities = [0.5] * len(raw_repos)

    health_scores = [compute_health(repo) for repo in raw_repos]
    composite_scores = [
        compute_composite_score(repo, sim, health, preferred_language=filters.language)
        for repo, sim, health in zip(raw_repos, similarities, health_scores)
    ]

    # Generate explanations concurrently (cached per repo+description+similarity-bucket).
    explanation_tasks = [
        generate_explanation(repo, description, sim) for repo, sim in zip(raw_repos, similarities)
    ]
    explanations = await asyncio.gather(*explanation_tasks, return_exceptions=False)

    used_groq = any(source == "groq" for _, source in explanations)
    if settings.GROQ_API_KEY and not used_groq:
        warnings.append("Groq API unavailable; used template-based explanations instead.")

    cards = [
        _to_card(repo, sim, comp, text, source)
        for repo, sim, comp, (text, source) in zip(raw_repos, similarities, composite_scores, explanations)
    ]

    filtered = _apply_filters(cards, filters)
    sorted_cards = _sort_cards(filtered, filters.sort_by)
    truncated = sorted_cards[: settings.MAX_RESULTS_RETURNED]

    await _log_search(domain, description, len(truncated), used_groq)

    # UX: never present a dead-end "no matches" page if we have *something* --
    # instead, label low-confidence results honestly and suggest a next step.
    is_low_confidence = False
    message = None
    suggestions: List[str] = []

    if not truncated:
        is_low_confidence = True
        message = "No repositories matched your filters."
        suggestions = [SUGGESTION_LOOSEN_FILTERS, SUGGESTION_MORE_DETAIL]
        logger.info("search_service: filters eliminated all %d ranked candidates for description=%r", len(sorted_cards), description)
    else:
        top_similarity = truncated[0].similarity_score
        if top_similarity < settings.LOW_CONFIDENCE_SIMILARITY_THRESHOLD:
            is_low_confidence = True
            message = "Showing the closest repositories we found."
            suggestions = [SUGGESTION_MORE_DETAIL, SUGGESTION_DIFFERENT_DOMAIN]
            logger.info(
                "search_service: low-confidence result set (top similarity=%.3f < threshold=%.3f) for description=%r",
                top_similarity, settings.LOW_CONFIDENCE_SIMILARITY_THRESHOLD, description,
            )

    return SearchResponse(
        domain=domain,
        query=description,
        total_candidates=len(raw_repos),
        returned=len(truncated),
        results=truncated,
        filters_applied=filters,
        warnings=warnings,
        is_low_confidence=is_low_confidence,
        message=message,
        suggestions=suggestions,
    )
