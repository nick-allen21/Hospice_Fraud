# Phase 1 Retrieval Spec

This document defines the retrieval-first ingestion contract for hospice fraud review.

The system no longer aims to fully normalize a medical record into a clinical JSON schema. Instead, it converts each record into searchable free text using OCR-first extraction, preserves light metadata and provenance, creates embeddings for final chunks, and uses hybrid retrieval at decision time to assemble the evidence relevant to a fraud criterion.

## Goal

Given a hospice medical record, produce a retrieval-ready artifact that:

- extracts text with OCR before chunking and embedding generation
- preserves the full text of the chart
- keeps page and section provenance
- splits the chart into search-friendly chunks
- stores light anchor metadata that improves retrieval and auditability
- supports BM25 plus semantic retrieval for criterion-specific reasoning
- creates and stores embeddings for each retrievable chunk

## Retrieval Artifact Contract

Each parsed record should produce one record artifact and many chunk artifacts.

### Record Artifact

The record artifact is the canonical representation of one source packet.

```json
{
  "record_id": "case6_nakamura_cti",
  "source_file_path": "Data/records/case6_nakamura_cti.pdf",
  "source_file_type": "pdf",
  "page_count": 20,
  "ocr_strategy": "ocr_first",
  "ocr_engine": "selected_ocr_engine",
  "ingested_at": "2026-04-19T17:00:00Z",
  "full_text": "...full chart text...",
  "pages": [
    {
      "page_number": 1,
      "raw_text": "...page text..."
    }
  ],
  "anchor_fields": {
    "patient_name": "Henry Takeshi Nakamura",
    "date_of_birth": "1955-04-14",
    "admission_date": "2025-08-18",
    "hospice_agency_name": "Pacific Harbor Hospice",
    "principal_diagnosis": "Alcoholic cirrhosis of liver without ascites"
  },
  "section_index": [
    {
      "section_id": "cert_terminal_illness",
      "title": "CERTIFICATE OF TERMINAL ILLNESS (CTI)",
      "page_start": 5,
      "page_end": 6
    }
  ],
  "chunk_ids": [
    "case6_nakamura_cti_chunk_001"
  ],
  "parse_warnings": [],
  "extraction_quality": {
    "ocr_confidence": 0.98,
    "missing_page_text": [],
    "notes": []
  }
}
```

### Chunk Artifact

The chunk artifact is the unit of retrieval and citation.

```json
{
  "chunk_id": "case6_nakamura_cti_chunk_001",
  "record_id": "case6_nakamura_cti",
  "text": "CERTIFICATE OF TERMINAL ILLNESS (CTI)...",
  "clean_text": "CERTIFICATE OF TERMINAL ILLNESS (CTI)...",
  "page_start": 5,
  "page_end": 6,
  "section_title": "CERTIFICATE OF TERMINAL ILLNESS (CTI)",
  "document_type": "cti",
  "chunk_type": "section_chunk",
  "char_count": 1842,
  "token_estimate": 430,
  "embedding_model": "openai-ada",
  "embedding_status": "created",
  "anchor_fields": {
    "benefit_period": 1,
    "signer_names": [
      "Dr. Kevin Park",
      "Dr. Linda Okonkwo"
    ],
    "signature_dates": [
      "2025-08-18"
    ]
  },
  "dates_mentioned": [
    "2025-08-18"
  ],
  "authors_or_speakers": [
    "Dr. Kevin Park",
    "Dr. Linda Okonkwo"
  ],
  "retrieval_hints": [
    "cti",
    "certification",
    "terminal illness",
    "signed"
  ],
  "provenance": {
    "source_file_path": "Data/records/case6_nakamura_cti.pdf",
    "page_numbers": [
      5,
      6
    ],
    "section_id": "cert_terminal_illness",
    "extraction_method": "section_chunker_v1"
  }
}
```

## Required Fields

These fields are required for every record artifact:

- `record_id`
- `source_file_path`
- `source_file_type`
- `page_count`
- `full_text`
- `pages[]`
- `chunk_ids[]`
- `parse_warnings[]`
- `extraction_quality`

These fields are required for every chunk artifact:

- `chunk_id`
- `record_id`
- `text`
- `page_start`
- `page_end`
- `char_count`
- `token_estimate`
- `provenance`

These fields should be present whenever they can be extracted cheaply and reliably:

- `section_title`
- `document_type`
- `chunk_type`
- `anchor_fields`
- `dates_mentioned`
- `authors_or_speakers`
- `retrieval_hints`

These fields should be present once embedding generation runs:

- `embedding_model`
- `embedding_status`
- stored vector in the embedding index keyed by `chunk_id`

## Anchor Extraction Policy

We keep a very small set of extracted anchor fields. They are not the main storage layer and should never become a hidden normalized schema.

Allowed v1 anchor fields:

- patient name
- date of birth
- admission date
- benefit period when explicitly labeled
- signer names
- signer roles
- signature dates
- hospice agency name
- principal diagnosis when explicitly labeled

Rules:

- only extract fields that are explicitly present in the text
- preserve the raw source phrasing when possible
- do not infer clinical facts that are not clearly stated
- every extracted anchor field should be traceable to a page or chunk

## Page and Provenance Preservation

Every retrieval result must be auditable. Provenance is required from day one.

Minimum provenance requirements:

- file path
- page number or page range
- section title if known
- chunk id
- extraction method

Nice to have later:

- character offsets
- bounding boxes from OCR
- exact text spans

## Chunking Strategy

Use a section-aware chunker instead of naive fixed windows alone.

### Preferred order of operations

1. Run OCR on the source packet and preserve page-level raw text.
2. Clean OCR output into retrieval-safe text while preserving page boundaries.
3. Detect section headers where possible.
4. Build section-level chunks first.
5. If a section is too large, split it into overlapping sub-chunks.
6. If no sections are detectable, fall back to page-local sliding windows.

### OCR policy

OCR happens before chunking and before any embedding calculation.

v1 requirements:

- every source document is passed through the OCR pipeline, even if it may already contain embedded text
- preserve raw OCR text per page
- allow a cleaned text representation for chunking and retrieval
- track OCR confidence and parse warnings separately from retrieval quality
- keep the OCR choice explicit in record metadata

### v1 chunking rules

- target chunk size: about 300 to 700 tokens
- overlap: about 50 to 120 tokens
- never merge text across distant pages just to hit a size target
- keep tables, signatures, and short labeled forms intact when possible
- preserve section-local meaning over perfectly even chunk sizes

### Recommended document type labels

Use coarse document types only:

- `admission_h_and_p`
- `cti`
- `recertification`
- `face_to_face`
- `visit_note`
- `care_plan`
- `lab_section`
- `medication_section`
- `discharge_summary`
- `other`

## Criteria Library Contract

Each fraud criterion should live in a small structured library. The criteria library defines what question we are asking and how retrieval should search for the evidence.

```json
{
  "criterion_id": "f2f_missing_bp3",
  "name": "Missing or untimely face-to-face before third benefit period",
  "category": "defective_auth",
  "decision_question": "Does the chart contain a compliant face-to-face encounter before the third benefit period recertification?",
  "decision_type": "hard",
  "regulatory_anchor": "42 CFR 418.22(a)(4)",
  "suggested_queries": [
    "face-to-face encounter third benefit period",
    "F2F recertification physician nurse practitioner",
    "benefit period 3 face to face signed"
  ],
  "required_evidence_types": [
    "face_to_face",
    "recertification",
    "cti"
  ],
  "decision_prompt_notes": [
    "Look for encounter timing relative to the recertification.",
    "Do not assume compliance from generic recertification text."
  ]
}
```

Required fields for each criterion:

- `criterion_id`
- `name`
- `category`
- `decision_question`
- `decision_type`
- `regulatory_anchor`
- `suggested_queries[]`
- `required_evidence_types[]`

Recommended optional fields:

- `decision_prompt_notes[]`
- `negative_queries[]`
- `supporting_authority_refs[]`
- `preferred_chunk_count`

## Hybrid Retrieval Design

At decision time, the engine should retrieve evidence from one record at a time.

Before retrieval can run, the system must create embeddings for every chunk and store them in an embedding index keyed by `chunk_id`.

### Retrieval inputs

- `record_id`
- `criterion_id`
- criterion text from the criteria library
- generated query variants

### Retrieval process

1. Load the criterion definition.
2. Generate 3 to 8 retrieval queries from `suggested_queries[]`.
3. Run BM25 over chunks in the target record.
4. Create or load stored chunk embeddings for the same record.
5. Embed the retrieval query or queries.
6. Run semantic retrieval against the chunk embedding index.
7. Merge results with reciprocal rank fusion.
8. Re-rank lightly using metadata matches such as document type or section title.
9. Return the top evidence bundle for model reasoning.

### Why BM25 plus semantic retrieval

BM25 is strong for:

- exact regulatory phrases
- form labels such as CTI, recertification, or face-to-face
- dates, signatures, diagnosis labels, and benefit period language

Semantic retrieval is strong for:

- narrative decline descriptions
- paraphrased eligibility evidence
- symptom descriptions that do not use the same words as the criterion

### v1 fusion default

Use reciprocal rank fusion with equal starting weights.

Practical v1 settings:

- BM25 top k: 20
- embedding top k: 25
- fused top k to return: 8 to 12
- RRF constant: 60

For the current breadth-first Phase 2 pass, keep the embedding candidate pool wider at 25 so semantic retrieval can surface more possible evidence before fusion.

Later tuning can weight BM25 more heavily for form-based or timing-based criteria.

### Embedding generation policy

Embeddings are part of the retrieval pipeline, not an optional later add-on.

v1 guidance:

- generate one embedding per final chunk after chunking is complete
- store embeddings outside the markdown artifact if needed, but always keyed by `chunk_id`
- regenerate embeddings when chunk text changes
- use OpenAI ada embeddings for the initial implementation
- load the API credential from `OPENAI_API_KEY` in `.env`
- keep the embedding model name and creation status in chunk metadata
- fail loudly if semantic retrieval is requested for chunks without embeddings

## Evidence Bundle Contract

The LLM should reason over a bounded evidence bundle, not the whole chart.

```json
{
  "record_id": "case6_nakamura_cti",
  "criterion_id": "f2f_missing_bp3",
  "decision_question": "Does the chart contain a compliant face-to-face encounter before the third benefit period recertification?",
  "retrieval_queries": [
    "face-to-face encounter third benefit period",
    "F2F recertification physician nurse practitioner"
  ],
  "retrieved_chunks": [
    {
      "chunk_id": "case6_nakamura_cti_chunk_011",
      "score": 0.87,
      "retrieval_sources": [
        "bm25",
        "embedding"
      ],
      "page_start": 12,
      "page_end": 12,
      "section_title": "FACE-TO-FACE ENCOUNTER",
      "document_type": "face_to_face",
      "text": "...retrieved chunk text..."
    }
  ]
}
```

The model output should be constrained to:

- `met`
- `not_met`
- `inconclusive`

And should always include:

- short rationale
- cited chunk ids
- cited page numbers
- any missing evidence the model expected but did not find

## Record-Scoped Query Flow

The first version should be record-scoped, not corpus-wide.

Why:

- the user question is usually about one patient packet
- it reduces retrieval noise
- it is simpler to evaluate
- cross-record retrieval can be added later for cloned-note detection and provider-level patterns

## Non-Goals For v1

The retrieval layer should not try to do the following yet:

- full clinical normalization
- timeline inference beyond explicitly retrieved text
- cross-record similarity search
- automated final fraud adjudication without evidence review
- criteria retrieval from a second regulation index as a hard dependency

## Immediate Build Sequence

1. Text extraction with page preservation
2. Section detection and chunking
3. BM25 index over chunks
4. Embedding generation for each chunk
5. Embedding index over chunks
6. Criteria library in code or config
7. Evidence bundle builder
8. Criterion-specific decision prompt

## Success Criteria

Phase 1 retrieval is working when:

- a record can be converted into chunked text with page provenance
- known chart sections can be found reliably by search
- a criterion can retrieve the handful of chunks that matter
- the model can make a grounded decision from that bounded evidence bundle
