"""
Tests for app.services.github_service -- query variation generation and
deduplication. Live network calls are not exercised here (that would be an
integration test); this covers the pure logic that was the actual source of
the "no candidates" bug.
"""
from app.schemas.search import Domain
from app.services.github_service import GitHubService


def test_build_query_variations_uses_extracted_keywords_not_raw_prefix():
    svc = GitHubService()
    variations = svc.build_query_variations(Domain.MACHINE_LEARNING, "Build an email spam detector using machine learning")
    joined = " ".join(variations).lower()
    assert "build" not in joined
    assert "using" not in joined


def test_build_query_variations_never_uses_topic_filter_syntax():
    svc = GitHubService()
    variations = svc.build_query_variations(Domain.CYBERSECURITY, "Detect anomalies in network traffic")
    for v in variations:
        assert "topic:" not in v


def test_dedupe_removes_repeated_full_names():
    repos = [
        {"full_name": "octocat/repo-a"},
        {"full_name": "octocat/repo-b"},
        {"full_name": "octocat/repo-a"},  # duplicate
        {"full_name": "octocat/repo-c"},
    ]
    deduped = GitHubService._dedupe(repos)
    names = [r["full_name"] for r in deduped]
    assert names == ["octocat/repo-a", "octocat/repo-b", "octocat/repo-c"]


def test_dedupe_skips_entries_without_full_name():
    repos = [{"full_name": "octocat/repo-a"}, {"name": "no-full-name-key"}, {}]
    deduped = GitHubService._dedupe(repos)
    assert len(deduped) == 1
