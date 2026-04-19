from __future__ import annotations

from pathlib import Path
import re

import fitz

from pipeline.config import get_settings
from pipeline.models import ExtractionQuality, PageArtifact, RecordArtifact, utc_now_iso


WHITESPACE_RE = re.compile(r"[ \t]+")
BLANK_LINE_RE = re.compile(r"\n{3,}")


def make_record_id(source_path: Path) -> str:
    return source_path.stem.lower().replace(" ", "_")


def clean_ocr_text(text: str) -> str:
    text = text.replace("\r\n", "\n")
    text = WHITESPACE_RE.sub(" ", text)
    text = BLANK_LINE_RE.sub("\n\n", text)
    return text.strip()


def extract_record_artifact(source_path: Path) -> RecordArtifact:
    settings = get_settings()
    document = fitz.open(source_path)
    pages: list[PageArtifact] = []
    full_text_parts: list[str] = []
    missing_page_text: list[int] = []
    page_confidences: list[float] = []
    extraction_notes: list[str] = []

    for page_index, page in enumerate(document, start=1):
        extraction_method = "ocr"
        try:
            textpage = page.get_textpage_ocr(language="eng", dpi=200)
            raw_text = page.get_text(textpage=textpage)
        except Exception:
            raw_text = page.get_text("text")
            extraction_method = "native_text_fallback"
            extraction_notes.append(f"Page {page_index}: OCR unavailable, used native text extraction fallback.")
        clean_text = clean_ocr_text(raw_text)
        confidence = 1.0 if clean_text else 0.0

        if not clean_text:
            missing_page_text.append(page_index)

        page_artifact = PageArtifact(
            page_number=page_index,
            raw_text=raw_text,
            clean_text=clean_text,
            ocr_confidence=confidence,
        )
        pages.append(
            PageArtifact(
                page_number=page_artifact.page_number,
                raw_text=page_artifact.raw_text,
                clean_text=page_artifact.clean_text,
                ocr_confidence=page_artifact.ocr_confidence,
            )
        )
        full_text_parts.append(clean_text)
        page_confidences.append(confidence)

    overall_confidence = sum(page_confidences) / len(page_confidences) if page_confidences else 0.0
    parse_warnings: list[str] = []
    if missing_page_text:
        parse_warnings.append(f"Missing extracted text on pages: {missing_page_text}")

    return RecordArtifact(
        record_id=make_record_id(source_path),
        source_file_path=str(source_path.relative_to(source_path.parent.parent.parent))
        if source_path.is_absolute()
        else str(source_path),
        source_file_type=source_path.suffix.lstrip(".").lower(),
        page_count=len(pages),
        ocr_strategy="ocr_first",
        ocr_engine=settings.ocr_engine,
        ingested_at=utc_now_iso(),
        full_text="\n\n".join(part for part in full_text_parts if part),
        pages=pages,
        parse_warnings=parse_warnings,
        extraction_quality=ExtractionQuality(
            ocr_confidence=overall_confidence,
            missing_page_text=missing_page_text,
            notes=extraction_notes,
        ),
    )
