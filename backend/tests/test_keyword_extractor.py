"""
Tests for app.utils.keyword_extractor -- the fix for the "GitHub search
returned no candidates" bug. These assert that stopwords/filler verbs are
dropped, technical terms and domain bigrams are preserved, and multiple
query variations of decreasing specificity are produced.
"""
from app.utils.keyword_extractor import build_query_variations, extract_keywords


def test_extract_keywords_drops_filler_verbs_and_stopwords():
    keywords = extract_keywords("Build an email spam detector using machine learning")
    joined = " ".join(keywords)
    for filler in ("build", "an", "using"):
        assert filler not in keywords, f"filler word {filler!r} should have been removed"
    assert "machine learning" in joined or ("machine" in keywords and "learning" in keywords)


def test_extract_keywords_preserves_domain_bigram():
    keywords = extract_keywords("I want a spam detection system for emails")
    assert "spam detection" in keywords


def test_extract_keywords_preserves_short_technical_allowlist_terms():
    keywords = extract_keywords("Build an AI powered NLP pipeline")
    assert "ai" in keywords
    assert "nlp" in keywords


def test_extract_keywords_never_returns_empty_for_nonempty_input():
    keywords = extract_keywords("the a an of to")  # all stopwords
    assert len(keywords) > 0


def test_build_query_variations_are_decreasing_in_specificity():
    variations = build_query_variations(
        "Build a real-time chat application with end-to-end encryption",
        topic_qualifiers=["web development", "backend"],
        max_variations=3,
    )
    assert len(variations) == 3
    # Each later variation should not be longer (word count) than the previous one.
    word_counts = [len(v.split()) for v in variations]
    assert word_counts[0] >= word_counts[1] >= word_counts[2]


def test_build_query_variations_no_raw_topic_qualifier_syntax():
    """Regression guard: we must never hard-depend on `topic:` filters."""
    variations = build_query_variations(
        "Detect anomalies in network traffic", topic_qualifiers=["cybersecurity"], max_variations=3
    )
    for v in variations:
        assert "topic:" not in v


def test_build_query_variations_respects_max_variations():
    variations = build_query_variations("machine learning image classifier", ["ai"], max_variations=1)
    assert len(variations) == 1
