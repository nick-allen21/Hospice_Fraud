from __future__ import annotations

from pipeline.models import ChunkArtifact, Criterion, EvidenceBundle, RetrievedChunk


def build_evidence_bundle(
    *,
    record_id: str,
    criterion: Criterion,
    retrieval_queries: list[str],
    ranked_results: list[dict],
    chunks_by_id: dict[str, ChunkArtifact],
) -> EvidenceBundle:
    retrieved_chunks: list[RetrievedChunk] = []
    for result in ranked_results:
        chunk = chunks_by_id[result["chunk_id"]]
        retrieved_chunks.append(
            RetrievedChunk(
                chunk_id=chunk.chunk_id,
                score=result["score"],
                retrieval_sources=result["retrieval_sources"],
                page_start=chunk.page_start,
                page_end=chunk.page_end,
                section_title=chunk.section_title,
                document_type=chunk.document_type,
                text=chunk.text,
            )
        )

    return EvidenceBundle(
        record_id=record_id,
        criterion_id=criterion.criterion_id,
        decision_question=criterion.decision_question,
        retrieval_queries=retrieval_queries,
        retrieved_chunks=retrieved_chunks,
    )
