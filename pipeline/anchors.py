from __future__ import annotations

import re

from pipeline.models import ChunkArtifact, RecordArtifact


DATE_VALUE = r"([A-Z][a-z]+ \d{1,2}, \d{4}|\d{1,2}/\d{1,2}/\d{2,4}|\d{4}-\d{2}-\d{2})"


def _search(pattern: str, text: str, flags: int = 0) -> str | None:
    match = re.search(pattern, text, flags)
    if not match:
        return None
    return match.group(1).strip()


def extract_record_anchors(record: RecordArtifact) -> dict[str, str]:
    text = record.full_text
    anchors: dict[str, str] = {}

    patient_name = _search(r"Patient Name:\s*(.+)", text)
    if patient_name:
        anchors["patient_name"] = patient_name

    date_of_birth = _search(r"Date of Birth:\s*" + DATE_VALUE, text)
    if date_of_birth:
        anchors["date_of_birth"] = date_of_birth

    admission_date = _search(r"Admission Date:\s*" + DATE_VALUE, text)
    if admission_date:
        anchors["admission_date"] = admission_date

    hospice_agency_name = next((line.strip() for line in text.splitlines() if line.strip().isupper()), None)
    if hospice_agency_name:
        anchors["hospice_agency_name"] = hospice_agency_name.title()

    principal_diagnosis = _search(r"Principal Diagnosis(?: \(ICD-10\))?:\s*(.+)", text)
    if principal_diagnosis:
        anchors["principal_diagnosis"] = principal_diagnosis

    return anchors


def extract_chunk_anchors(chunk: ChunkArtifact) -> dict[str, object]:
    anchors: dict[str, object] = {}
    text = chunk.text

    benefit_period = _search(r"Benefit Period:\s*([^\n]+)", text)
    if benefit_period:
        anchors["benefit_period"] = benefit_period

    signature_dates = re.findall(r"Date Signed:\s*" + DATE_VALUE, text)
    if signature_dates:
        anchors["signature_dates"] = signature_dates

    signer_names = re.findall(r"(Dr\.\s+[A-Z][A-Za-z.\- ]+)", text)
    if signer_names:
        anchors["signer_names"] = sorted(set(name.strip() for name in signer_names))

    signer_roles = []
    for role in ("Attending Physician", "Hospice Medical Director", "Certifying Physician"):
        if role in text:
            signer_roles.append(role)
    if signer_roles:
        anchors["signer_roles"] = signer_roles

    return anchors
