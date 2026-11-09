# 01: Select and record the evaluation holdout

**What to build:** Establish a reproducible, business-held-out evaluation split before any reference normalized questions are generated or reviewed.

**Blocked by:** None (can start immediately).

**Status:** resolved

- [x] Select six diverse train businesses from the 16 eligible businesses, excluding all three previously used samples in canonical spec §3.0; record the criteria and manifest.
- [x] Record a fixed seed and the sampling procedure for ten questions per held-out business, including selection probabilities where applicable. Keep holdout labels out of development.
- [x] Record that aggregate profiles covered all businesses and explain the fresh-holdout requirement if the holdout is exposed to development or early generation/review.

## Comments

- Completed: [holdout manifest and sampling protocol](../../../docs/04_experiments/08_phase_1_evaluation_holdout.md). The manifest supersedes the “not yet selected” status in canonical spec §3.0. The sample is reserved; evaluation labels and baseline freezing remain future work.
