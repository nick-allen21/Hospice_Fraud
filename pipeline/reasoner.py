from __future__ import annotations

import json
import os
from typing import Any

from openai import OpenAI  # pyright: ignore[reportMissingImports]

from pipeline.config import get_settings, load_env_file
from pipeline.models import Criterion, CriterionResult, EvidenceBundle, RetrievedChunk


def _build_evidence_text(chunks: list[RetrievedChunk]) -> str:
    lines: list[str] = []
    for chunk in chunks:
        lines.append(
            "\n".join(
                [
                    f"chunk_id: {chunk.chunk_id}",
                    f"pages: {chunk.page_start}-{chunk.page_end}",
                    f"document_type: {chunk.document_type or 'unknown'}",
                    f"section_title: {chunk.section_title or 'unknown'}",
                    f"retrieval_sources: {', '.join(chunk.retrieval_sources)}",
                    f"text: {chunk.text}",
                ]
            )
        )
    return "\n\n---\n\n".join(lines)


def _expected_missing_evidence(criterion: Criterion, bundle: EvidenceBundle) -> list[str]:
    present_document_types = {
        chunk.document_type for chunk in bundle.retrieved_chunks if chunk.document_type
    }
    return [
        evidence_type
        for evidence_type in criterion.required_evidence_types
        if evidence_type not in present_document_types
    ]


def _sanitize_result(
    *,
    record_id: str,
    criterion: Criterion,
    bundle: EvidenceBundle,
    payload: dict[str, Any],
    error: str | None = None,
) -> CriterionResult:
    allowed_chunk_ids = {chunk.chunk_id: chunk for chunk in bundle.retrieved_chunks}
    cited_chunk_ids = [
        str(chunk_id)
        for chunk_id in payload.get("cited_chunk_ids", [])
        if str(chunk_id) in allowed_chunk_ids
    ]
    if not cited_chunk_ids:
        cited_chunk_ids = [chunk.chunk_id for chunk in bundle.retrieved_chunks[:3]]

    cited_page_numbers = sorted(
        {
            page_number
            for chunk_id in cited_chunk_ids
            for page_number in range(
                allowed_chunk_ids[chunk_id].page_start,
                allowed_chunk_ids[chunk_id].page_end + 1,
            )
        }
    )

    status = str(payload.get("status", "inconclusive")).strip().lower()
    if status not in {"met", "not_met", "inconclusive"}:
        status = "inconclusive"

    missing_expected_evidence = [
        str(item).strip()
        for item in payload.get("missing_expected_evidence", [])
        if str(item).strip()
    ]
    if not missing_expected_evidence:
        missing_expected_evidence = _expected_missing_evidence(criterion, bundle)

    rationale = str(payload.get("rationale", "")).strip()
    if not rationale:
        rationale = "No rationale returned by the adjudication layer."

    return CriterionResult(
        record_id=record_id,
        criterion_id=criterion.criterion_id,
        criterion_code=criterion.criterion_code,
        criterion_name=criterion.name,
        agent_name=criterion.agent_name,
        status=status,
        rationale=rationale,
        cited_chunk_ids=cited_chunk_ids,
        cited_page_numbers=cited_page_numbers,
        missing_expected_evidence=missing_expected_evidence,
        retrieval_queries=bundle.retrieval_queries,
        retrieved_chunk_count=len(bundle.retrieved_chunks),
        regulatory_anchor=criterion.regulatory_anchor,
        error=error,
    )


def _mock_reason(
    *,
    record_id: str,
    criterion: Criterion,
    bundle: EvidenceBundle,
    note: str | None = None,
) -> CriterionResult:
    missing_expected_evidence = _expected_missing_evidence(criterion, bundle)
    top_chunks = bundle.retrieved_chunks[:3]
    rationale_parts = [
        "Returned a fallback inconclusive result because live adjudication was not available."
    ]
    if top_chunks:
        rationale_parts.append(
            f"Retrieved {len(bundle.retrieved_chunks)} chunks for review; top support came from {', '.join(chunk.chunk_id for chunk in top_chunks)}."
        )
    else:
        rationale_parts.append("No evidence chunks were retrieved for this criterion.")
    if note:
        rationale_parts.append(note)

    return CriterionResult(
        record_id=record_id,
        criterion_id=criterion.criterion_id,
        criterion_code=criterion.criterion_code,
        criterion_name=criterion.name,
        agent_name=criterion.agent_name,
        status="inconclusive",
        rationale=" ".join(rationale_parts),
        cited_chunk_ids=[chunk.chunk_id for chunk in top_chunks],
        cited_page_numbers=sorted(
            {
                page_number
                for chunk in top_chunks
                for page_number in range(chunk.page_start, chunk.page_end + 1)
            }
        ),
        missing_expected_evidence=missing_expected_evidence,
        retrieval_queries=bundle.retrieval_queries,
        retrieved_chunk_count=len(bundle.retrieved_chunks),
        regulatory_anchor=criterion.regulatory_anchor,
        error=note,
    )


def _get_reasoning_client() -> OpenAI | None:
    load_env_file()
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    return OpenAI(api_key=api_key)


def reason_over_evidence(
    *,
    record_id: str,
    criterion: Criterion,
    bundle: EvidenceBundle,
    use_mock: bool = False,
) -> CriterionResult:
    if use_mock:
        return _mock_reason(
            record_id=record_id,
            criterion=criterion,
            bundle=bundle,
            note="Mock mode was explicitly requested.",
        )

    client = _get_reasoning_client()
    if client is None:
        return _mock_reason(
            record_id=record_id,
            criterion=criterion,
            bundle=bundle,
            note="OPENAI_API_KEY is not configured, so no live adjudication was attempted.",
        )

    settings = get_settings()
    evidence_text = _build_evidence_text(bundle.retrieved_chunks)
    system_prompt = (
        "You are a hospice fraud review agent. "
        "Decide only from the provided evidence bundle. "
        "Do not assume facts not present in the evidence. "
        "The status must refer to whether the FRAUD CRITERION is established, not whether care requirements were satisfied. "
        "Return strict JSON with keys: status, rationale, cited_chunk_ids, missing_expected_evidence. "
        "Return JSON only, on a single line, with no markdown fences or commentary."
    )
    user_prompt = "\n\n".join(
        [
            f"Criterion code: {criterion.criterion_code or criterion.criterion_id}",
            f"Criterion name: {criterion.name}",
            f"Agent name: {criterion.agent_name or 'criterion_agent'}",
            f"Objective: {criterion.objective}",
            f"Decision question: {criterion.decision_question}",
            f"Regulatory anchor: {criterion.regulatory_anchor}",
            f"Required evidence types: {', '.join(criterion.required_evidence_types)}",
            f"Reasoning notes: {' | '.join(criterion.decision_prompt_notes) if criterion.decision_prompt_notes else 'None'}",
            "Status semantics:",
            "- met: the fraud criterion named above is established by the evidence bundle.",
            "- not_met: the evidence indicates the fraud criterion is not present.",
            "- inconclusive: the evidence bundle is missing key support or is too ambiguous to decide.",
            "Important mapping examples:",
            "- If the criterion is 'Missing or non-compliant face-to-face at BP3+' and the chart shows the required face-to-face is missing, return met.",
            "- If the criterion is 'Primary diagnosis fails LCD eligibility thresholds' and the chart shows the LCD thresholds are satisfied, return not_met.",
            "- If the criterion is 'Invalid or missing CTI' and the chart shows a valid CTI for all relevant periods, return not_met.",
            "Use only chunk ids from the evidence bundle when citing support.",
            "If the evidence is weak or incomplete, return inconclusive.",
            f"Evidence bundle:\n{evidence_text}",
        ]
    )

    try:
        response = client.responses.create(
            model=settings.reasoning_model,
            input=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        response_text = response.output_text.strip()
        payload = json.loads(response_text)
        return _sanitize_result(
            record_id=record_id,
            criterion=criterion,
            bundle=bundle,
            payload=payload,
        )
    except Exception as exc:
        return _mock_reason(
            record_id=record_id,
            criterion=criterion,
            bundle=bundle,
            note=f"Live adjudication failed: {exc}",
        )
