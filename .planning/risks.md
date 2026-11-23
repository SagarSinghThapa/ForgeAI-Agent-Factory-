# Initial Risk Register — ForgeAI

**Date:** 2026-11-24  
**Project:** ForgeAI (OceanAI Recruitment Assignment)  
**Timeline:** 72 Hours  

| Risk ID | Category | Description | Likelihood | Impact | Severity | Mitigation Strategy | Contingency Plan |
|:---|:---|:---|:---:|:---:|:---:|:---|:---|
| **RSK-01** | LLM Reliability | Open models (Nemotron/Ollama) fail to follow complex structured JSON output contracts during agent/eval generation | High | High | **CRITICAL** | Use Pydantic schema validation with automatic repair loops; enforce strict few-shot examples and system constraints. | Fallback to regex/structural JSON extractors and schema repair utilities from Orchestra. |
| **RSK-02** | Rate Limits / API Outage | NVIDIA API rate limits or network latency bottleneck automated 20+ eval runs and 3 optimization cycles | Medium | High | **HIGH** | Implement local caching for LLM responses during development; support Ollama local model fallback immediately. | Switch seamlessly to local Ollama (`llama3` or `mistral`) if API keys hit rate limits. |
| **RSK-03** | Judge Bias & Inconsistency | LLM-as-a-judge exhibits verbosity bias, position bias, or self-preference, producing volatile evaluation scores | High | High | **HIGH** | Combine LLM judge with deterministic factual assertions (ground truth string containment, citation verification, regex matching). | Normalize judge outputs with two-pass evaluation or deterministic rule overrides. |
| **RSK-04** | Groundability False Positives | Groundability guard incorrectly flags valid brief requirements as unsupported, blocking agent generation | Medium | Medium | **MEDIUM** | Use semantic similarity thresholding combined with keyword/entity overlap before rejecting requirements. | Allow user override in interactive CLI intake dialogue during human checkpoint. |
| **RSK-05** | Over-optimization Flapping | Critic-optimizer makes regression-inducing changes that fix one failure while breaking three passing tests | Medium | High | **HIGH** | Implement regression detection: calculate net score delta; revert changes that cause negative net delta; log diffs explicitly. | Terminate optimization early if score decreases and preserve best-known checkpoint. |
| **RSK-06** | Timeline Compression | 72-hour deadline exceeded due to scope creep or debugging complex orchestration | Medium | High | **HIGH** | Strict adherence to GSD 7-phase roadmap; P0 requirements prioritized; UI deferred to Phase 6 only after core is proven. | Cut Phase 6 UI to minimal CLI runner; submit fully verified backend and artifacts. |
| **RSK-07** | Document Parsing Brittleness | Complex PDF layouts, tables, or corrupted text cause ingestion failures or noisy chunk embeddings | Medium | Medium | **MEDIUM** | Use robust PDF text extractors (pypdf / pdfplumber) and structured CSV readers with encoding fallbacks (UTF-8, Latin-1). | Provide clean fallback text normalizer that strips unprintable characters and handles malformed tables. |

---
*Risk Register maintained under GSD framework.*
