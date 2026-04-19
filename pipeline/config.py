from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "Data" / "records"
ARTIFACTS_DIR = REPO_ROOT / "artifacts"
RECORD_ARTIFACTS_DIR = ARTIFACTS_DIR / "records"
CHUNK_ARTIFACTS_DIR = ARTIFACTS_DIR / "chunks"
INDEX_ARTIFACTS_DIR = ARTIFACTS_DIR / "indexes"
RESULTS_DIR = REPO_ROOT / "results"
ENV_PATH = REPO_ROOT / ".env"


def load_env_file(env_path: Path = ENV_PATH) -> None:
    """Load simple KEY=VALUE pairs from a local .env file."""

    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


@dataclass(frozen=True)
class Settings:
    ocr_engine: str = "pymupdf_text_extraction"
    embedding_model: str = "text-embedding-ada-002"
    reasoning_model: str = "o4-mini"
    chunk_target_tokens: int = 500
    chunk_overlap_tokens: int = 80
    bm25_top_k: int = 20
    vector_top_k: int = 25
    fused_top_k: int = 10
    rrf_constant: int = 60
    criterion_parallelism: int = 10


def get_settings() -> Settings:
    load_env_file()
    return Settings(
        ocr_engine=os.getenv("OCR_ENGINE", "pymupdf_text_extraction"),
        embedding_model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-ada-002"),
        reasoning_model=os.getenv("OPENAI_REASONING_MODEL", "o4-mini"),
        chunk_target_tokens=int(os.getenv("CHUNK_TARGET_TOKENS", "500")),
        chunk_overlap_tokens=int(os.getenv("CHUNK_OVERLAP_TOKENS", "80")),
        bm25_top_k=int(os.getenv("BM25_TOP_K", "20")),
        vector_top_k=int(os.getenv("VECTOR_TOP_K", "25")),
        fused_top_k=int(os.getenv("FUSED_TOP_K", "10")),
        rrf_constant=int(os.getenv("RRF_CONSTANT", "60")),
        criterion_parallelism=int(os.getenv("CRITERION_PARALLELISM", "10")),
    )
