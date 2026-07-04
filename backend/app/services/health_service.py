"""
Computes a 0-100 "repository health" score from:
  - recency of last push
  - star/fork popularity (log-scaled)
  - open-issue-to-star ratio
  - presence of docs/topics
  - license presence
Archived repos are penalized heavily.
"""
from __future__ import annotations

import datetime as dt
import math
from typing import Any, Dict

from app.schemas.search import HealthBreakdown

# Weights sum to 100 (before archived penalty is subtracted).
WEIGHT_RECENCY = 30
WEIGHT_POPULARITY = 30
WEIGHT_ISSUE_RATIO = 15
WEIGHT_DOCS = 15
WEIGHT_LICENSE = 10
ARCHIVED_PENALTY = 40


def _recency_score(pushed_at: dt.datetime | None) -> float:
    if pushed_at is None:
        return 0.0
    now = dt.datetime.now(dt.timezone.utc)
    if pushed_at.tzinfo is None:
        pushed_at = pushed_at.replace(tzinfo=dt.timezone.utc)
    days_since_push = max((now - pushed_at).days, 0)

    # Full marks within 30 days, linear decay to 0 by 2 years (730 days).
    if days_since_push <= 30:
        return WEIGHT_RECENCY
    if days_since_push >= 730:
        return 0.0
    fraction_remaining = 1 - ((days_since_push - 30) / (730 - 30))
    return round(WEIGHT_RECENCY * fraction_remaining, 2)


def _popularity_score(stars: int, forks: int) -> float:
    # log-scaled so a repo with 100k stars isn't 1000x "healthier" than one with 100.
    star_component = math.log10(max(stars, 0) + 1)
    fork_component = math.log10(max(forks, 0) + 1)
    # Normalize against a generous ceiling (log10(200000) ~= 5.3, log10(20000) ~= 4.3)
    normalized = (star_component / 5.3) * 0.75 + (fork_component / 4.3) * 0.25
    return round(min(normalized, 1.0) * WEIGHT_POPULARITY, 2)


def _issue_ratio_score(open_issues: int, stars: int) -> float:
    if stars <= 0:
        return WEIGHT_ISSUE_RATIO * 0.5  # neutral score, not enough data
    ratio = open_issues / stars
    # Lower ratio is healthier. <=2% is great, >=25% is poor.
    if ratio <= 0.02:
        return WEIGHT_ISSUE_RATIO
    if ratio >= 0.25:
        return 0.0
    fraction = 1 - ((ratio - 0.02) / (0.25 - 0.02))
    return round(WEIGHT_ISSUE_RATIO * fraction, 2)


def _docs_score(description: str | None, topics: list[str]) -> float:
    has_description = bool(description and len(description.strip()) > 10)
    has_topics = bool(topics)
    if has_description and has_topics:
        return WEIGHT_DOCS
    if has_description or has_topics:
        return WEIGHT_DOCS * 0.5
    return 0.0


def _license_score(license_name: str | None) -> float:
    return WEIGHT_LICENSE if license_name else 0.0


def compute_health(repo: Dict[str, Any]) -> HealthBreakdown:
    pushed_at_raw = repo.get("pushed_at")
    pushed_at = None
    if pushed_at_raw:
        try:
            pushed_at = dt.datetime.fromisoformat(pushed_at_raw.replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            pushed_at = None

    stars = repo.get("stargazers_count") or 0
    forks = repo.get("forks_count") or 0
    open_issues = repo.get("open_issues_count") or 0
    description = repo.get("description")
    topics = repo.get("topics") or []
    license_info = repo.get("license") or {}
    license_name = license_info.get("name") if isinstance(license_info, dict) else None
    archived = bool(repo.get("archived", False))

    recency = _recency_score(pushed_at)
    popularity = _popularity_score(stars, forks)
    issue_ratio = _issue_ratio_score(open_issues, stars)
    docs = _docs_score(description, topics)
    license_score = _license_score(license_name)

    raw_total = recency + popularity + issue_ratio + docs + license_score
    penalty = ARCHIVED_PENALTY if archived else 0.0
    total = max(0.0, min(100.0, raw_total - penalty))

    return HealthBreakdown(
        recency_score=recency,
        popularity_score=popularity,
        issue_ratio_score=issue_ratio,
        documentation_score=docs,
        license_score=license_score,
        archived_penalty=penalty,
        total=round(total, 1),
    )
