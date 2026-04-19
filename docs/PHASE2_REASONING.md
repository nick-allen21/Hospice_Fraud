# Phase 2 Reasoning

## Purpose

Phase 2 is the criterion-guided retrieval and reasoning layer for this repository.

Given a single hospice medical record that has already been processed into searchable chunks, the system should:

1. select a fraud criterion
2. retrieve the most relevant evidence for that criterion
3. reason only over the retrieved evidence bundle
4. return a reviewer-friendly conclusion with citations

This file is the working spec for that phase.

## Canonical Sources

Use the project documents in this order:

1. `README.md` for the product-level definition of Phase 2
2. `HOSPICE_FRAUD.md` and `PHASE1_RETRIEVAL.md` for the retrieval and evidence-bundle architecture
3. `Hospice_Fraud_Criteria.pdf` for the regulatory source material
4. `CRITERION.md` for the operational definition of the initial 10 fraud criteria

`CRITERION.md` is the best current source for which criteria to evaluate. The PDF is the legal and policy source behind those criteria, not the main operational checklist.

## Reasoning Scope

Phase 2 starts after Phase 1 has already produced:

- record text
- page-preserved chunks
- chunk metadata
- BM25 index
- vector index

Phase 2 should produce:

- a criterion-specific evidence bundle
- a grounded decision for that criterion
- a concise rationale
- citations to the supporting chunk ids and pages
- any missing evidence the model expected but could not find

The model must reason over the evidence bundle, not the full chart.

## Multi-Agent Execution Model

The V1 reasoning system should use 10 agents, with one agent assigned to each criterion.

Key requirements:

- each agent owns exactly one criterion
- all 10 criterion agents should run in parallel for a given record
- each agent should retrieve and reason only for its assigned criterion
- the system should aggregate the 10 outputs into one reviewer-facing result set

This keeps each reasoning task narrow, improves modularity, and makes it easier to tune retrieval and prompts criterion by criterion.

## Canonical Decision Output

The canonical output contract for Phase 2 is:

- `met`
- `not_met`
- `inconclusive`

Each decision should also include:

- `criterion_id`
- `criterion_name`
- `rationale`
- `cited_chunk_ids`
- `cited_page_numbers`
- `missing_expected_evidence`

This means the repo should align to the retrieval-oriented decision schema rather than using `fired` as the primary internal output.

## Initial V1 Criteria

The initial reasoning library should include these 10 criteria from `CRITERION.md`.

### C-01 Invalid or missing CTI

Detect whether a billed benefit period lacks a valid certification of terminal illness, including required signatures, dates, and benefit-period information.

### C-02 Missing or non-compliant face-to-face at BP3+

Detect whether any third or later benefit period was billed without a timely and properly attested face-to-face encounter by an eligible party.

### C-03 Boilerplate or cloned certification narrative

Detect whether the physician narrative is generic, templated, or insufficiently individualized to the patient.

### C-04 Prognosis unsupported by documented findings

Detect whether the charted clinical picture materially fails to support a prognosis of six months or less.

### C-05 No clinical decline across recertifications

Detect whether decline markers remain flat or improve across consecutive benefit periods while terminal status continues to be recertified.

### C-06 Primary diagnosis fails LCD eligibility thresholds

Detect whether the declared terminal diagnosis lacks the diagnosis-specific findings required by the applicable LCD criteria.

### C-07 GIP without documented symptom severity

Detect whether general inpatient care was billed without documentation of symptom intensity or interventions requiring inpatient-level management.

### C-08 CHC without required hours or crisis support

Detect whether continuous home care lacks the required hours, RN or LVN mix, or documented acute crisis.

### C-09 Services billed on or after date of death

Detect whether visit notes, billed services, or other dated activity occur on or after the documented death date.

### C-10 Cloned visit notes across visits

Detect whether multiple consecutive visit notes are substantially identical in a way that suggests copy-paste documentation rather than individualized charting.

## Criteria Design Rules

Each criterion should map into a structured object compatible with the existing `Criterion` model in `pipeline/models.py`, with extensions only where necessary.

Each criterion should define:

- stable internal id
- short name
- category
- decision question
- regulatory anchor
- suggested retrieval queries
- required evidence types
- criterion-specific reasoning notes

The code representation in `pipeline/criteria.py` should be expanded from the current partial set to cover all 10 V1 criteria.

## Criterion Agent Registry

We will need a JSON file that serves as the canonical registry for the 10 criterion agents.

Each JSON entry should define, at minimum:

- `criterion_id`
- `criterion_label`
- `agent_name`
- `objective`
- `decision_question`
- `natural_language_justification`
- `keywords`
- `suggested_queries`
- `required_evidence_types`
- `reasoning_notes`
- `regulatory_anchor`

The most important retrieval fields are:

- a natural-language justification of what the agent is trying to prove or disprove
- focused keywords and phrases tied to that criterion

That natural-language justification plus the keywords should be treated as embeddable retrieval material so the system can use them for recall against the medical record.

In practice, each criterion should have both:

1. a human-readable objective for the agent
2. an embedding-friendly retrieval description that explains what evidence would answer the question in natural language

## Evidence and Retrieval Rules

For each criterion:

1. load the criterion agent definition from the JSON registry
2. use the criterion objective, natural-language justification, and keywords to generate or expand retrieval queries
3. retrieve candidate chunks with BM25
4. retrieve the top 25 candidate chunks with semantic search over stored embeddings
5. fuse and lightly rerank the results
6. assemble a bounded evidence bundle
7. ask the assigned criterion agent to decide `met`, `not_met`, or `inconclusive`
8. return the decision with rationale and citations
9. aggregate the outputs from all 10 agents

Retrieval remains record-scoped in V1. Cross-record reasoning is out of scope except as a later extension for cloned-language detection.

For the current implementation, favor breadth on semantic retrieval before fusion rather than trying to over-prune early.

## Key Alignment Work

Before implementation, Phase 2 needs the following spec and structure gaps resolved:

1. align `CRITERION.md` with the structured criteria library in `pipeline/criteria.py`
2. preserve the richer operational language from `CRITERION.md` inside code-friendly criterion objects
3. define the JSON registry that drives agent prompt, objective, and retrieval configuration
4. define the reasoner input and output contract on top of `EvidenceBundle`
5. standardize ids, names, and categories across docs and code
6. validate that retrieval can actually surface the evidence each criterion needs

## Build Principles

The build should follow these principles:

- keep the criterion registry authoritative and easy to edit without changing code
- keep retrieval separate from adjudication so we can debug evidence quality independently
- let each criterion agent stay narrow and specialized
- make every output auditable back to chunk ids and pages
- ship a thin end-to-end slice early, then broaden coverage

## Proposed Build Artifacts

The first implementation pass should likely introduce the following artifacts:

- a JSON registry file for the 10 criterion agents, likely under a config-style path such as `pipeline/criterion_agents.json`
- a loader that reads the JSON registry and converts entries into runtime objects
- a reasoner module that runs one criterion agent over one evidence bundle
- an orchestrator that runs all 10 criterion agents in parallel for one record
- an aggregator that combines the 10 criterion results into one reviewer-facing output
- a runner script for executing Phase 2 against a chosen record

These names are placeholders for the build plan. The exact file paths can be finalized when implementation begins.

## Implemented Runtime

The current Phase 2 runtime now includes:

- `pipeline/criterion_agents.json` as the canonical 10-agent registry
- `pipeline/criteria.py` as the registry-backed loader and lookup layer
- `pipeline/retrieve.py` for criterion-specific hybrid retrieval query construction and evidence retrieval
- `pipeline/reasoner.py` for one-agent adjudication over a bounded evidence bundle
- `pipeline/orchestrator.py` for parallel execution across all 10 criterion agents
- `scripts/run_phase2.py` for record-level execution

Record-level outputs are written to the repo `results` folder.

Default output path:

- `results/<record_id>.phase2.json`

Example command:

```bash
python scripts/run_phase2.py case6_nakamura_cti
```

Mock command:

```bash
python scripts/run_phase2.py case6_nakamura_cti --mock
```

The live adjudication path uses the configured reasoning model and writes one aggregated JSON result containing:

- top-level record summary counts
- one result per criterion
- rationale and citations for each criterion
- missing expected evidence where applicable

## Milestone Build Plan

### Milestone 1: Canonical criterion registry

Goal:

- define the 10 criterion agents in one JSON file

Deliverables:

- one registry entry per criterion
- stable ids and labels
- agent objective text
- decision question
- natural-language retrieval justification
- criterion keywords
- suggested retrieval queries
- required evidence types
- regulatory anchor
- criterion-specific reasoning notes

Exit criteria:

- every criterion in `CRITERION.md` has a matching structured registry entry
- the registry can serve as the source of truth for both retrieval and prompting

### Milestone 2: Runtime registry loader

Goal:

- load the JSON registry into a code-friendly structure the pipeline can use

Deliverables:

- validation for required fields
- normalization of ids and optional defaults
- a clean in-memory object for each criterion agent

Exit criteria:

- the application can enumerate all 10 agents from the registry without hand-coded duplication

### Milestone 3: Retrieval prompt material

Goal:

- formalize how each criterion’s natural-language justification and keywords are turned into retrieval input

Deliverables:

- a rule for building BM25 queries from keywords and suggested phrases
- a rule for building embedding queries from the natural-language justification
- optional negative guidance for avoiding misleading retrievals

Exit criteria:

- each criterion has a reproducible way to generate retrieval text for both lexical and semantic recall

### Milestone 4: Single-agent reasoning path

Goal:

- get one criterion agent working end to end on one record

Deliverables:

- load one criterion from the registry
- retrieve evidence for that criterion
- assemble an evidence bundle
- produce one `met` / `not_met` / `inconclusive` output with citations

Exit criteria:

- one agent can run from registry entry to cited decision without touching the full chart directly

### Milestone 5: Parallel orchestration for 10 agents

Goal:

- run all criterion agents against one record in parallel

Deliverables:

- fan-out orchestration for the 10 agents
- per-agent isolation so each one only sees its own criterion and evidence bundle
- combined result object that holds all 10 outcomes

Exit criteria:

- one command can evaluate a record against all 10 criteria and return structured results for each

### Milestone 6: Reviewer-facing aggregation

Goal:

- combine the 10 criterion outputs into one reviewable result set

Deliverables:

- one aggregated JSON output for the record
- criterion-level results grouped with rationale and citations
- a simple top-level summary indicating which criteria were met, not met, or inconclusive

Exit criteria:

- the final output is easy to inspect and preserves the evidence trail for every decision

### Milestone 7: Validation and tuning

Goal:

- verify that retrieval quality is strong enough before deeper prompt iteration

Deliverables:

- one or two sample-record walkthroughs
- a manual check of whether each criterion retrieved the expected evidence types
- notes on recall gaps, noisy chunks, and prompt improvements

Exit criteria:

- we can identify whether failures come from retrieval, chunking, or reasoning instead of guessing

## Immediate Build Order

1. canonicalize the 10 criteria in code and docs
2. define the JSON registry for the 10 parallel criterion agents
3. extend the criteria library to include all 10 criteria
4. add any missing schema fields needed for criterion-specific reasoning guidance
5. define the Phase 2 reasoner and aggregation contract
6. validate retrieval sufficiency on one or two sample records
7. implement the adjudication layer after retrieval quality is acceptable

## Success Criteria

Phase 2 is successful when, for a chosen criterion and a single record:

- the system retrieves the small set of chunks that actually matter
- the model stays grounded in those chunks
- the output is reviewable and cited
- the conclusion can be defended from the record itself
