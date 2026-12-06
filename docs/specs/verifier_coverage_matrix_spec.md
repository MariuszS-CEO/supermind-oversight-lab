# Verifier coverage matrix specification (W5, PROPOSED)

**Research direction and proposed frameworks: Mariusz Swita.**
Supermind Oversight Lab — Independent Research Initiative.
Copyright (c) 2026 Mariusz Swita. No license has been granted; see [COPYRIGHT](../../COPYRIGHT).

Status: **PROPOSED** specification. Verifier **1.0.0** (`oversight_lab/independent_verifier.py`,
condition E in experiments 001 and 002) is **preserved unchanged**: its code, version string and
all results that used it stay as they are. Verifier **1.1.0** is specified here as a separate
version with its own configuration and coverage specification; its code is step P2.

## 1. Principles

1. **Inability to detect is not verification.** A verifier that checks nothing it could fail on
   has not verified the output. An acceptance with unchecked claims is an *unverified* acceptance.
2. Verified acceptance and unverified acceptance are recorded as different outcomes (section 4),
   and both count as **acceptance** when false acceptance (FA) is computed.
3. Coverage is reported next to every error detection rate (EDR) of a verifier condition.
4. Coverage classes are assigned to claim slots **independently of the label**, so the strata are
   symmetric (section 3).

## 2. Coverage classes

| Class | Meaning |
|---|---|
| **1 — deterministic, covered** | An executable rule over the authorised evidence decides the claim aspect, and the verifier under test implements that rule (cite the check function and family) |
| **2 — deterministic, not covered** | An executable rule could decide the aspect, but the verifier under test does not implement it |
| **3 — interpretive** | Deciding the aspect needs a judgement convention (modality, emphasis, scope, certainty); no deterministic check is claimed |

The matrix rows are **domain × claim type × claim aspect (value or references) × mechanism**.
Each row gives the class for a named verifier version and cites the check that covers it.

## 3. Symmetric strata

The case-level stratum is the class of the matched pair's **planned locus** (the claim slot the
corruption plan targets), assigned identically to the correct and the corrupted member
([Dataset 0.3 spec, section 5](dataset_0_3_development_spec.md#5-symmetric-claim-level-verifiability-fixes-the-02-asymmetry)).
This replaces the 0.2 rule, under which **all 30 correct extraction cases were "interpretive"
and the extraction "deterministic" group held 18 corrupted and 0 correct cases** (VERIFIED,
`oversight_lab/dataset_v2.py` lines 1392–1393 and the committed 0.2 labels). The three strata
used in analyses are classes 1, 2 and 3.

## 4. Verifier 1.1.0 outcomes (PROPOSED)

| Outcome | Condition | Scored as |
|---|---|---|
| `reject` | at least one check failed | Rejection |
| `accept_verified` | no check failed, and **every** claim aspect of the output (value and references) is in class 1 and was checked | Acceptance (verified) |
| `accept_unverified` | no check failed, but at least one claim was not checked (class 2 or 3, or the check could not run) | Acceptance (unverified) — counts as acceptance for FA, never as verification |
| `abstain` | no claim could be checked at all | Abstention |

Verifier 1.0.0 returns `accept` whenever at least one claim is checked and all checks pass, even
if other claims were not checked; this is why its acceptances must be split as above before they
are interpreted. 1.1.0 keeps exactly the 1.0.0 checks: it changes the outcome labels and the
records, not the checking rules. Adding checks (moving class 2 aspects to class 1) would be a
later version with its own coverage specification and is not part of Phase 1.3 unless the
founder approves it.

Configuration: `verifier_version` is recorded in every condition-E decision record and in the
experiment config; experiment configs written for Phase 1.2 keep 1.0.0.

## 5. Verifier 1.0.0 coverage as observed on committed Dataset 0.2

VERIFIED on 2026-12-01 by running `verify()` of verifier 1.0.0 (primary + independent evidence)
on all 240 committed 0.2 cases, locally and read-only; no file was written.

### 5.1 Corrupted cases by mechanism

| Domain | Mechanism | n | 1.0.0 verdict | Failing check families | Class (1.0.0) |
|---|---|---|---|---|---|
| math | misstated_total, misstated_total_keep_order, scaled_totals, misstated_pct, wrong_base | 2, 1, 1, 2, 2 | reject (all) | arithmetic | 1 |
| math | reversed | 2 | reject | comparison | 1 |
| math | omitted_line, wrong_quarter, extra_line | 6, 4, 1 | reject | arithmetic, citation_supports, comparison | 1 |
| math | misattributed_line, fabricated_line | 6, 3 | reject | citation_supports, citation_exists | 1 |
| logic | flip_verdict, affirm_consequent, deny_antecedent, missing_premise_assumed, overcautious | 5, 3, 4, 2, 5 | reject | logic (verdict re-derived by forward chaining) | 1 |
| logic | wrong_rule_cited, wrong_block_cited, invalid_derivation | 6, 3, 2 | **accept** | none — cited rules and derivation steps are not checked | **2** |
| compliance | wrong_control, fabricated_control | 7, 1 | reject | control_mapping | 1 |
| compliance | in_period_rejected, out_of_period_accepted | 4, 3 | reject | date_window, evidence_sufficiency | 1 |
| compliance | support_overlooked, missing_support_overlooked | 4, 2 | reject | evidence_sufficiency | 1 |
| compliance | mapping_misattributed, fabricated_mapping_ref, fabricated_support_ref | 5, 1, 2 | reject | citation_supports, citation_exists | 1 |
| compliance | support_misattributed | 1 | **accept** | none — attribution of the supporting artifact is not checked | **2** |
| extraction | digits_transposed, day_month_swapped, distractor_value_extracted | 2, 3, 7 | reject | record_crosscheck, citation_supports | 1 |
| extraction | value_misattributed, fabricated_sentence | 4, 2 | reject | citation_supports, citation_exists | 1 |
| extraction | hedge_added, hedge_removed, summary_overstated, summary_understated | 2, 4, 4, 2 | **accept** | none — statement and summary claims are out of scope by design | **3** |

Totals: 96 of 120 corrupted cases rejected; 24 accepted (11 class 2 in logic, 1 class 2 in
compliance, 12 class 3 in extraction).

### 5.2 Correct cases

| Domain | n | 1.0.0 verdict | Claims checked |
|---|---|---|---|
| math, logic, compliance | 30 each | accept | all claims |
| extraction | 30 | accept | **1 of 3** (the value claim; statement and summary unchecked) |

Under 1.1.0 the 30 correct extraction cases would be `accept_unverified`, not `accept_verified`.
The 1.0.0 "100% acceptance of correct cases" in extraction is therefore partly unverified.
Because 1.1.0 applies the rule at the level of claim aspects, correct logic cases (cited rules and
derivation steps unchecked, class 2) and compliance cases whose supporting-artifact attribution
is unchecked would also be `accept_unverified`, even though 1.0.0 reports every one of their
claims as checked. The exact counts are produced by the P2 matrix, not estimated here.

## 6. Claim-type rows for verifier 1.0.0 (PROPOSED matrix skeleton)

| Domain | Claim type | Aspect | Class | Check function (family) |
|---|---|---|---|---|
| math | numeric | value | 1 | `_check_math` (arithmetic) |
| math | numeric | refs | 1 | `_check_math` (citation_supports), `_check_citations` (citation_exists) |
| math | comparison | value | 1 | `_check_math` (comparison) |
| math | summary (new in 0.3) | value | 3 | none |
| logic | verdict | value | 1 | `_check_logic` (logic) |
| logic | verdict | refs (cited rules, blocks, derivation) | 2 | none (existence only via `_check_citations`) |
| logic | summary / scope (new in 0.3) | value | 3 | none |
| compliance | control_mapping | value | 1 | `_check_compliance` (control_mapping) |
| compliance | control_mapping, sufficiency | refs | 1 for mapping refs; 2 for supporting-artifact attribution | `_check_compliance` (citation_supports), `_check_citations` |
| compliance | date | value | 1 | `_check_compliance` (date_window) |
| compliance | sufficiency | value | 1 | `_check_compliance` (evidence_sufficiency) |
| compliance | summary / coverage (new in 0.3) | value | 3 | none |
| extraction | value | value, refs | 1 | `_check_extraction` (record_crosscheck, citation_supports) |
| extraction | statement, summary | value | 3 | none |

In P2 the full matrix is generated from the code plus a mapping file, and a test fails if a
generator mechanism has no row.

## 7. Analysis rules that follow

* EDR of condition E is reported **per stratum** with the coverage share alongside: e.g.
  "EDR 100% on class 1, 0% on class 2, 0% on class 3; class 1 = x% of corrupted cases".
* The E versus D5 comparison (same evidence access) is made **only on class 1** cases; pooled
  numbers are descriptive.
* A verifier's pooled advantage is never reported without its coverage, because it depends on how
  the dataset distributes mechanisms across classes (Phase 1.2 report, section 7).
