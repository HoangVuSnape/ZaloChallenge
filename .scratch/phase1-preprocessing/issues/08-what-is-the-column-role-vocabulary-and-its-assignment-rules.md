# What is the column-role vocabulary and its assignment rules

Type: grilling
Status: resolved
Blocked by: 01, 15
Map: [map.md](../map.md)

## Question

What optional column-role hints should be exposed for business-data discovery, and how are they inferred from headers, values and README context? Decide how unknown, conflicting and multiple candidates are represented without imposing a universal business schema or treating hints as ground truth. HITL.

## Related decision

Per [What is the business-data preparation contract](15-what-is-the-business-data-preparation-contract.md), guessed roles must not gate access to source values, and interpretations must expose uncertainty and evidence.

## Answer

Decided with the driver and confirmed as a whole on 2026-11-08.

- Expose an extensible vocabulary of stable, optional column-role hints, not a universal schema or a required role for every column. Begin with families for identifiers and names; dates and associated events; quantities, units, prices, amounts, ratios and factors; categories and statuses; and descriptive attributes such as notes, addresses and phone numbers. These are families, not an exhaustive fixed list. Distinguish role kind from associated entity or event: an identifier or date may be recognized even when its entity or event remains unknown. Exact names and data shapes belong to the consumer-interface decision.
- Generate candidates using generic, reproducible rules over header variants and value patterns, with README and table context when available and applicable to the source scope. Header, values and README are evidence, not individually conclusive. Preserve conflicting as well as supporting evidence and avoid inferring business measures or formulas from names alone.
- Allow complementary hints and competing interpretations for a column. Expose candidates, evidence, source locations, examined scope, structural assumptions and exceptions. Distinguish not processed, examined but unknown, ambiguous and preferred interpretations, and separately disclose partial or failed processing. A preferred candidate is still a hint and requires supporting evidence and a rule evaluated on train or self-generated cases; a numerical confidence score is not required without evaluation. One candidate does not establish that other meanings are impossible.
- Scope hints to the examined column and candidate table region, including source positions and dependence on uncertain header or sheet interpretations. Preserve access to original values independently of all hints. Similar roles do not establish compatible sheets, units, keys, joins, conversion semantics or application of the runtime rulebook. Relationship and conversion representation remains for the lookup ticket; business rules remain in Phase 2.
- Evaluate using train and self-generated examples, including ambiguous headers, conflicting README, numeric-looking codes and unfamiliar columns. Assess missed candidates, incorrect preferred candidates, provenance and cost. Sampling, metrics and thresholds belong to the quality ticket. Optional local model assistance may propose source-grounded candidates but is not the default without measured benefit; it must preserve uncertainty and obey the total inference-model and runtime limits.

Evidence: the [raw-table profile](../../../docs/02_data_normalization/00_raw_table_profile.md) observes varied Vietnamese and English headers and explicitly warns that similar labels need not share meaning. Its candidate heuristics do not establish role accuracy or prevalence in private test. The official [Data](../../../docs/00_reviews/Official_competition_rules.md) describes unseen business types and split-specific rulebooks. No implementation, fixed complete vocabulary, calibrated confidence or measured accuracy is asserted here.

## Comments

### Round 1 — 2026-11-08

Agreed with the driver:

- Use an extensible vocabulary of stable role names as optional hints, not a mandatory universal schema. A column may have no assigned role; exact vocabulary and granularity remain to be decided.
- Combine header, value-pattern and README context as scoped evidence. Preserve conflicting evidence; no individual signal is universally authoritative. Role hints do not establish business formulas or replace the runtime rulebook.

### Round 2 — 2026-11-08

Agreed with the driver:

- Start with extensible, broad families covering identifiers and names; dates and events; quantities, units, prices, amounts, ratios and factors; categories and statuses; and descriptive attributes such as notes, addresses and phone numbers. Specific business meanings require evidence; these hints do not establish business-rule measures.
- A column may carry multiple complementary hints or competing candidate interpretations. Preserve competing possibilities and their evidence when the intended meaning is unresolved rather than forcing one role.

### Round 3 — 2026-11-08

Agreed with the driver:

- Generate candidates using generic header and value-pattern rules, with scoped README and table context where available. Preserve supporting and conflicting evidence; no individual signal is conclusive.
- Expose candidates, evidence and examined scope; distinguish not processed, examined but unknown, ambiguous, preferred and failed or incomplete work. Completion is separate from interpretation status. A preferred hint requires supporting evidence and an evaluated rule; numeric confidence is not mandatory.
- Evaluate on train and self-generated cases, including ambiguous headers, conflicting README, numeric-looking codes and unfamiliar columns. Measure missed candidates, wrong preferred candidates, provenance and cost. Optional local model assistance is not a default without evidence of benefit; all inference models and work count toward the challenge limits. The quality ticket owns concrete sampling, metrics and thresholds.

### Round 4 — 2026-11-08

Agreed with the driver:

- Distinguish the role kind from its associated entity or event when presenting hints. Either aspect can remain unknown; the consumer-interface ticket determines the concrete names and data shape.
- Scope hints to the examined column and candidate table region, source positions, and structural assumptions. Preserve unexamined portions and exceptions. Similar roles across sheets do not establish compatibility, units, keys, joins or conversion semantics; the lookup and conversion ticket owns those relationship decisions.
