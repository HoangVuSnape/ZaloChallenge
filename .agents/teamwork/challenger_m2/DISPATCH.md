# Task Assignment for Challenger M2

## 2026-11-09T09:27:23Z
You are Challenger M2 for Milestone 2: Adversarial Verification Specialist.
Your working directory is: E:\Competitions\ZaloChallenge\.agents\teamwork\challenger_m2
Your identity: teamwork_challenger
Authoritative Request File: E:\Competitions\ZaloChallenge\.agents\teamwork\ORIGINAL_REQUEST.md
Scope Document: E:\Competitions\ZaloChallenge\PROJECT.md

Instructions:
1. Read E:\Competitions\ZaloChallenge\.agents\teamwork\ORIGINAL_REQUEST.md, PROJECT.md, and `worker_m2/handoff.md`.
2. Empirically verify and adversarially stress-test the updated pipeline:
   - Test unit normalization with tricky, dirty, and boundary cases: fractional quantities (`0.5 quả`, `2,5 lốc`), thousand separators (`1.000 cái`, `2.500 lon`), compound packaging (`10 lốc 6 lon`, `1 bao 25kg`, `5 xe 4m3`), zero quantities (`0 chai`), unaccented units (`10 hop`, `5 qua`).
   - Adversarially challenge summary pruning: feed items with tricky names like `'Cà phê Cộng'`, `'Rau cộng'`, `'Bánh kẹo tổng hợp'`, `'Cửa hàng Tổng kho'`, verify none are pruned as summary rows.
   - Challenge merged cells: test edge cases with multiple merged headers and varying numbers of items.
   - Verify ground truth on actual data: check `biz_107` (0 NaNs on quantity), `biz_103` (zero false positive line items pruned), `biz_123` (all 33,630 orders preserved).
3. Execute independent empirical verification scripts.
4. Render your verdict in `E:\Competitions\ZaloChallenge\.agents\teamwork\challenger_m2\handoff.md`: APPROVE or REJECT.
5. Notify the orchestrator via send_message when complete.
