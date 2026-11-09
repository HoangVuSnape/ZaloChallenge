# 03: Review reference normalized questions locally

**What to build:** Give human reviewers a local CLI for inspecting and deciding reference normalized questions, including independent review and adjudication.

**Blocked by:** 01: Select and record the evaluation holdout; 02: Generate traceable reference normalized questions.

**Status:** ready-for-agent

- [ ] Show the original question, proposal, alternatives, unresolved spans and available same-business source evidence; reject holdout and non-train questions from the review workflow.
- [ ] Allow a human to accept, revise, reject or mark a record unresolved, recording reviewer, time and notes; agent or model review never changes human status.
- [ ] Support independent review by a different person with agreement/disagreement and adjudication; report when independent review has not occurred. For evaluation labels, track the §3.12 minimum 20% including ambiguous and randomly selected cases.
- [ ] Persist records under git-ignored `data/phase1_reference_questions/` and report review counts by status and business.
