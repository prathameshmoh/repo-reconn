"""
Tests for app.services.ranking_service -- the composite score that blends
similarity + stars + health + recency + issues + docs + license + language.
"""
import datetime as dt

from app.services.health_service import compute_health
from app.services.ranking_service import compute_composite_score


def _repo(**overrides):
    base = {
        "pushed_at": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        "stargazers_count": 5000,
        "forks_count": 500,
        "open_issues_count": 20,
        "description": "A well documented, actively maintained project.",
        "topics": ["python", "machine-learning"],
        "license": {"name": "MIT License"},
        "language": "Python",
        "archived": False,
    }
    base.update(overrides)
    return base


def test_higher_similarity_yields_higher_composite_score():
    repo = _repo()
    health = compute_health(repo)
    low = compute_composite_score(repo, similarity=0.2, health=health)
    high = compute_composite_score(repo, similarity=0.9, health=health)
    assert high > low


def test_composite_score_within_bounds():
    repo = _repo()
    health = compute_health(repo)
    score = compute_composite_score(repo, similarity=0.75, health=health)
    assert 0.0 <= score <= 1.0


def test_language_match_boosts_score_when_filter_set():
    repo = _repo(language="Python")
    health = compute_health(repo)
    matched = compute_composite_score(repo, similarity=0.5, health=health, preferred_language="Python")
    mismatched = compute_composite_score(repo, similarity=0.5, health=health, preferred_language="Rust")
    assert matched > mismatched


def test_archived_repo_scores_lower_than_active_equivalent():
    active_repo = _repo(archived=False)
    archived_repo = _repo(archived=True)
    active_score = compute_composite_score(active_repo, 0.6, compute_health(active_repo))
    archived_score = compute_composite_score(archived_repo, 0.6, compute_health(archived_repo))
    assert archived_score < active_score
