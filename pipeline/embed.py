from __future__ import annotations

import hashlib
import os
from typing import Iterable

from openai import OpenAI

from pipeline.config import get_settings, load_env_file
from pipeline.models import ChunkArtifact


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def get_embedding_client() -> OpenAI:
    load_env_file()
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is required for embedding generation.")
    return OpenAI(api_key=api_key)


def create_embedding(text: str) -> list[float]:
    settings = get_settings()
    client = get_embedding_client()
    response = client.embeddings.create(model=settings.embedding_model, input=text)
    return list(response.data[0].embedding)


def embed_chunks(chunks: Iterable[ChunkArtifact], existing_vectors: dict[str, dict] | None = None) -> dict[str, dict]:
    settings = get_settings()
    vector_payload: dict[str, dict] = existing_vectors.copy() if existing_vectors else {}

    for chunk in chunks:
        chunk_hash = text_hash(chunk.clean_text)
        existing = vector_payload.get(chunk.chunk_id)
        if existing and existing.get("text_hash") == chunk_hash:
            chunk.embedding_model = settings.embedding_model
            chunk.embedding_status = "created"
            chunk.embedding_text_hash = chunk_hash
            continue

        embedding = create_embedding(chunk.clean_text)
        vector_payload[chunk.chunk_id] = {
            "record_id": chunk.record_id,
            "embedding_model": settings.embedding_model,
            "text_hash": chunk_hash,
            "vector": embedding,
        }
        chunk.embedding_model = settings.embedding_model
        chunk.embedding_status = "created"
        chunk.embedding_text_hash = chunk_hash

    return vector_payload
