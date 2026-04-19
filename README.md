# Hospice Fraud

This repository is for building a system that detects potential hospice fraud from medical records.

The central question is:

**Given a hospice medical record, can we retrieve the right evidence from the chart and determine whether it meets one of a defined set of fraud criteria?**

## Problem Definition

Hospice fraud is often visible in the chart itself. We are focused on fraud that can be inferred from the medical record, including:

- patients who may not meet hospice eligibility
- documentation that appears false, cloned, inconsistent, or implausible
- billing or coding patterns that are not supported by the chart
- missing or defective certifications and authorization steps

This repository is not yet focused on insurer-side eligibility verification, payment recovery workflows, or broad cross-provider network analysis. The initial goal is chart-level fraud detection from the record itself.

## Project Goal

Build a repeatable pipeline that:

1. ingests a hospice medical record
2. extracts text with OCR and converts the record into searchable free text with page-aware chunks
3. creates OpenAI ada embeddings for those chunks and indexes them for semantic retrieval
4. retrieves the most relevant chart evidence for a selected fraud criterion
5. reasons over that bounded evidence bundle
6. returns a fraud assessment with supporting citations

The system should not just output a yes/no label. It should show which criterion was evaluated, what evidence was retrieved, and why the record was or was not flagged.

## Core Approach

The repo is organized around two main phases.

### Phase 1: Text Extraction and Retrieval Artifacts

Input:

- raw hospice medical record
- scanned, OCR'd, or digitally exported documentation

Output:

- full chart text
- page-preserved text
- chunked passages suitable for search
- OpenAI ada embeddings for each finalized chunk
- light anchor metadata such as patient name, admission date, section title, and signature dates

The goal of Phase 1 is not to fully normalize the chart into a clinical schema. The goal is to create a retrieval-ready artifact that preserves OCR text, section structure, chunk provenance, and embeddings well enough for reliable evidence retrieval.

### Phase 2: Criterion-Guided Retrieval and Reasoning

Input:

- chunked record text from Phase 1
- a library of hospice fraud criteria

Output:

- an assessment of whether the selected criterion is met, not met, or inconclusive
- the retrieved evidence bundle used for that decision

This phase uses hybrid retrieval:

- BM25 for exact terms, form labels, dates, signatures, and regulatory phrases
- semantic retrieval over stored OpenAI ada chunk embeddings for paraphrased clinical evidence and narrative decline patterns
- rank fusion to combine both signals into one evidence bundle

The model should reason only over the retrieved evidence, not the entire chart.

## Repository Roadmap

The near-term roadmap for this repo is:

1. define the retrieval artifact contract for one parsed chart
2. build text extraction with page preservation
3. run OCR and chunk records into search-ready passages with metadata
4. create OpenAI ada embeddings for each chunk and store them in an embedding index
5. build BM25 plus semantic retrieval over chunks
6. define the initial fraud criteria library
7. build a criterion-specific decision engine that returns cited evidence

## Key Design Decisions

- free text is the primary storage layer
- OCR is the required text extraction step before chunking and embeddings
- only a very small set of anchor fields should be extracted
- every retrieved fact should be traceable back to page-level source text
- retrieval should be record-scoped first and cross-record later
- criteria should remain modular so new fraud checks can be added without redesigning the pipeline

## Repo Specs

Detailed implementation notes live in:

- `docs/PHASE1_RETRIEVAL.md` for the retrieval artifact, chunk contract, criteria schema, and evidence bundle design
- `docs/HOSPICE_FRAUD.md` for the higher-level architecture and fraud detection strategy
- `docs/PHASE2_REASONING.md` for the criterion-agent registry, reasoning workflow, and record-level result shape

## What Success Looks Like

A successful v1 of this project can:

- ingest a hospice record and preserve its text cleanly
- retrieve the relevant chunks for a chosen fraud criterion
- make a grounded decision from the retrieved evidence
- return a clear, reviewable explanation with citations

## Current Status

This repository now has a working retrieval and reasoning skeleton:

- Phase 1 record, chunk, and index artifacts can be generated and loaded
- a canonical 10-criterion registry exists for Phase 2 reasoning
- hybrid retrieval can assemble evidence bundles for each criterion
- a Phase 2 runner can execute all 10 criterion agents in parallel for one record
- record-level outputs are written to `results/<record_id>.phase2.json`

The immediate objective is to improve adjudication reliability, retrieval quality, and evaluation on real sample records.

As the repo evolves, this README should remain the high-level overview of the project's purpose, architecture, and roadmap.
