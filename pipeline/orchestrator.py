from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed

from pipeline.config import CHUNK_ARTIFACTS_DIR, INDEX_ARTIFACTS_DIR, get_settings
from pipeline.criteria import get_criterion, list_criteria
from pipeline.models import ChunkArtifact, CriterionResult, RecordResult, utc_now_iso
from pipeline.reasoner import reason_over_evidence
from pipeline.retrieve import retrieve_evidence_for_criterion
from pipeline.storage import read_json


def _load_record_inputs(record_id: str) -> tuple[dict, dict, dict[str, ChunkArtifact]]:
    bm25_index = read_json(INDEX_ARTIFACTS_DIR / f"{record_id}.bm25.json")
    vector_index = read_json(INDEX_ARTIFACTS_DIR / f"{record_id}.vector.json")
    chunk_payload = read_json(CHUNK_ARTIFACTS_DIR / f"{record_id}.json")
    chunks = [ChunkArtifact.from_dict(chunk) for chunk in chunk_payload.get("chunks", [])]
    chunks_by_id = {chunk.chunk_id: chunk for chunk in chunks}
    return bm25_index, vector_index, chunks_by_id


def _run_one_criterion(
    *,
    record_id: str,
    criterion_id: str,
    bm25_index: dict,
    vector_index: dict,
    chunks_by_id: dict[str, ChunkArtifact],
    use_mock: bool,
) -> CriterionResult:
    criterion = get_criterion(criterion_id)
    bundle = retrieve_evidence_for_criterion(
        record_id=record_id,
        criterion_id=criterion.criterion_id,
        bm25_index=bm25_index,
        vector_index=vector_index,
        chunks_by_id=chunks_by_id,
    )
    return reason_over_evidence(
        record_id=record_id,
        criterion=criterion,
        bundle=bundle,
        use_mock=use_mock,
    )


def run_phase2_for_record(record_id: str, *, use_mock: bool = False) -> RecordResult:
    settings = get_settings()
    bm25_index, vector_index, chunks_by_id = _load_record_inputs(record_id)
    criteria = sorted(
        list_criteria(),
        key=lambda criterion: criterion.criterion_code or criterion.criterion_id,
    )

    results_by_id: dict[str, CriterionResult] = {}
    max_workers = min(settings.criterion_parallelism, len(criteria)) or 1

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_map = {
            executor.submit(
                _run_one_criterion,
                record_id=record_id,
                criterion_id=criterion.criterion_id,
                bm25_index=bm25_index,
                vector_index=vector_index,
                chunks_by_id=chunks_by_id,
                use_mock=use_mock,
            ): criterion.criterion_id
            for criterion in criteria
        }

        for future in as_completed(future_map):
            criterion_id = future_map[future]
            try:
                results_by_id[criterion_id] = future.result()
            except Exception as exc:
                criterion = get_criterion(criterion_id)
                results_by_id[criterion_id] = CriterionResult(
                    record_id=record_id,
                    criterion_id=criterion.criterion_id,
                    criterion_code=criterion.criterion_code,
                    criterion_name=criterion.name,
                    agent_name=criterion.agent_name,
                    status="inconclusive",
                    rationale="The criterion runner failed before reaching a decision.",
                    cited_chunk_ids=[],
                    cited_page_numbers=[],
                    missing_expected_evidence=criterion.required_evidence_types,
                    retrieval_queries=[],
                    retrieved_chunk_count=0,
                    regulatory_anchor=criterion.regulatory_anchor,
                    error=str(exc),
                )

    ordered_results = [results_by_id[criterion.criterion_id] for criterion in criteria]
    summary = {
        "met_count": sum(result.status == "met" for result in ordered_results),
        "not_met_count": sum(result.status == "not_met" for result in ordered_results),
        "inconclusive_count": sum(result.status == "inconclusive" for result in ordered_results),
        "met_criteria": [
            result.criterion_code or result.criterion_id
            for result in ordered_results
            if result.status == "met"
        ],
    }

    return RecordResult(
        record_id=record_id,
        run_at=utc_now_iso(),
        reasoning_model=settings.reasoning_model if not use_mock else "mock",
        summary=summary,
        criteria_results=ordered_results,
    )
