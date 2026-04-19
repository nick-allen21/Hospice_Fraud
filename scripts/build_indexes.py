from __future__ import annotations

import argparse
from pathlib import Path

from pipeline.config import CHUNK_ARTIFACTS_DIR, INDEX_ARTIFACTS_DIR
from pipeline.embed import embed_chunks
from pipeline.index_bm25 import build_bm25_index
from pipeline.models import ChunkArtifact
from pipeline.storage import read_json, write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build BM25 and vector indexes from chunk artifacts.")
    parser.add_argument("--record-id", help="Optional record id to index.")
    return parser.parse_args()


def load_chunks(record_id: str | None = None) -> list[ChunkArtifact]:
    chunk_files = [CHUNK_ARTIFACTS_DIR / f"{record_id}.json"] if record_id else sorted(CHUNK_ARTIFACTS_DIR.glob("*.json"))
    chunks: list[ChunkArtifact] = []
    for path in chunk_files:
        if not path.exists():
            continue
        payload = read_json(path)
        chunks.extend(ChunkArtifact.from_dict(chunk) for chunk in payload.get("chunks", []))
    return chunks


def main() -> None:
    args = parse_args()
    chunks = load_chunks(args.record_id)
    if not chunks:
        raise SystemExit("No chunks found. Run scripts/ingest_record.py first.")

    record_id = args.record_id or chunks[0].record_id
    existing_vector_index_path = INDEX_ARTIFACTS_DIR / f"{record_id}.vector.json"
    existing_vectors = read_json(existing_vector_index_path) if existing_vector_index_path.exists() else {}

    vector_index = embed_chunks(chunks, existing_vectors=existing_vectors)
    bm25_index = build_bm25_index(chunks)

    write_json(INDEX_ARTIFACTS_DIR / f"{record_id}.bm25.json", bm25_index)
    write_json(existing_vector_index_path, vector_index)
    write_json(
        CHUNK_ARTIFACTS_DIR / f"{record_id}.json",
        {"record_id": record_id, "chunks": [chunk.to_dict() for chunk in chunks]},
    )

    print(f"Built indexes for {record_id}: {len(chunks)} chunks")


if __name__ == "__main__":
    main()
