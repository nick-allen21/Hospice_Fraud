from __future__ import annotations

import math


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if not left_norm or not right_norm:
        return 0.0
    return dot / (left_norm * right_norm)


def search_vectors(
    vector_index: dict,
    query_vector: list[float],
    *,
    record_id: str | None = None,
    top_k: int = 20,
) -> list[tuple[str, float]]:
    scores: list[tuple[str, float]] = []
    for chunk_id, payload in vector_index.items():
        if record_id and payload.get("record_id") != record_id:
            continue
        score = cosine_similarity(query_vector, payload.get("vector", []))
        scores.append((chunk_id, score))
    scores.sort(key=lambda item: item[1], reverse=True)
    return scores[:top_k]
