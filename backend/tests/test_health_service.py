"""
Tests for app.services.health_service -- the 0-100 repository health score.
"""
import datetime as dt

from app.services.health_service import compute_health


def _repo(**overrides):
    base = {
        "pushed_at": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        "stargazers_count": 1000,
        "forks_count": 100,
        "open_issues_count": 10,
        "description": "A well documented, actively maintained project.",
        "topics": ["python", "machine-learning"],
        "license": {"name": "MIT License"},
        "archived": False,
    }
    base.update(overrides)
    return base


def test_healthy_active_repo_scores_high():
    result = compute_health(_repo())
    assert result.total >= 70


def test_archived_repo_is_penalized_heavily():
    active = compute_health(_repo())
    archived = compute_health(_repo(archived=True))
    assert archived.total < active.total
    assert archived.archived_penalty > 0


def test_stale_repo_scores_lower_on_recency():
    stale_date = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1000)).isoformat().replace("+00:00", "Z")
    stale = compute_health(_repo(pushed_at=stale_date))
    fresh = compute_health(_repo())
    assert stale.recency_score < fresh.recency_score


def test_missing_license_reduces_score_but_does_not_crash():
    result = compute_health(_repo(license=None))
    assert result.license_score == 0.0
    assert 0 <= result.total <= 100


def test_missing_pushed_at_does_not_crash():
    result = compute_health(_repo(pushed_at=None))
    assert result.recency_score == 0.0


def test_high_issue_to_star_ratio_is_penalized():
    healthy_ratio = compute_health(_repo(stargazers_count=1000, open_issues_count=5))
    poor_ratio = compute_health(_repo(stargazers_count=1000, open_issues_count=500))
    assert poor_ratio.issue_ratio_score < healthy_ratio.issue_ratio_score


def test_total_is_always_within_bounds():
    extreme = compute_health(
        _repo(stargazers_count=10_000_000, forks_count=1_000_000, open_issues_count=0, archived=True)
    )
    assert 0.0 <= extreme.total <= 100.0
