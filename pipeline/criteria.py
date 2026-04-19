from __future__ import annotations

from functools import lru_cache
from typing import Any

from pipeline.config import REPO_ROOT
from pipeline.models import Criterion
from pipeline.storage import read_json

CRITERION_REGISTRY_PATH = REPO_ROOT / "pipeline" / "criterion_agents.json"
REQUIRED_CRITERION_FIELDS = (
    "criterion_id",
    "criterion_code",
    "name",
    "agent_name",
    "category",
    "decision_type",
    "objective",
    "decision_question",
    "natural_language_justification",
    "keywords",
    "suggested_queries",
    "required_evidence_types",
    "regulatory_anchor",
)


def _validate_payload(payload: dict[str, Any]) -> list[dict[str, Any]]:
    criteria = payload.get("criteria")
    if not isinstance(criteria, list):
        raise ValueError("criterion registry must contain a top-level 'criteria' list")

    seen_ids: set[str] = set()
    seen_codes: set[str] = set()
    for entry in criteria:
        if not isinstance(entry, dict):
            raise ValueError("each criterion registry entry must be a JSON object")

        missing_fields = [field_name for field_name in REQUIRED_CRITERION_FIELDS if field_name not in entry]
        if missing_fields:
            raise ValueError(f"criterion registry entry is missing required fields: {', '.join(missing_fields)}")

        criterion_id = str(entry["criterion_id"]).strip()
        criterion_code = str(entry["criterion_code"]).strip().lower()
        if criterion_id in seen_ids:
            raise ValueError(f"duplicate criterion_id in registry: {criterion_id}")
        if criterion_code in seen_codes:
            raise ValueError(f"duplicate criterion_code in registry: {entry['criterion_code']}")
        seen_ids.add(criterion_id)
        seen_codes.add(criterion_code)

    return criteria


def _criterion_from_payload(payload: dict[str, Any]) -> Criterion:
    return Criterion(
        criterion_id=payload["criterion_id"],
        criterion_code=payload.get("criterion_code"),
        name=payload["name"],
        category=payload["category"],
        decision_question=payload["decision_question"],
        decision_type=payload["decision_type"],
        regulatory_anchor=payload["regulatory_anchor"],
        suggested_queries=payload.get("suggested_queries", []),
        required_evidence_types=payload.get("required_evidence_types", []),
        agent_name=payload.get("agent_name"),
        objective=payload.get("objective", ""),
        natural_language_justification=payload.get("natural_language_justification", ""),
        keywords=payload.get("keywords", []),
        decision_prompt_notes=payload.get("decision_prompt_notes", []),
        negative_queries=payload.get("negative_queries", []),
        supporting_authority_refs=payload.get("supporting_authority_refs", []),
        preferred_chunk_count=payload.get("preferred_chunk_count"),
    )


@lru_cache(maxsize=1)
def _criterion_registry() -> tuple[dict[str, Criterion], dict[str, str]]:
    payload = read_json(CRITERION_REGISTRY_PATH)
    entries = _validate_payload(payload)
    criteria: dict[str, Criterion] = {}
    aliases: dict[str, str] = {}

    for entry in entries:
        criterion = _criterion_from_payload(entry)
        criteria[criterion.criterion_id] = criterion

        if criterion.criterion_code:
            aliases[criterion.criterion_code.lower()] = criterion.criterion_id

    return criteria, aliases


def get_criterion(criterion_id: str) -> Criterion:
    criteria, aliases = _criterion_registry()
    lookup_id = aliases.get(criterion_id.lower(), criterion_id)
    return criteria[lookup_id]


def list_criteria() -> list[Criterion]:
    criteria, _aliases = _criterion_registry()
    return list(criteria.values())
