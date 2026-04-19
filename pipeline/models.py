from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class PageArtifact:
    page_number: int
    raw_text: str
    clean_text: str
    ocr_confidence: float | None = None


@dataclass
class SectionRef:
    section_id: str
    title: str
    page_start: int
    page_end: int


@dataclass
class ExtractionQuality:
    ocr_confidence: float | None = None
    missing_page_text: list[int] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


@dataclass
class RecordArtifact:
    record_id: str
    source_file_path: str
    source_file_type: str
    page_count: int
    ocr_strategy: str
    ocr_engine: str
    ingested_at: str
    full_text: str
    pages: list[PageArtifact]
    anchor_fields: dict[str, Any] = field(default_factory=dict)
    section_index: list[SectionRef] = field(default_factory=list)
    chunk_ids: list[str] = field(default_factory=list)
    parse_warnings: list[str] = field(default_factory=list)
    extraction_quality: ExtractionQuality = field(default_factory=ExtractionQuality)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "RecordArtifact":
        return cls(
            record_id=payload["record_id"],
            source_file_path=payload["source_file_path"],
            source_file_type=payload["source_file_type"],
            page_count=payload["page_count"],
            ocr_strategy=payload["ocr_strategy"],
            ocr_engine=payload["ocr_engine"],
            ingested_at=payload["ingested_at"],
            full_text=payload["full_text"],
            pages=[PageArtifact(**page) for page in payload.get("pages", [])],
            anchor_fields=payload.get("anchor_fields", {}),
            section_index=[SectionRef(**section) for section in payload.get("section_index", [])],
            chunk_ids=payload.get("chunk_ids", []),
            parse_warnings=payload.get("parse_warnings", []),
            extraction_quality=ExtractionQuality(**payload.get("extraction_quality", {})),
        )


@dataclass
class Provenance:
    source_file_path: str
    page_numbers: list[int]
    section_id: str | None
    extraction_method: str


@dataclass
class ChunkArtifact:
    chunk_id: str
    record_id: str
    text: str
    clean_text: str
    page_start: int
    page_end: int
    section_title: str | None = None
    document_type: str | None = None
    chunk_type: str = "section_chunk"
    char_count: int = 0
    token_estimate: int = 0
    embedding_model: str | None = None
    embedding_status: str = "missing"
    embedding_text_hash: str | None = None
    anchor_fields: dict[str, Any] = field(default_factory=dict)
    dates_mentioned: list[str] = field(default_factory=list)
    authors_or_speakers: list[str] = field(default_factory=list)
    retrieval_hints: list[str] = field(default_factory=list)
    provenance: Provenance | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "ChunkArtifact":
        provenance = payload.get("provenance")
        return cls(
            chunk_id=payload["chunk_id"],
            record_id=payload["record_id"],
            text=payload["text"],
            clean_text=payload.get("clean_text", payload["text"]),
            page_start=payload["page_start"],
            page_end=payload["page_end"],
            section_title=payload.get("section_title"),
            document_type=payload.get("document_type"),
            chunk_type=payload.get("chunk_type", "section_chunk"),
            char_count=payload.get("char_count", 0),
            token_estimate=payload.get("token_estimate", 0),
            embedding_model=payload.get("embedding_model"),
            embedding_status=payload.get("embedding_status", "missing"),
            embedding_text_hash=payload.get("embedding_text_hash"),
            anchor_fields=payload.get("anchor_fields", {}),
            dates_mentioned=payload.get("dates_mentioned", []),
            authors_or_speakers=payload.get("authors_or_speakers", []),
            retrieval_hints=payload.get("retrieval_hints", []),
            provenance=Provenance(**provenance) if provenance else None,
        )


@dataclass
class Criterion:
    criterion_id: str
    criterion_code: str | None
    name: str
    category: str
    decision_question: str
    decision_type: str
    regulatory_anchor: str
    suggested_queries: list[str]
    required_evidence_types: list[str]
    agent_name: str | None = None
    objective: str = ""
    natural_language_justification: str = ""
    keywords: list[str] = field(default_factory=list)
    decision_prompt_notes: list[str] = field(default_factory=list)
    negative_queries: list[str] = field(default_factory=list)
    supporting_authority_refs: list[str] = field(default_factory=list)
    preferred_chunk_count: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RetrievedChunk:
    chunk_id: str
    score: float
    retrieval_sources: list[str]
    page_start: int
    page_end: int
    section_title: str | None
    document_type: str | None
    text: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EvidenceBundle:
    record_id: str
    criterion_id: str
    decision_question: str
    retrieval_queries: list[str]
    retrieved_chunks: list[RetrievedChunk]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CriterionResult:
    record_id: str
    criterion_id: str
    criterion_code: str | None
    criterion_name: str
    agent_name: str | None
    status: str
    rationale: str
    cited_chunk_ids: list[str]
    cited_page_numbers: list[int]
    missing_expected_evidence: list[str]
    retrieval_queries: list[str]
    retrieved_chunk_count: int
    regulatory_anchor: str
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RecordResult:
    record_id: str
    run_at: str
    reasoning_model: str
    summary: dict[str, Any]
    criteria_results: list[CriterionResult]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
