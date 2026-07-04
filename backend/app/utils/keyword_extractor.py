"""
Converts a free-text project description into GitHub-search-optimized
keyword queries.

Why this exists: naively slicing the first N words of a sentence
("Build an email spam detector using machine learning" -> "Build an email
spam using machine") keeps stopwords/verbs and drops the actual technical
payload, which is why the old implementation frequently returned zero
candidates. This module:

  1. Strips stopwords and generic verbs ("build", "create", "using", "a", ...)
     while preserving technical nouns/adjectives.
  2. Recognizes a curated set of technical/domain terms so short but
     meaningful tokens (e.g. "nlp", "cnn", "orm") are never dropped for
     being "too short" or "too common looking".
  3. Produces several ranked query variations of decreasing specificity, so
     the caller can retry with a broader query if the tightest one returns
     too few candidates, instead of giving up after a single shot.

No heavyweight NLP dependency is introduced -- this is a fast, dependency-
free heuristic extractor, which keeps startup time low and avoids adding
another model to load alongside sentence-transformers.
"""
from __future__ import annotations

import re
from typing import List

# Generic stopwords + filler verbs that add no search signal.
STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "of", "to", "for", "in", "on", "with",
    "using", "use", "used", "build", "building", "built", "create", "creating",
    "created", "make", "making", "made", "want", "would", "like", "need", "needs",
    "i", "im", "i'm", "my", "me", "we", "our", "is", "are", "be", "been", "being",
    "that", "this", "these", "those", "it", "its", "as", "by", "at", "from",
    "app", "application", "project", "system", "tool", "platform", "software",
    "based", "into", "can", "could", "should", "will", "shall", "please", "help",
    "looking", "look", "find", "recommend", "recommendation", "similar", "type",
    "kind", "some", "any", "good", "best", "simple", "basic", "new", "also", "just",
}

# Terms that must never be filtered out even if short, common-looking, or
# stopword-adjacent, because they carry strong technical signal.
TECHNICAL_ALLOWLIST = {
    "ai", "ml", "nlp", "cv", "llm", "rag", "orm", "api", "cli", "gui", "sdk",
    "cnn", "rnn", "gan", "gpu", "sql", "nosql", "iot", "ci", "cd", "aws", "gcp",
    "azure", "rest", "grpc", "graphql", "oauth", "jwt", "css", "html", "js",
    "ts", "ui", "ux", "3d", "2d", "ar", "vr", "os", "db",
}

# Frequently-co-occurring domain phrases we upgrade to a bigram if both
# words appear adjacent in the input, since the phrase is more precise than
# either word alone (e.g. "spam detection" beats "spam" + "detection").
DOMAIN_BIGRAMS = {
    ("spam", "detection"), ("email", "classifier"), ("text", "classification"),
    ("machine", "learning"), ("deep", "learning"), ("computer", "vision"),
    ("natural", "language"), ("object", "detection"), ("image", "classification"),
    ("sentiment", "analysis"), ("recommendation", "system"), ("recommendation", "engine"),
    ("face", "recognition"), ("speech", "recognition"), ("anomaly", "detection"),
    ("fraud", "detection"), ("time", "series"), ("reinforcement", "learning"),
    ("neural", "network"), ("real", "time"), ("data", "pipeline"), ("data", "engineering"),
    ("web", "scraping"), ("web", "scraper"), ("chat", "application"), ("chat", "app"),
    ("rest", "api"), ("graph", "database"), ("vector", "database"), ("vector", "search"),
    ("smart", "contract"), ("smart", "contracts"),
}

_TOKEN_RE = re.compile(r"[a-zA-Z0-9+#\.\-]+")


def _tokenize(text: str) -> List[str]:
    return [t.lower().strip(".-") for t in _TOKEN_RE.findall(text) if t.strip(".-")]


def _is_meaningful(token: str) -> bool:
    if not token:
        return False
    if token in TECHNICAL_ALLOWLIST:
        return True
    if token in STOPWORDS:
        return False
    if token.isdigit():
        return False
    # Keep tokens with real length; drop single letters/noise.
    return len(token) >= 3


def extract_keywords(description: str, max_keywords: int = 8) -> List[str]:
    """
    Returns an ordered list of meaningful keywords/phrases extracted from a
    free-text description, most-important first. Bigram domain phrases are
    preferred over their constituent unigrams when both are present.
    """
    tokens = _tokenize(description)
    meaningful = [t for t in tokens if _is_meaningful(t)]

    # Detect domain bigrams from the *original* token sequence (order-preserving),
    # so "email spam detector" still matches "spam detection"-style phrases if
    # adjacent, without requiring an exact phrase match.
    phrases: List[str] = []
    consumed_indices = set()
    for i in range(len(tokens) - 1):
        pair = (tokens[i], tokens[i + 1])
        if pair in DOMAIN_BIGRAMS:
            phrases.append(f"{pair[0]} {pair[1]}")
            consumed_indices.add(i)
            consumed_indices.add(i + 1)

    # Remaining unigrams, preserving first-seen order, skipping ones already
    # folded into a bigram phrase and de-duplicating.
    seen = set()
    unigrams: List[str] = []
    for i, t in enumerate(tokens):
        if i in consumed_indices:
            continue
        if not _is_meaningful(t):
            continue
        if t in seen:
            continue
        seen.add(t)
        unigrams.append(t)

    ordered = phrases + unigrams
    if not ordered:
        # Absolute fallback: description had nothing but stopwords (rare) --
        # use the longest raw tokens so we still search on *something*.
        ordered = sorted(tokens, key=len, reverse=True)[:max_keywords] or [description.strip()[:50]]

    return ordered[:max_keywords]


def build_query_variations(description: str, topic_qualifiers: List[str], max_variations: int = 3) -> List[str]:
    """
    Produces multiple GitHub search query strings of decreasing specificity:

      1. Primary: top keywords/phrases combined (most precise).
      2. Secondary: fewer keywords + a topic qualifier (broader).
      3. Tertiary: single most-important keyword/phrase only (broadest safety net).

    Callers should try these in order and merge results, or stop early once
    enough candidates have been collected.
    """
    keywords = extract_keywords(description, max_keywords=8)
    if not keywords:
        keywords = [description.strip()[:50]]

    variations: List[str] = []

    # 1. Primary -- top 4 keywords/phrases, no topic qualifier (avoids
    # over-constraining with GitHub Topics, which most repos don't set anyway).
    primary_terms = keywords[:4]
    variations.append(" ".join(primary_terms))

    # 2. Secondary -- top 2 keywords + first topic qualifier for a bit of
    # domain steering, without the strict topic: filter (kept as free text).
    if len(variations) < max_variations:
        secondary_terms = keywords[:2]
        if topic_qualifiers:
            secondary_terms = secondary_terms + [topic_qualifiers[0].replace("-", " ")]
        candidate = " ".join(dict.fromkeys(secondary_terms))
        if candidate and candidate not in variations:
            variations.append(candidate)

    # 3. Tertiary -- single most important term, broadest possible net.
    if len(variations) < max_variations and keywords:
        candidate = keywords[0]
        if candidate not in variations:
            variations.append(candidate)

    return variations[:max_variations]
