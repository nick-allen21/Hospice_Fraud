from __future__ import annotations

import argparse
from pathlib import Path

from pipeline.anchors import extract_record_anchors
from pipeline.chunking import build_chunks
from pipeline.config import CHUNK_ARTIFACTS_DIR, DATA_DIR, RECORD_ARTIFACTS_DIR, get_settings
from pipeline.ocr import extract_record_artifact
from pipeline.storage import write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ingest one record into retrieval artifacts.")
    parser.add_argument("source_pdf", nargs="?", help="Path to the source PDF.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    source_pdf = Path(args.source_pdf) if args.source_pdf else next(DATA_DIR.glob("*.pdf"))
    record = extract_record_artifact(source_pdf)
    record.anchor_fields = extract_record_anchors(record)

    sections, chunks = build_chunks(record, get_settings())
    record.section_index = sections
    record.chunk_ids = [chunk.chunk_id for chunk in chunks]

    write_json(RECORD_ARTIFACTS_DIR / f"{record.record_id}.json", record.to_dict())
    write_json(
        CHUNK_ARTIFACTS_DIR / f"{record.record_id}.json",
        {"record_id": record.record_id, "chunks": [chunk.to_dict() for chunk in chunks]},
    )

    print(f"Ingested {record.record_id}: {len(record.pages)} pages, {len(chunks)} chunks")


if __name__ == "__main__":
    main()
