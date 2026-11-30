# Is mining public-test questions for the teencode dictionary allowed

Type: grilling
Status: resolved
Map: [map.md](../map.md)

## Question

The dictionary plan uses unlabelled public-test questions. Rule 6 and the Docker guide forbid training on public/private test data. Does extracting abbreviation tokens from public-test question text count as that? Decide: allowed as-is, allowed only with a declaration in `data_manifest.json`, ask aichallenge@zalo.me first, or drop the public-test source. HITL.

## Answer

Decided by the driver (2026-11-08): **drop public-test questions** as a dictionary source. Sources are open-source Vietnamese dictionaries from the internet (licence check only; contest rules don't apply to them), train questions, and safe self-generated variants. This removes any Rule 6 risk.

## Review note

Review 2026-11-08: The driver decision remains valid for dictionary construction; public-test question text was used earlier only for descriptive aggregate profiling, not as a dictionary source or for tuning. Do not generalize the decision into a legal conclusion about all uses of public-test data.
