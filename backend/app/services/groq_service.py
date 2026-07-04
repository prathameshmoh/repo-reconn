"""
Generates a short 1-2 sentence "why this matches" explanation per repo using
the Groq API (model: llama-3.3-70b-versatile). If GROQ_API_KEY is not set, or
the Groq call fails for any reason, falls back to a deterministic template-
based explanation -- the app must work with zero external keys besides GitHub.
"""
from __future__ import annotations

import hashlib
import logging
from typing import Any, Dict, Tuple

import httpx

from app.core.config import get_settings
from app.utils.cache import explanation_cache

logger = logging.getLogger("app.services.groq")
settings = get_settings()


def _explanation_cache_key(full_name: str, description: str, similarity: float) -> str:
    # Bucket similarity to 1 decimal place so near-identical searches for the
    # same repo hit the cache instead of missing on floating-point noise.
    bucket = round(similarity, 1)
    raw = f"explain::{full_name.lower()}::{description.strip().lower()}::{bucket}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _template_explanation(repo: Dict[str, Any], description: str, similarity: float) -> str:
    language = repo.get("language") or "multiple languages"
    stars = repo.get("stargazers_count") or 0
    topics = repo.get("topics") or []
    topic_phrase = f" focused on {', '.join(topics[:2])}" if topics else ""

    similarity_phrase = (
        "a strong conceptual match" if similarity >= 0.7
        else "a reasonable conceptual match" if similarity >= 0.5
        else "a loose but relevant match"
    )

    return (
        f"This {language} project{topic_phrase} is {similarity_phrase} for '{description.strip()[:80]}', "
        f"backed by {stars:,} stars from the community."
    )


async def _call_groq(repo: Dict[str, Any], description: str, similarity: float) -> str:
    prompt = (
        "You are helping a developer find open-source GitHub repositories.\n"
        f"Their project idea: \"{description.strip()[:300]}\"\n\n"
        f"Candidate repository: {repo.get('full_name')}\n"
        f"Description: {repo.get('description') or 'No description provided'}\n"
        f"Language: {repo.get('language') or 'unknown'}\n"
        f"Topics: {', '.join(repo.get('topics') or []) or 'none'}\n"
        f"Stars: {repo.get('stargazers_count', 0)}\n"
        f"Semantic similarity score: {similarity:.2f} (0-1 scale)\n\n"
        "In 1-2 concise sentences, explain specifically why this repository is (or isn't) "
        "a good match for their project idea. Be concrete and reference the repo's actual "
        "purpose. Do not use generic filler phrases."
    )

    payload = {
        "model": settings.GROQ_MODEL,
        "messages": [
            {"role": "system", "content": "You write extremely concise, specific repo-match explanations."},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": 120,
        "temperature": 0.4,
    }
    headers = {
        "Authorization": f"Bearer {settings.GROQ_API_KEY}",
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(settings.GROQ_API_BASE, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    text = data["choices"][0]["message"]["content"].strip()
    return text


async def generate_explanation(
    repo: Dict[str, Any], description: str, similarity: float
) -> Tuple[str, str]:
    """
    Returns (explanation_text, source) where source is "groq" or "template".
    Never raises -- always falls back to the template on any failure.
    Results are cached per (repo, description, similarity-bucket) so repeated
    or near-duplicate searches don't re-spend Groq quota on the same repo.
    """
    full_name = repo.get("full_name", "")
    cache_key = _explanation_cache_key(full_name, description, similarity)
    if cache_key in explanation_cache:
        return explanation_cache[cache_key]

    if not settings.GROQ_API_KEY:
        result = (_template_explanation(repo, description, similarity), "template")
        explanation_cache[cache_key] = result
        return result

    try:
        text = await _call_groq(repo, description, similarity)
        result = (text, "groq") if text else (_template_explanation(repo, description, similarity), "template")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Groq explanation generation failed for %s (%s); using template fallback.",
                        full_name, exc)
        result = (_template_explanation(repo, description, similarity), "template")

    explanation_cache[cache_key] = result
    return result
