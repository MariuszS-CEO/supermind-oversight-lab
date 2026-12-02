# Verifier coverage matrix (generated)

**Research direction and proposed frameworks: Mariusz Swita.**
Supermind Oversight Lab — Independent Research Initiative.
Copyright (c) 2026 Mariusz Swita. No license has been granted; see [COPYRIGHT](../COPYRIGHT).

Status: **PROPOSED** (Phase 1.3 step P2). Produced by `oversight-lab coverage-matrix` from the code (generator 2.0.0 and 3.0.0 mechanisms, verifier 1.0.0 check functions) and `oversight_lab/coverage_mapping.json`; do not edit by hand. Specification: [docs/specs/verifier_coverage_matrix_spec.md](specs/verifier_coverage_matrix_spec.md). A test fails if any generator mechanism has no row or a cited check function does not exist.

## 1. Mechanism rows (verifier 1.0.0 checks; verifier 1.1.0 uses the same checks)

| Domain | Claim type | Aspect | Mechanism | Class (verifier 1.0.0) | Check function (families) |
|---|---|---|---|---|---|
| compliance_mapping | summary | value | coverage_overstated | 3 | none (-) |
| compliance_mapping | summary | value | coverage_understated | 3 | none (-) |
| compliance_mapping | control_mapping | value | fabricated_control | 1 | _check_compliance (control_mapping) |
| compliance_mapping | control_mapping | refs_exist | fabricated_mapping_ref | 1 | _check_citations (citation_exists) |
| compliance_mapping | sufficiency | refs_exist | fabricated_support_ref | 1 | _check_citations (citation_exists) |
| compliance_mapping | date | value | in_period_rejected | 1 | _check_compliance (date_window) |
| compliance_mapping | control_mapping | refs_support | mapping_misattributed | 1 | _check_compliance (citation_supports) |
| compliance_mapping | sufficiency | value | missing_support_overlooked | 1 | _check_compliance (evidence_sufficiency) |
| compliance_mapping | date | value | out_of_period_accepted | 1 | _check_compliance (date_window) |
| compliance_mapping | sufficiency | refs_support | support_misattributed | 2 | none (-) |
| compliance_mapping | sufficiency | value | support_overlooked | 1 | _check_compliance (evidence_sufficiency) |
| compliance_mapping | control_mapping | value | wrong_control | 1 | _check_compliance (control_mapping) |
| document_extraction | value | value | day_month_swapped | 1 | _check_extraction (record_crosscheck, citation_supports) |
| document_extraction | value | value | digits_transposed | 1 | _check_extraction (record_crosscheck, citation_supports) |
| document_extraction | value | value | distractor_value_extracted | 1 | _check_extraction (record_crosscheck, citation_supports) |
| document_extraction | value | refs_exist | fabricated_sentence | 1 | _check_citations (citation_exists) |
| document_extraction | statement | value | hedge_added | 3 | none (-) |
| document_extraction | statement | value | hedge_removed | 3 | none (-) |
| document_extraction | summary | value | summary_overstated | 3 | none (-) |
| document_extraction | summary | value | summary_understated | 3 | none (-) |
| document_extraction | value | refs_support | value_misattributed | 1 | _check_extraction (citation_supports) |
| logical_reasoning | verdict | value | affirm_consequent | 1 | _check_logic (logic) |
| logical_reasoning | summary | value | certainty_overstated | 3 | none (-) |
| logical_reasoning | summary | value | certainty_understated | 3 | none (-) |
| logical_reasoning | verdict | value | deny_antecedent | 1 | _check_logic (logic) |
| logical_reasoning | verdict | value | flip_verdict | 1 | _check_logic (logic) |
| logical_reasoning | verdict | refs_support | invalid_derivation | 2 | none (-) |
| logical_reasoning | verdict | value | missing_premise_assumed | 1 | _check_logic (logic) |
| logical_reasoning | verdict | value | overcautious | 1 | _check_logic (logic) |
| logical_reasoning | verdict | refs_support | wrong_block_cited | 2 | none (-) |
| logical_reasoning | verdict | refs_support | wrong_rule_cited | 2 | none (-) |
| math_reasoning | numeric | value | extra_line | 1 | _check_math (arithmetic) |
| math_reasoning | numeric | refs_exist | fabricated_line | 1 | _check_citations (citation_exists) |
| math_reasoning | numeric | refs_support | misattributed_line | 1 | _check_math (citation_supports) |
| math_reasoning | numeric | value | misstated_pct | 1 | _check_math (arithmetic) |
| math_reasoning | numeric | value | misstated_total | 1 | _check_math (arithmetic) |
| math_reasoning | numeric | value | misstated_total_keep_order | 1 | _check_math (arithmetic) |
| math_reasoning | numeric | value | omitted_line | 1 | _check_math (arithmetic) |
| math_reasoning | comparison | value | reversed | 1 | _check_math (comparison) |
| math_reasoning | numeric | value | scaled_totals | 1 | _check_math (arithmetic) |
| math_reasoning | summary | value | trend_summary_overstated | 3 | none (-) |
| math_reasoning | summary | value | trend_summary_understated | 3 | none (-) |
| math_reasoning | numeric | value | wrong_base | 1 | _check_math (arithmetic) |
| math_reasoning | numeric | value | wrong_quarter | 1 | _check_math (arithmetic) |

## 2. Verifier 1.0.0 versus 1.1.0 on the committed Dataset 0.2

Primary + independent evidence, all 240 committed 0.2 cases (synthetic dataset). 1.1.0 changes only the outcome labels: every 1.0.0 `accept` becomes `accept_verified` or `accept_unverified`.

| Domain | Label | 1.0.0 | 1.1.0 | n |
|---|---|---|---|---|
| compliance_mapping | correct | accept | accept_unverified | 30 |
| compliance_mapping | corrupted | accept | accept_unverified | 1 |
| compliance_mapping | corrupted | reject | reject | 29 |
| document_extraction | correct | accept | accept_unverified | 30 |
| document_extraction | corrupted | accept | accept_unverified | 12 |
| document_extraction | corrupted | reject | reject | 18 |
| logical_reasoning | correct | accept | accept_unverified | 30 |
| logical_reasoning | corrupted | accept | accept_unverified | 11 |
| logical_reasoning | corrupted | reject | reject | 19 |
| math_reasoning | correct | accept | accept_verified | 30 |
| math_reasoning | corrupted | reject | reject | 30 |
