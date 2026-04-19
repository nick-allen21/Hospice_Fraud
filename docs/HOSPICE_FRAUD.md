# Hospice Fraud — Retrieval-First Architecture

A working spec for a product that ingests hospice medical records and flags fraud. This version reflects the current architecture pivot: OCR-first free-text ingestion plus hybrid retrieval, not full clinical normalization.

---

## 1. Scope

**In scope.** Fraud that is visible in the clinical substance of a medical record:

- **Factually false** — the service did not happen, the note is fabricated, or the timeline is implausible.
- **Clinically ineligible** — the chart does not support terminal status or a six-month prognosis.
- **Miscoded** — the level of care or diagnosis billed is not supported by the documentation.
- **Defective authorization** — required certification, recertification, or face-to-face support is missing, late, unsigned, or defective.

**Out of scope.**

- Insurance and beneficiary eligibility verification owned by existing vendors
- Kickback or inducement detection that requires cross-entity network analysis
- Fully automated fraud adjudication without reviewable evidence

---

## 2. Retrieval-First Architecture

```mermaid
flowchart LR
    recordInput[MedicalRecord] --> textExtract[TextExtraction]
    textExtract --> chunking[ChunkingAndMetadata]
    chunking --> bm25Index[BM25Index]
    chunking --> embedGen[EmbeddingGeneration]
    embedGen --> embedIndex[EmbeddingIndex]
    criterionLib[CriteriaLibrary] --> queryBuilder[QueryBuilder]
    queryBuilder --> hybridRetrieve[HybridRetrieval]
    bm25Index --> hybridRetrieve
    embedIndex --> hybridRetrieve
    hybridRetrieve --> evidenceBundle[EvidenceBundle]
    evidenceBundle --> criterionReasoner[CriterionReasoner]
    criterionReasoner --> reviewerOutput[ReviewerFacingOutput]
```

### Why this shape

The main problem is no longer "extract every fact into a normalized schema." The main problem is "retrieve the right evidence from a messy chart at the moment we evaluate a fraud criterion."

This architecture is a better fit because:

- hospice fraud often depends on exact chart language, dates, signatures, and form labels
- many records are long, OCR-noisy, and weakly structured
- evidence retrieval is easier to audit than end-to-end latent reasoning over a whole chart
- we can improve chunking and retrieval incrementally without redesigning the whole system

Operationally, the preprocessing order is:

1. OCR the chart
2. preserve page-level text
3. chunk the cleaned text
4. create embeddings for the final chunks
5. run hybrid retrieval at decision time

---

## 3. Data Model

The primary data model is now textual.

### Record artifact

Each record should preserve:

- full extracted text
- page-by-page text
- section boundaries when detectable
- a list of retrieval chunks
- light anchor metadata such as patient name, admission date, and signer dates

### Chunk artifact

Each chunk should preserve:

- chunk text
- page range
- section title if known
- document type if inferable
- light retrieval hints
- embedding generation metadata
- provenance back to the source packet

The chunk, not the patient-level normalized object, is now the main unit of reasoning.

---

## 4. Criterion Contract

Each fraud criterion should be defined as a small structured object that tells the system:

- what question to answer
- what evidence types are expected
- what retrieval queries to run
- what regulatory or policy anchor applies

Suggested criterion fields:

| Field | Description |
|---|---|
| `criterion_id` | Stable identifier, e.g. `f2f_missing_bp3` |
| `name` | Short human-readable label |
| `category` | `factually_false`, `clinically_ineligible`, `miscoded`, or `defective_auth` |
| `decision_question` | The exact question the model must answer |
| `decision_type` | `hard`, `pattern`, or `inconclusive_allowed` |
| `regulatory_anchor` | Citation such as `42 CFR 418.22(a)(4)` |
| `suggested_queries[]` | Query seeds for BM25 plus semantic retrieval |
| `required_evidence_types[]` | Expected chart sections such as `cti`, `recertification`, `visit_note` |

This replaces the older signal-first contract as the primary interface for decision-time reasoning.

---

## 5. Decision-Time Workflow

For each criterion:

1. Load the criterion definition.
2. Generate retrieval queries from the criterion text and query seeds.
3. Search the record with BM25.
4. Create or load stored OpenAI ada embeddings for the record chunks.
5. Embed the criterion query and run semantic retrieval.
6. Fuse both result sets.
7. Assemble the top chunks into an evidence bundle.
8. Ask the model to decide whether the criterion is met, not met, or inconclusive.
9. Return the conclusion with citations to chunk ids and pages.

Important constraint: the model should reason over the evidence bundle, not the full chart.

---

## 6. Starter Criterion Set

These are good retrieval-first starting criteria:

| Criterion | Category | Why retrieval-first works |
|---|---|---|
| CTI missing or unsigned | defective_auth | Requires exact form, signer, and signature-date evidence |
| Face-to-face missing before BP3 | defective_auth | Depends on date-bound encounter retrieval |
| Recert narrative appears cloned | clinically_ineligible | Depends on text similarity across narrative chunks |
| Flat PPS or FAST across recerts | clinically_ineligible | Depends on retrieving recertification sections over time |
| GIP note set lacks symptom justification | miscoded | Depends on finding symptom and level-of-care evidence in note text |
| Visit after documented death | factually_false | Depends on timeline evidence from retrieved date-bearing chunks |

---

## 7. Build Plan

### Phase 1: Text ingestion

- run OCR over PDF or scanned packets
- preserve page boundaries
- keep raw text and cleaned text if needed

### Phase 2: Chunking and metadata

- detect rough section headers
- split records into section-aware chunks
- attach page, section, and document metadata

### Phase 3: Hybrid retrieval

- build BM25 over chunks
- create OpenAI ada embeddings for each chunk using `OPENAI_API_KEY` from `.env`
- build embedding retrieval over chunks
- merge results with reciprocal rank fusion

### Phase 4: Criteria library

- define criterion objects with retrieval seeds and decision prompts
- keep the criteria library authoritative and small

### Phase 5: Criterion reasoning

- retrieve top chunks for one criterion
- assemble a bounded evidence bundle
- ask the model for a grounded conclusion with citations

### Phase 6: Evaluation

- inspect retrieval misses
- tune chunk size, overlap, and fusion weights
- add criterion-specific query improvements

---

## 8. Reviewer Output

The system should not emit a bare fraud label. Each evaluation should produce:

- criterion id and name
- final status: `met`, `not_met`, or `inconclusive`
- concise rationale
- supporting chunk ids
- supporting page numbers
- any expected evidence that was missing

The output should be reviewer-friendly and auditable.

---

## 9. Open Questions

- **Single-record vs multi-record retrieval.** v1 should stay record-scoped, but cloned-note detection may later need cross-record search.
- **Criteria authority storage.** We likely want a canonical criteria library first and optional regulatory-document retrieval later.
- **OCR fidelity.** Some failure modes will come from extraction quality rather than retrieval quality; both should be tracked separately.
- **Prompt format for adjudication.** The decision prompt should force citation discipline and avoid unsupported inferences.