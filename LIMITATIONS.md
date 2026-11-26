# ForgeAI v1.1 Limitations, Trade-Offs & Honest Disclosures

> **Engineering Honesty & Technical Boundary Disclosure**  
> OceanAI Junior GenAI Engineer Recruitment Assignment

---

## 1. Overview

In accordance with engineering honesty standards, every pass rate, latency figure, model error, and boundary behavior in ForgeAI is reported candidly without artificial inflation or relaxation of safety checks.

---

## 2. Core Technical Limitations

### 2.1 Phase 11 CGPA Groundability Refusal Limitation (`GroundabilityGuard` Invariant 1 + `AgentRunner`)
- **Observed Symptom:** On live NVIDIA Nemotron run `college_placement_p11_1795692589`, querying `"What minimum CGPA is required for campus placement drives?"` returned a deterministic refusal (`"Minimum CGPA requirements for placement is outside my approved scope..."`) even though `placement_policy.txt` states `"Students must have a minimum CGPA of 7.0"`.
- **Verified Root Cause:**
  1. `GroundabilityGuard._build_llm_prompts()` ([checker.py#L103-L108](forge/guard/checker.py#L103-L108)) supplies both `doc_id` and `Chunk: <chunk_id>`. On narrow sub-capabilities (`"Minimum CGPA requirements for placement"`), Nemotron cited the `doc_id` (`doc_placement_po_b3ac71`) or omitted valid `matching_chunk_ids` when returning `"status": "SUPPORTED"`.
  2. `_enforce_security_and_grounding_invariants()` **Invariant 1** ([checker.py#L300-L306](forge/guard/checker.py#L300-L306)) deterministically overrides any `SUPPORTED` verdict lacking valid indexed chunk evidence to `UNSUPPORTED` to prevent hallucinated scope claims.
  3. `_finalize_groundability_report()` copies `UNSUPPORTED` items into `AgentDefinition.refusal_boundaries`, and `AgentRunner._check_refusal_boundaries()` ([runner.py#L134-L160](forge/runner/runner.py#L134-L160)) applies token-overlap pre-filtering before retrieval.
- **Architectural Stance:** Deterministic anti-hallucination invariants and refusal boundary checks were preserved untouched rather than weakened. Mitigation requires explicit `chunk_id` echo accuracy in LLM structured responses or human blueprint review before production promotion.

### 2.2 Lexical BM25 Retrieval vs Semantic Embeddings
- **Engine:** Pure-Python/NumPy Okapi BM25 ($k_1 = 1.5, b = 0.75$).
- **Trade-off:** Deterministic, sub-5ms retrieval with zero GPU footprint, but relies on lexical overlap when user phrasing diverges completely from ingested wording.

### 2.3 Hosted Inference Latency & JSON Compliance Variance
- **Measured Phase 10 Run (`college_placement_nemotron_1795616971`):** `198.36s` total wall time, `64` Nemotron calls, `94,663` prompt / `20,175` completion tokens; two dev semantic-judge evaluations returned malformed JSON (`ProviderSchemaError`) and were candidly marked `UNVERIFIED` rather than coerced to pass.
- **Measured Phase 11 Run (`college_placement_p11_1795692589`):** `101` Nemotron calls (`265,400.66 ms` cumulative LLM latency, `136,280` prompt / `27,503` completion tokens); optimizer improved dev pass rate `37.5% -> 81.2%` (`conditional_approval`, `80.0%` held-out), rolling back iteration 3 regression (`50.0%`).

### 2.4 Out-of-Corpus Refusal Generalization & Single-Instance Persistence Scope
- Unseen out-of-scope queries that mimic domain vocabulary can bypass keyword heuristics if retrieved chunks score similarly; deterministic veto rules (`WRONG_ANSWER_ON_REFUSAL`) catch these strictly during held-out evaluation.
- SQLite persistence (`DATABASE_URL=sqlite:///./forge.db`) with WAL locking is engineered for single-instance backend deployments on a durable volume (Phase 12) rather than multi-node horizontal write scaling.

### 2.5 Host Container Verification Scope & UI Font Fallback Policy
- Container definitions (`Dockerfile`, `web/Dockerfile`, `docker-compose.yml`, `render.yaml`) and Next.js `output: "standalone"` + runtime `/api/[...path]` backend proxy builds are tested and schema-verified locally; live `docker compose up` runtime execution remains unverified on hosts without a local Docker daemon.
- **Offline-Safe Typography Fallbacks:** `web/src/app/globals.css` configures `--font-sans`, `--font-display`, and `--font-mono` with OS system fallback stacks rather than runtime `next/font/google` CDN fetches so offline and airgapped Docker builds never fail.
- **Historical Demo Prompt Provenance Era:** Frozen v1.0 demonstration packages (`demo_a_hr_policy`, `demo_b_maritime_spares`) preserve original empty `evaluation_prompts.json` (`{}`) untouched; all newly generated evaluations record full deterministic synthesis specifications and source identifiers in `evaluation_prompts.json`.

---

## 3. Honest Readiness Assessment

Reference demonstrations (`demo_a_hr_policy` 48.0% held-out, `demo_b_maritime_spares` 56.0% held-out, `demo_c_healthcare_clinic` 60.0% held-out) retain **`NEEDS_HUMAN_REVIEW`**, while optimized Nemotron run `college_placement_p11_1795692589` (`80.0%` held-out) earns **`conditional_approval`** pending human review of refusal boundaries.
