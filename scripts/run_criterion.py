from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.config import CHUNK_ARTIFACTS_DIR, INDEX_ARTIFACTS_DIR
from pipeline.models import ChunkArtifact
from pipeline.retrieve import retrieve_evidence_for_criterion
from pipeline.storage import read_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run one criterion against one record.")
    parser.add_argument("record_id", help="Record id, e.g. case6_nakamura_cti")
    parser.add_argument(
        "criterion_id",
        help="Criterion id or code, e.g. c02_missing_or_noncompliant_f2f_bp3 or C-02",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    bm25_index = read_json(INDEX_ARTIFACTS_DIR / f"{args.record_id}.bm25.json")
    vector_index = read_json(INDEX_ARTIFACTS_DIR / f"{args.record_id}.vector.json")
    chunk_payload = read_json(CHUNK_ARTIFACTS_DIR / f"{args.record_id}.json")
    chunks = [ChunkArtifact.from_dict(chunk) for chunk in chunk_payload.get("chunks", [])]
    chunks_by_id = {chunk.chunk_id: chunk for chunk in chunks}

    bundle = retrieve_evidence_for_criterion(
        record_id=args.record_id,
        criterion_id=args.criterion_id,
        bm25_index=bm25_index,
        vector_index=vector_index,
        chunks_by_id=chunks_by_id,
    )
    print(json.dumps(bundle.to_dict(), indent=2))


if __name__ == "__main__":
    main()
