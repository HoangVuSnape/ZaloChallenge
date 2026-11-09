# 17: Verify integration readiness and deferred gates

**What to build:** Give downstream consumers an evidence-backed Phase 1 handoff that distinguishes verified capabilities from work blocked on a later pipeline, suitable model or hardware.

**Blocked by:** 04: Export reviewed fine-tuning references; 15: Measure Phase 1 quality on reviewed train evidence; 16: Measure Phase 1 resources and catalog coverage.

**Status:** ready-for-agent

- [ ] Record verified consumer contract coverage, reference export provenance, evaluation results, resource measurements, unresolved failures and explicit limitations against the canonical specification.
- [ ] Keep structural model assistance optional and normalization model adoption gated by eligibility, offline execution, parameter budget and measured benefit; no normalization model is trained in these tickets.
- [ ] When a runnable answering pipeline and appropriate environment exist, verify the full offline run, runtime rulebook, fixed defaults, incremental answers, actual per-question logs, reproducibility, model declarations and training data manifest; otherwise report each unavailable prerequisite and pending check.
- [ ] Do not represent the Phase 1 benchmark, complete scoped coverage or a missing later-phase integration as proof of end-to-end answer quality or six-hour readiness.
