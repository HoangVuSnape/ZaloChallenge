# 17: Verify integration readiness and deferred gates

**What to build:** Give downstream consumers an evidence-backed Phase 1 handoff that distinguishes verified capabilities from work blocked on a later pipeline, suitable model or hardware.

**Blocked by:** 04: Export reviewed fine-tuning references; 15: Measure question preprocessing quality on reviewed train evidence.

**Status:** ready-for-agent

**Scope:** on `tuan/preprocessing` this covers the question-preprocessing handoff. Resource and catalog measurements (16) and business-data quality (20) are inputs from the owning groups; when they are not delivered, report each as an unavailable prerequisite rather than blocking.

- [ ] Record verified consumer contract coverage, reference export provenance, evaluation results, resource measurements, unresolved failures and explicit limitations against the canonical specification.
- [ ] Keep structural model assistance optional and normalization model adoption gated by eligibility, offline execution, parameter budget and measured benefit; no normalization model is trained in these tickets.
- [ ] When a runnable answering pipeline and appropriate environment exist, verify the full offline run, runtime rulebook, fixed defaults, incremental answers, actual per-question logs, reproducibility, model declarations and training data manifest; otherwise report each unavailable prerequisite and pending check.
- [ ] Do not represent the Phase 1 benchmark, complete scoped coverage or a missing later-phase integration as proof of end-to-end answer quality or six-hour readiness.
