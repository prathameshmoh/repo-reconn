"""
Tests for app.services.search_service -- the orchestration pipeline. GitHub,
README, and Groq calls are mocked so these run offline and fast; the goal is
to verify the *orchestration logic* (never returning a dead-end empty page,
low-confidence labeling, filtering/sorting) rather than live network behavior.
"""
import datetime as dt

import pytest

from app.schemas.search import Domain, SearchFilters, SortOption
from app.services import search_service


def _fake_repo(name, stars=100, similarity_hint="a generic repo", language="Python", pushed_days_ago=5):
    return {
        "full_name": f"octocat/{name}",
        "name": name,
        "owner": {"login": "octocat"},
        "description": similarity_hint,
        "html_url": f"https://github.com/octocat/{name}",
        "language": language,
        "topics": ["example"],
        "stargazers_count": stars,
        "forks_count": stars // 10,
        "open_issues_count": 5,
        "license": {"name": "MIT License"},
        "archived": False,
        "fork": False,
        "pushed_at": (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=pushed_days_ago)).isoformat().replace("+00:00", "Z"),
    }


@pytest.fixture(autouse=True)
def _disable_readme_fetch(monkeypatch):
    # Avoid live network calls in the README-fetch step during tests.
    monkeypatch.setattr(search_service.settings, "README_FETCH_ENABLED", False)


async def _fake_generate_explanation(repo, description, similarity):
    return f"Mock explanation for {repo['full_name']}", "template"


def test_run_search_returns_empty_response_when_no_candidates(monkeypatch):
    async def _no_candidates(*args, **kwargs):
        return []

    monkeypatch.setattr(search_service.github_service, "search_repositories", _no_candidates)

    import asyncio
    response = asyncio.run(search_service.run_search(Domain.AI, "an obscure project idea", SearchFilters()))

    assert response.returned == 0
    assert response.is_low_confidence is True
    assert response.message is not None
    assert len(response.suggestions) > 0


def test_run_search_never_returns_dead_end_when_candidates_exist(monkeypatch):
    repos = [_fake_repo("repo-a", stars=500), _fake_repo("repo-b", stars=50)]

    async def _fake_search(*args, **kwargs):
        return repos

    monkeypatch.setattr(search_service.github_service, "search_repositories", _fake_search)
    monkeypatch.setattr(search_service, "generate_explanation", _fake_generate_explanation)
    monkeypatch.setattr(
        search_service.embedding_service, "rank_by_weighted_similarity", lambda desc, fields: [0.8, 0.3]
    )

    import asyncio
    response = asyncio.run(search_service.run_search(Domain.AI, "a project about repo-a", SearchFilters()))

    assert response.returned == 2
    assert response.is_low_confidence is False  # top similarity (0.8) is above threshold


def test_run_search_labels_low_confidence_when_similarity_is_low(monkeypatch):
    repos = [_fake_repo("repo-a", stars=500)]

    async def _fake_search(*args, **kwargs):
        return repos

    monkeypatch.setattr(search_service.github_service, "search_repositories", _fake_search)
    monkeypatch.setattr(search_service, "generate_explanation", _fake_generate_explanation)
    monkeypatch.setattr(search_service.embedding_service, "rank_by_weighted_similarity", lambda desc, fields: [0.1])

    import asyncio
    response = asyncio.run(search_service.run_search(Domain.AI, "something totally unrelated", SearchFilters()))

    assert response.returned == 1  # still shows the result...
    assert response.is_low_confidence is True  # ...but labels it honestly
    assert response.message == "Showing the closest repositories we found."


def test_run_search_filters_can_eliminate_all_results_but_still_message_helpfully(monkeypatch):
    repos = [_fake_repo("repo-a", stars=10, language="Python")]

    async def _fake_search(*args, **kwargs):
        return repos

    monkeypatch.setattr(search_service.github_service, "search_repositories", _fake_search)
    monkeypatch.setattr(search_service, "generate_explanation", _fake_generate_explanation)
    monkeypatch.setattr(search_service.embedding_service, "rank_by_weighted_similarity", lambda desc, fields: [0.8])

    import asyncio
    filters = SearchFilters(min_stars=100000)  # impossible filter
    response = asyncio.run(search_service.run_search(Domain.AI, "repo-a project", filters))

    assert response.returned == 0
    assert response.is_low_confidence is True
    assert "filter" in response.message.lower()


def test_run_search_sorts_by_composite_score_for_relevance(monkeypatch):
    # repo-a: lower similarity but much healthier/more starred; repo-b: highest raw similarity only.
    repo_a = _fake_repo("repo-a", stars=50000, pushed_days_ago=1)
    repo_b = _fake_repo("repo-b", stars=1, pushed_days_ago=900)

    async def _fake_search(*args, **kwargs):
        return [repo_a, repo_b]

    monkeypatch.setattr(search_service.github_service, "search_repositories", _fake_search)
    monkeypatch.setattr(search_service, "generate_explanation", _fake_generate_explanation)
    monkeypatch.setattr(
        search_service.embedding_service, "rank_by_weighted_similarity", lambda desc, fields: [0.5, 0.55]
    )

    import asyncio
    filters = SearchFilters(sort_by=SortOption.RELEVANCE)
    response = asyncio.run(search_service.run_search(Domain.AI, "a project", filters))

    # repo-a should win on composite score despite repo-b having marginally higher raw similarity,
    # because repo-a dominates on stars/health/recency.
    assert response.results[0].full_name == "octocat/repo-a"
