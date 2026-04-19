from __future__ import annotations

from dataclasses import dataclass
import math
import re

from pipeline.anchors import extract_chunk_anchors
from pipeline.config import Settings
from pipeline.models import ChunkArtifact, PageArtifact, Provenance, RecordArtifact, SectionRef


HEADER_WORD_RE = re.compile(r"[A-Z][A-Z0-9/&()\- ]{3,}")
DATE_RE = re.compile(r"\b(?:[A-Z][a-z]+ \d{1,2}, \d{4}|\d{1,2}/\d{1,2}/\d{2,4}|\d{4}-\d{2}-\d{2})\b")
DOCTOR_RE = re.compile(r"(Dr\.\s+[A-Z][A-Za-z.\- ]+)")


@dataclass
class SectionCandidate:
    title: str
    lines: list[str]
    page_start: int
    page_end: int


def estimate_tokens(text: str) -> int:
    return max(1, math.ceil(len(text.split()) * 1.3))


def normalize_title(title: str) -> str:
    return title.strip().replace("—", "-")


def is_section_header(line: str) -> bool:
    stripped = line.strip()
    if len(stripped) < 4 or len(stripped) > 120:
        return False
    if not HEADER_WORD_RE.fullmatch(stripped):
        return False
    raw_tokens = [token for token in re.split(r"\s+", stripped) if token]
    alpha_tokens = [
        re.sub(r"[^A-Za-z]", "", token)
        for token in raw_tokens
    ]
    alpha_tokens = [token for token in alpha_tokens if len(token) >= 3]
    if len(alpha_tokens) < 2:
        return False
    alnum_chars = [char for char in stripped if char.isalnum()]
    if not alnum_chars:
        return False
    digit_ratio = sum(1 for char in alnum_chars if char.isdigit()) / len(alnum_chars)
    if digit_ratio > 0.2:
        return False
    alpha_chars = [char for char in stripped if char.isalpha()]
    if not alpha_chars:
        return False
    uppercase_ratio = sum(1 for char in alpha_chars if char.isupper()) / len(alpha_chars)
    return uppercase_ratio >= 0.8


def document_type_from_title(title: str | None) -> str | None:
    if not title:
        return None
    lowered = title.lower()
    mapping = {
        "cti": ("terminal illness", "cti"),
        "recertification": ("recertification",),
        "face_to_face": ("face-to-face", "face to face"),
        "lab_section": ("laboratory", "labs", "lab"),
        "medication_section": ("medication", "medications"),
        "admission_h_and_p": ("history & physical", "admission history", "physical examination"),
        "discharge_summary": ("discharge", "expired"),
        "care_plan": ("care plan", "plan of care"),
        "visit_note": ("visit",),
    }
    for label, terms in mapping.items():
        if any(term in lowered for term in terms):
            return label
    return "other"


def build_sections(pages: list[PageArtifact]) -> list[SectionCandidate]:
    sections: list[SectionCandidate] = []
    current: SectionCandidate | None = None

    for page in pages:
        for raw_line in page.clean_text.splitlines():
            line = raw_line.strip()
            if not line:
                continue

            if is_section_header(line):
                if current and current.lines:
                    sections.append(current)
                current = SectionCandidate(
                    title=normalize_title(line),
                    lines=[],
                    page_start=page.page_number,
                    page_end=page.page_number,
                )
                continue

            if current is None:
                current = SectionCandidate(
                    title="DOCUMENT_START",
                    lines=[],
                    page_start=page.page_number,
                    page_end=page.page_number,
                )

            current.page_end = page.page_number
            current.lines.append(line)

    if current and current.lines:
        sections.append(current)
    return sections


def split_section_text(text: str, target_tokens: int, overlap_tokens: int) -> list[str]:
    words = text.split()
    if not words:
        return []

    approx_words_per_chunk = max(50, int(target_tokens / 1.3))
    overlap_words = max(10, int(overlap_tokens / 1.3))
    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = min(len(words), start + approx_words_per_chunk)
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = max(start + 1, end - overlap_words)
    return chunks


def build_chunks(record: RecordArtifact, settings: Settings) -> tuple[list[SectionRef], list[ChunkArtifact]]:
    sections = build_sections(record.pages)
    section_refs: list[SectionRef] = []
    chunks: list[ChunkArtifact] = []

    for section_index, section in enumerate(sections, start=1):
        section_id = f"{record.record_id}_section_{section_index:03d}"
        section_refs.append(
            SectionRef(
                section_id=section_id,
                title=section.title,
                page_start=section.page_start,
                page_end=section.page_end,
            )
        )
        section_text = "\n".join(section.lines).strip()
        split_texts = split_section_text(
            section_text,
            target_tokens=settings.chunk_target_tokens,
            overlap_tokens=settings.chunk_overlap_tokens,
        )
        if not split_texts:
            continue

        for chunk_index, chunk_text in enumerate(split_texts, start=1):
            chunk_id = f"{record.record_id}_chunk_{len(chunks) + 1:03d}"
            document_type = document_type_from_title(section.title)
            retrieval_hints = [hint for hint in {document_type, section.title.lower()} if hint]
            chunk = ChunkArtifact(
                chunk_id=chunk_id,
                record_id=record.record_id,
                text=chunk_text,
                clean_text=chunk_text,
                page_start=section.page_start,
                page_end=section.page_end,
                section_title=section.title,
                document_type=document_type,
                chunk_type="section_chunk" if len(split_texts) == 1 else "section_subchunk",
                char_count=len(chunk_text),
                token_estimate=estimate_tokens(chunk_text),
                dates_mentioned=DATE_RE.findall(chunk_text),
                authors_or_speakers=sorted(set(name.strip() for name in DOCTOR_RE.findall(chunk_text))),
                retrieval_hints=retrieval_hints,
                provenance=Provenance(
                    source_file_path=record.source_file_path,
                    page_numbers=list(range(section.page_start, section.page_end + 1)),
                    section_id=section_id,
                    extraction_method="section_chunker_v1",
                ),
            )
            chunk.anchor_fields = extract_chunk_anchors(chunk)
            chunks.append(chunk)

    return section_refs, chunks
