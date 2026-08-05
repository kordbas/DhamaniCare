# VS Code Build Brief — DhamaniCare

## Purpose

Use this document as the implementation brief when opening the project in VS Code. Build the project incrementally and keep the capstone rubric visible in the code.

## Working rules

1. Python remains the main product language.
2. Keep RAG ingestion separate from runtime retrieval.
3. Use synthetic data only.
4. Never commit secrets.
5. Never call real SMS, email, CRM, ERP, payment, or refund services.
6. Every final policy conclusion must include source metadata.
7. The LLM may extract and route, but deterministic Python tools own date calculations and eligibility rules.
8. Validate all LLM and tool outputs with Pydantic.
9. Limit the agent to a small number of steps and handle tool errors safely.
10. Do not add advanced features until the full normal demo works.

## Model and development tools

- Use Claude Code to implement, inspect, test, and review the repository.
- Use the Anthropic Claude API as the runtime LLM for the Streamlit application.
- Do not describe Claude Code as the vector database or as a runtime business tool.
- Keep the runtime model and API key configurable through `.env`; never hardcode them.

## Build order

### Phase 1 — Repository and configuration

- Create the project structure from `DHAMANICARE_PROJECT_SPEC.md`.
- Add `requirements.txt`, `.env.example`, `.gitignore`, and `README.md`.
- Add a startup configuration check that reports missing configuration without printing secret values.

### Phase 2 — Synthetic dataset

- Create `data/rules/warranty_rules.yaml`.
- Implement `scripts/generate_synthetic_data.py` with a fixed seed.
- Generate products, orders, claim seeds, and policy documents.
- Add `data/README.md` explaining synthetic data and provenance.

### Phase 3 — Schemas and deterministic tools

- Implement `ClaimIntake`, `EligibilityResult`, `ClaimPacket`, `ToolExecutionResult`, and `FinalResponse`.
- Implement `check_warranty_eligibility`.
- Implement `generate_claim_packet`.
- Add unit tests for covered, expired, excluded, missing, and invalid cases.

### Phase 4 — Governed RAG ingestion

- Implement a source registry with approval status, policy version, effective dates, scope, classification, and content hash.
- Validate file type, MIME type, size, filename, path safety, and readable extraction before indexing.
- Quarantine malformed, empty, expired, conflicted, or unapproved sources.
- Implement section-aware extraction and chunking with page/section/block provenance.
- Attach source, document version, policy version, locale, tenant/scope, classification, chunk ID, and text hash.
- Apply scope and active-version filters before vector retrieval results enter model context.
- Implement dense retrieval plus exact lexical matching for IDs and policy codes.
- Add deduplication, reranking/evidence selection, minimum score, and empty-result refusal.
- Implement an evidence map so every policy conclusion points to source and chunk IDs.
- Implement ingestion, retrieval, and provenance audit events without logging raw sensitive content.
- Implement retrieval evaluation cases for source recall, scope filtering, version filtering, conflicts, and prompt injection.

### Phase 5 — LLM and agent

- Implement the extraction prompt and structured response parser.
- Implement the grounded answer prompt.
- Implement the tool registry with JSON schemas.
- Implement agent routing for Tool 1, Tool 2, both, missing evidence, and safe error.
- Add a maximum step count and timeout.

### Phase 6 — Streamlit UX

- Build an Arabic RTL claim-intake screen.
- Add result status, explanation, missing evidence, sources, and tool trace.
- Add JSON/CSV download for the simulated packet.
- Add an evaluation-lab screen for predefined cases.
- Add a clear simulated-action safety notice.

### Phase 7 — Evaluation and documentation

- Add the full test matrix from the specification.
- Record results in `evaluation/results.md`.
- Record one prompt improvement in `evaluation/prompt_iteration.md`.
- Add architecture and UI screenshots to the README.
- Rehearse the five-minute demo.

### Phase 8 — Deployment

- Test locally from a clean environment.
- Configure deployment secrets outside Git.
- Deploy only after the local normal case and missing-evidence case pass.
- Test the published URL and record the verified URL in README.

## Acceptance gates

### Gate A — Day 1

- [ ] Python LLM call works.
- [ ] Prompt defines role, task, limits, and output.
- [ ] Structured output validates.
- [ ] Missing input and model errors are handled.

### Gate B — RAG

- [ ] Ingestion, cleaning, chunking, embedding, and storage are visible.
- [ ] Runtime query retrieval returns useful chunks.
- [ ] Metadata and sources are displayed.
- [ ] Empty or weak retrieval produces `needs_evidence`.

### Gate C — Agent and tools

- [ ] Agent selects Tool 1 or Tool 2 based on intent.
- [ ] Agent can select both in the correct order.
- [ ] Tool arguments are validated.
- [ ] Tool failures do not crash the app.
- [ ] Step limit and safe simulation are visible.

### Gate D — Product

- [ ] Streamlit UI is usable in Arabic RTL.
- [ ] Result is actionable and structured.
- [ ] Claim packet downloads successfully.
- [ ] No real external action is performed.

### Gate E — Repository

- [ ] README is complete.
- [ ] Setup works from a clean environment.
- [ ] `.env.example` contains variable names only.
- [ ] No secrets or private data are committed.
- [ ] Evaluation evidence is included.

## Suggested demo prompts

### Normal case

```text
الطلب ORD-1001 يخص المنتج PRD-LAP-001. اشتريت الجهاز بتاريخ 2026-01-15، والمشكلة أن الجهاز لا يعمل. تحقق من استحقاق الضمان وجهز مطالبة تجريبية.
```

### Missing evidence

```text
جهازي خربان وأريد مطالبة ضمان، لكن لا أعرف رقم الطلب ولا تاريخ الشراء.
```

### Excluded issue

```text
المنتج يعمل، لكن الشاشة مكسورة بسبب سقوط الجهاز. هل يغطيه الضمان؟
```

### Tool 2 request

```text
الاستحقاق معروف، جهز لي مسودة مطالبة فقط ولا ترسلها لأي جهة.
```

## Final instruction for the implementation agent

Build a small, complete, explainable product. Keep the central flow visible:

```text
User input -> RAG retrieval -> Agent decision -> Tool execution -> Grounded structured output
```

Before declaring completion, run the normal case, the missing-evidence case, the both-tools case, and one handled failure. Report verified, partial, and unexecuted items separately.
