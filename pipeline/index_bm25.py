from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

from pipeline.models import ChunkArtifact


TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def build_bm25_index(chunks: list[ChunkArtifact]) -> dict:
    doc_freq: dict[str, int] = defaultdict(int)
    documents: list[dict] = []
    total_length = 0

    for chunk in chunks:
        terms = tokenize(f"{chunk.clean_text} {' '.join(chunk.retrieval_hints)}")
        term_freq = Counter(terms)
        total_length += len(terms)
        for term in term_freq:
            doc_freq[term] += 1
        documents.append(
            {
                "chunk_id": chunk.chunk_id,
                "record_id": chunk.record_id,
                "document_length": len(terms),
                "term_freq": dict(term_freq),
            }
        )

    return {
        "document_count": len(documents),
        "average_document_length": total_length / len(documents) if documents else 0,
        "doc_freq": dict(doc_freq),
        "documents": documents,
    }


def score_bm25(index: dict, query: str, *, record_id: str | None = None, top_k: int = 20) -> list[tuple[str, float]]:
    k1 = 1.5
    b = 0.75
    query_terms = tokenize(query)
    scores: dict[str, float] = defaultdict(float)
    doc_count = index.get("document_count", 0)
    avg_doc_len = index.get("average_document_length", 0) or 1.0
    doc_freq = index.get("doc_freq", {})

    for document in index.get("documents", []):
        if record_id and document["record_id"] != record_id:
            continue
        chunk_id = document["chunk_id"]
        doc_len = document["document_length"] or 1
        term_freq = document["term_freq"]

        for term in query_terms:
            freq = term_freq.get(term)
            if not freq:
                continue
            term_document_freq = doc_freq.get(term, 0)
            idf = math.log(1 + (doc_count - term_document_freq + 0.5) / (term_document_freq + 0.5))
            numerator = freq * (k1 + 1)
            denominator = freq + k1 * (1 - b + b * (doc_len / avg_doc_len))
            scores[chunk_id] += idf * (numerator / denominator)

    return sorted(scores.items(), key=lambda item: item[1], reverse=True)[:top_k]
