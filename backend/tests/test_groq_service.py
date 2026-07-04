"""
Tests for app.services.groq_service -- template fallback (zero-key operation)
and explanation caching.
"""
import pytest

from app.services import groq_service
from app.utils.cache import explanation_cache


def _repo():
    return {
        "full_name": "octocat/example-repo",
        "description": "An example repository for testing.",
        "language": "Python",
        "topics": ["testing", "example"],
        "stargazers_count": 42,
    }


@pytest.fixture(autouse=True)
def _clear_cache():
    explanation_cache.clear()
    yield
    explanation_cache.clear()


async def test_falls_back_to_template_when_no_api_key(monkeypatch):
    monkeypatch.setattr(groq_service.settings, "GROQ_API_KEY", None)
    text, source = await groq_service.generate_explanation(_repo(), "an example testing project", 0.6)
    assert source == "template"
    assert isinstance(text, str) and len(text) > 0


async def test_falls_back_to_template_on_groq_failure(monkeypatch):
    monkeypatch.setattr(groq_service.settings, "GROQ_API_KEY", "fake-key")

    async def _boom(*args, **kwargs):
        raise RuntimeError("simulated network failure")

    monkeypatch.setattr(groq_service, "_call_groq", _boom)
    text, source = await groq_service.generate_explanation(_repo(), "an example testing project", 0.6)
    assert source == "template"
    assert len(text) > 0


async def test_explanation_is_cached(monkeypatch):
    monkeypatch.setattr(groq_service.settings, "GROQ_API_KEY", None)
    repo = _repo()
    result1 = await groq_service.generate_explanation(repo, "an example testing project", 0.6)
    key = groq_service._explanation_cache_key(repo["full_name"], "an example testing project", 0.6)
    assert key in explanation_cache
    result2 = await groq_service.generate_explanation(repo, "an example testing project", 0.6)
    assert result1 == result2
