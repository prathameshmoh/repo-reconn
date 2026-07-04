"""
Lazy-loaded sentence-transformers model for real semantic search (cosine
similarity), not keyword matching.

Similarity is now computed as a *weighted blend* across three separate repo
text fields (description, topics, README excerpt) rather than one flattened
string. Blending separately -- instead of concatenating everything into one
string -- means a repo with a thin description but a rich, relevant README
still ranks well, and topics don't get diluted by a much longer description.
Loading is deferred until first use so app startup stays fast and doesn't
fail if the model can't be downloaded yet.
"""
from __future__ import annotations

import hashlib
import logging
from typing import Any, Dict, List

import numpy as np

from app.core.config import get_settings
from app.utils.cache import embedding_cache

logger = logging.getLogger("app.services.embedding")
settings = get_settings()


class EmbeddingService:
    def __init__(self) -> None:
        self._model = None  # lazy-loaded

    def _get_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            logger.info("Loading sentence-transformers model '%s'...", settings.EMBEDDING_MODEL)
            self._model = SentenceTransformer(settings.EMBEDDING_MODEL)
        return self._model

    @staticmethod
    def repo_to_text(repo: Dict[str, Any]) -> str:
        """
        Kept for backwards compatibility (e.g. simple callers/tests that just
        want a single flattened string). The main ranking path now uses
        `repo_to_weighted_fields` instead.
        """
        description = repo.get("description") or ""
        topics = " ".join(repo.get("topics") or [])
        language = repo.get("language") or ""
        return f"{description}. Topics: {topics}. Language: {language}".strip()

    @staticmethod
    def repo_to_weighted_fields(repo: Dict[str, Any], readme_summary: str = "") -> Dict[str, str]:
        """Splits a repo into the separate text fields used for weighted similarity."""
        description = repo.get("description") or ""
        language = repo.get("language") or ""
        topics_text = " ".join(repo.get("topics") or [])
        return {
            "description": f"{description}. Language: {language}".strip(". "),
            "topics": topics_text,
            "readme": readme_summary or "",
        }

    def _hash(self, text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def embed_texts(self, texts: List[str]) -> np.ndarray:
        """
        Batch-embeds a list of strings, using a process-local cache to avoid
        recomputation for repeated repo text across searches. Empty strings
        are embedded too (they hash consistently and cache trivially) so
        callers can always index positionally without special-casing gaps.
        """
        model = self._get_model()

        results: List[np.ndarray | None] = [None] * len(texts)
        to_compute: List[int] = []
        to_compute_texts: List[str] = []

        for i, t in enumerate(texts):
            key = self._hash(t)
            if key in embedding_cache:
                results[i] = embedding_cache[key]
            else:
                to_compute.append(i)
                to_compute_texts.append(t)

        if to_compute_texts:
            # sentence-transformers batches internally and releases the GIL
            # during the C++/torch forward pass, so this parallelizes well
            # across the whole candidate pool in one call rather than one
            # encode() per repo.
            computed = model.encode(to_compute_texts, normalize_embeddings=True, show_progress_bar=False, batch_size=64)
            for idx, vec in zip(to_compute, computed):
                key = self._hash(texts[idx])
                embedding_cache[key] = vec
                results[idx] = vec

        return np.vstack(results)

    def rank_by_similarity(self, query_text: str, repo_texts: List[str]) -> List[float]:
        """Single-field cosine similarity (0-1). Kept for simple/legacy use."""
        if not repo_texts:
            return []

        all_embeddings = self.embed_texts([query_text] + repo_texts)
        query_vec = all_embeddings[0]
        repo_vecs = all_embeddings[1:]
        sims = repo_vecs @ query_vec
        sims = np.clip((sims + 1.0) / 2.0, 0.0, 1.0)
        return sims.tolist()

    def rank_by_weighted_similarity(
        self,
        query_text: str,
        repo_fields: List[Dict[str, str]],
    ) -> List[float]:
        """
        Computes a weighted blend of cosine similarity across description,
        topics, and README fields per repo, using configurable weights.
        Fields that are empty for a given repo (e.g. no README available)
        contribute zero and the remaining weights are renormalized for that
        repo, so missing signals don't unfairly punish a repo -- they just
        make the score rely on whatever signal *is* available.
        """
        if not repo_fields:
            return []

        w_desc = settings.SIMILARITY_WEIGHT_DESCRIPTION
        w_topics = settings.SIMILARITY_WEIGHT_TOPICS
        w_readme = settings.SIMILARITY_WEIGHT_README

        desc_texts = [f.get("description", "") for f in repo_fields]
        topics_texts = [f.get("topics", "") for f in repo_fields]
        readme_texts = [f.get("readme", "") for f in repo_fields]

        desc_sims = self.rank_by_similarity(query_text, desc_texts)
        topics_sims = self.rank_by_similarity(query_text, [t if t else "" for t in topics_texts])
        readme_sims = self.rank_by_similarity(query_text, [t if t else "" for t in readme_texts])

        final_scores: List[float] = []
        for i in range(len(repo_fields)):
            has_topics = bool(topics_texts[i].strip())
            has_readme = bool(readme_texts[i].strip())

            weights = [w_desc, w_topics if has_topics else 0.0, w_readme if has_readme else 0.0]
            scores = [desc_sims[i], topics_sims[i] if has_topics else 0.0, readme_sims[i] if has_readme else 0.0]

            total_weight = sum(weights)
            if total_weight <= 0:
                final_scores.append(desc_sims[i])
                continue

            blended = sum(w * s for w, s in zip(weights, scores)) / total_weight
            final_scores.append(blended)

        return final_scores


embedding_service = EmbeddingService()
