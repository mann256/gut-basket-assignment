"""TF-IDF retrieval over Brew Buddy's complete knowledge base."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from part_b_brew_buddy.baseline import KB_PATH, load_kb

DEFAULT_MIN_SIMILARITY = 0.12
_DOMAIN_STOP_WORDS = {"coffee", "brew", "daily", "products", "product"}


def _normalize_query(text: str) -> str:
    """Normalize a small inflection pair that appears across customer/KB text."""
    return re.sub(r"\bpregnant\b", "pregnancy", text.lower())

def retrieve(
    question: str,
    knowledge_base: list[dict[str, Any]] | None = None,
    *,
    top_k: int = 3,
    min_similarity: float = DEFAULT_MIN_SIMILARITY,
) -> list[dict[str, Any]]:
    """Return the most similar KB entries, with source metadata and cosine scores.

    Entries scoring zero are considered irrelevant. Empty questions, empty KBs,
    and nonpositive ``top_k`` values safely return no results.
    """
    if not isinstance(question, str) or not question.strip() or top_k <= 0:
        return []
    entries = knowledge_base if knowledge_base is not None else load_kb(KB_PATH)
    if not entries:
        return []

    documents = [f"{entry.get('topic', '')} {entry.get('text', '')}" for entry in entries]
    vectorizer = TfidfVectorizer(stop_words=sorted(ENGLISH_STOP_WORDS | _DOMAIN_STOP_WORDS))
    try:
        matrix = vectorizer.fit_transform(documents)
        query_vector = vectorizer.transform([_normalize_query(question.strip())])
    except ValueError:  # For example, an empty/vocabulary-free KB.
        return []
    scores = cosine_similarity(query_vector, matrix).ravel()
    # Compare against topic labels separately. This rewards direct category
    # overlap without letting generic product language dominate text matches.
    topic_vectorizer = TfidfVectorizer(stop_words=sorted(ENGLISH_STOP_WORDS | _DOMAIN_STOP_WORDS))
    try:
        topic_matrix = topic_vectorizer.fit_transform([str(entry.get("topic", "")) for entry in entries])
        topic_query = topic_vectorizer.transform([_normalize_query(question.strip())])
        topic_scores = cosine_similarity(topic_query, topic_matrix).ravel()
        scores = 0.8 * scores + 0.2 * topic_scores
    except ValueError:
        pass
    ranked = sorted(enumerate(scores), key=lambda item: (-float(item[1]), item[0]))
    results = []
    for index, score in ranked:
        if score <= min_similarity:
            continue
        entry = entries[index]
        results.append({
            "id": entry["id"],
            "topic": entry["topic"],
            "source": entry.get("source"),
            "assumption": entry.get("assumption"),
            "similarity": float(score),
            "text": entry["text"],
        })
        if len(results) == top_k:
            break
    return results
