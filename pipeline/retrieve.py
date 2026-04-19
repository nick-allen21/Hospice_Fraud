from __future__ import annotations

from collections import defaultdict

from pipeline.config import get_settings
from pipeline.criteria import get_criterion
from pipeline.embed import create_embedding
from pipeline.evidence import build_evidence_bundle
from pipeline.index_bm25 import score_bm25
from pipeline.index_vector import search_vectors
from pipeline.models import ChunkArtifact, Criterion, EvidenceBundle


def build_retrieval_queries(criterion: Criterion) -> list[str]:
    queries: list[str] = []
    seen: set[str] = set()

    def add_query(value: str) -> None:
        query = value.strip()
        normalized = query.lower()
        if not query or normalized in seen:
            return
        seen.add(normalized)
        queries.append(query)

    for query in criterion.suggested_queries:
        add_query(query)

    if criterion.keywords:
        add_query(" ".join(criterion.keywords))

    add_query(criterion.objective)
    add_query(criterion.natural_language_justification)
    return queries


def reciprocal_rank_fusion(
    bm25_results: list[tuple[str, float]],
    vector_results: list[tuple[str, float]],
    *,
    criterion: Criterion,
    rrf_constant: int,
    fused_top_k: int,
    chunks_by_id: dict[str, ChunkArtifact],
) -> list[dict]:
    combined: dict[str, dict] = defaultdict(lambda: {"score": 0.0, "retrieval_sources": set()})

    for source_name, results in (("bm25", bm25_results), ("embedding", vector_results)):
        for rank, (chunk_id, _raw_score) in enumerate(results, start=1):
            combined[chunk_id]["score"] += 1.0 / (rrf_constant + rank)
            combined[chunk_id]["retrieval_sources"].add(source_name)

    reranked = []
    for chunk_id, payload in combined.items():
        chunk = chunks_by_id[chunk_id]
        metadata_bonus = 0.0
        if chunk.document_type and chunk.document_type != "other":
            metadata_bonus += 0.01
        if chunk.document_type in criterion.required_evidence_types:
            metadata_bonus += 0.03
        if chunk.section_title:
            metadata_bonus += 0.005
        reranked.append(
            {
                "chunk_id": chunk_id,
                "score": payload["score"] + metadata_bonus,
                "retrieval_sources": sorted(payload["retrieval_sources"]),
            }
        )

    reranked.sort(key=lambda item: item["score"], reverse=True)
    return reranked[:fused_top_k]


def retrieve_evidence_for_criterion(
    *,
    record_id: str,
    criterion_id: str,
    bm25_index: dict,
    vector_index: dict,
    chunks_by_id: dict[str, ChunkArtifact],
) -> EvidenceBundle:
    settings = get_settings()
    criterion = get_criterion(criterion_id)
    retrieval_queries = build_retrieval_queries(criterion)

    bm25_scores: dict[str, float] = defaultdict(float)
    vector_scores: dict[str, float] = defaultdict(float)

    for query in retrieval_queries:
        for chunk_id, score in score_bm25(
            bm25_index,
            query,
            record_id=record_id,
            top_k=settings.bm25_top_k,
        ):
            bm25_scores[chunk_id] = max(bm25_scores[chunk_id], score)

        query_embedding = create_embedding(query)
        for chunk_id, score in search_vectors(
            vector_index,
            query_embedding,
            record_id=record_id,
            top_k=settings.vector_top_k,
        ):
            vector_scores[chunk_id] = max(vector_scores[chunk_id], score)

    fused = reciprocal_rank_fusion(
        sorted(bm25_scores.items(), key=lambda item: item[1], reverse=True),
        sorted(vector_scores.items(), key=lambda item: item[1], reverse=True),
        criterion=criterion,
        rrf_constant=settings.rrf_constant,
        fused_top_k=settings.fused_top_k,
        chunks_by_id=chunks_by_id,
    )

    return build_evidence_bundle(
        record_id=record_id,
        criterion=criterion,
        retrieval_queries=retrieval_queries,
        ranked_results=fused,
        chunks_by_id=chunks_by_id,
    )
