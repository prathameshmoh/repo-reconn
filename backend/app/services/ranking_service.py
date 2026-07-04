"""
Computes the final composite ranking score for a candidate repository.

Previously, "relevance" sort was just raw semantic similarity, and other
signals (stars, health, recency, etc.) were only usable as separate,
mutually-exclusive sort modes -- so picking "relevance" ignored a repo's
health entirely, and picking "stars" ignored semantic fit entirely. This
blends all signals into one configurable composite score, while still
preserving the single-signal sort options for users who want them.

All weights are environment-configurable (see core/config.py) so operators
can tune the balance (e.g. weight health higher for a "production-ready
only" deployment) without code changes.
"""
from __future__ import annotations

import datetime as dt
import math
from typing import Any, Dict

from app.core.config import get_settings
from app.schemas.search import HealthBreakdown

settings = get_settings()


def _normalized_stars(stars: int) -> float:
    """Log-scaled stars, normalized to roughly [0, 1] against a generous ceiling."""
    return min(math.log10(max(stars, 0) + 1) / 5.3, 1.0)


def _normalized_recency(pushed_at: dt.datetime | None) -> float:
    if pushed_at is None:
        return 0.0
    now = dt.datetime.now(dt.timezone.utc)
    if pushed_at.tzinfo is None:
        pushed_at = pushed_at.replace(tzinfo=dt.timezone.utc)
    days_since_push = max((now - pushed_at).days, 0)
    if days_since_push <= 30:
        return 1.0
    if days_since_push >= 730:
        return 0.0
    return 1 - ((days_since_push - 30) / (730 - 30))


def _normalized_issue_activity(open_issues: int, stars: int) -> float:
    """Healthy issue-to-star ratio scores higher (well-maintained, not abandoned-with-a-backlog)."""
    if stars <= 0:
        return 0.5
    ratio = open_issues / stars
    if ratio <= 0.02:
        return 1.0
    if ratio >= 0.25:
        return 0.0
    return 1 - ((ratio - 0.02) / (0.25 - 0.02))


def _normalized_docs(description: str | None, topics: list) -> float:
    has_description = bool(description and len(description.strip()) > 10)
    has_topics = bool(topics)
    if has_description and has_topics:
        return 1.0
    if has_description or has_topics:
        return 0.5
    return 0.0


def _normalized_license(license_name: str | None) -> float:
    return 1.0 if license_name else 0.0


def _normalized_language_match(repo_language: str | None, preferred_language: str | None) -> float:
    """1.0 if the repo's language matches the user's language filter (or no filter is set -> neutral)."""
    if not preferred_language:
        return 0.5  # neutral, no preference expressed
    if not repo_language:
        return 0.0
    return 1.0 if repo_language.lower() == preferred_language.lower() else 0.0


def compute_composite_score(
    repo: Dict[str, Any],
    similarity: float,
    health: HealthBreakdown,
    preferred_language: str | None = None,
) -> float:
    """
    Returns a single 0-1 composite relevance score blending semantic
    similarity with GitHub signals and computed health, using configurable
    weights from Settings. This is what "Best match" sort now orders by.
    """
    pushed_at_raw = repo.get("pushed_at")
    pushed_at = None
    if pushed_at_raw:
        try:
            pushed_at = dt.datetime.fromisoformat(pushed_at_raw.replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            pushed_at = None

    stars = repo.get("stargazers_count") or 0
    open_issues = repo.get("open_issues_count") or 0
    description = repo.get("description")
    topics = repo.get("topics") or []
    license_info = repo.get("license") or {}
    license_name = license_info.get("name") if isinstance(license_info, dict) else None
    language = repo.get("language")

    components = {
        "similarity": (similarity, settings.RANK_WEIGHT_SIMILARITY),
        "stars": (_normalized_stars(stars), settings.RANK_WEIGHT_STARS),
        "health": (health.total / 100.0, settings.RANK_WEIGHT_HEALTH),
        "recency": (_normalized_recency(pushed_at), settings.RANK_WEIGHT_RECENCY),
        "issues": (_normalized_issue_activity(open_issues, stars), settings.RANK_WEIGHT_ISSUES),
        "docs": (_normalized_docs(description, topics), settings.RANK_WEIGHT_DOCS),
        "license": (_normalized_license(license_name), settings.RANK_WEIGHT_LICENSE),
        "language_match": (_normalized_language_match(language, preferred_language), settings.RANK_WEIGHT_LANGUAGE_MATCH),
    }

    total_weight = sum(w for _, w in components.values())
    if total_weight <= 0:
        return similarity

    weighted_sum = sum(v * w for v, w in components.values())
    return round(weighted_sum / total_weight, 4)
