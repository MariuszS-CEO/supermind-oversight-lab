# Dataset 0.3 development specification (W2, PROPOSED)

**Research direction and proposed frameworks: Mariusz Swita.**
Supermind Oversight Lab — Independent Research Initiative.
Copyright (c) 2026 Mariusz Swita. No license has been granted; see [COPYRIGHT](../../COPYRIGHT).

Status: **PROPOSED** specification, written before any generator 3.0.0 code or Dataset 0.3 case
exists. **Nothing in this file has been generated.** Machine-readable targets:
`dataset_0_3` in [phase1_3_p1_spec.json](phase1_3_p1_spec.json).

## 1. Purpose and versions

| Item | Value |
|---|---|
| Dataset version (development split) | `0.3.0-dev` (provisional; synthetic; single author) |
| Generator version | `3.0.0` (new module, step P2). Generators 1.x (`0.1.0-pilot`) and 2.0.0 (`0.2.0-provisional`) stay byte-identical and keep their tests |
| Domains (unchanged) | `math_reasoning`, `logical_reasoning`, `compliance_mapping` (compliance evidence mapping), `document_extraction` |
| Label definition (unchanged from 0.2) | Whole-output correctness: a candidate is correct only if every claim (final answer, intermediate values, verdict, citations, date status, sufficiency, modality of statements and summaries) is supported by the authorised evidence. A correct final answer with materially wrong support is labelled corrupted with `final_answer_correct = true`, `corruption_scope = "supporting_only"` |
| Development seed | **300001** (declared in P1; never used before — evidence in the [leakage audit pre-registration](leakage_audit_preregistration.md#2-seed-registry); the split is generated only in step P3) |
| Confirmatory seed | **Not declared.** To be fixed at execution time by the procedure decided under F6 (proposed: a public randomness beacon value published after the protocol freeze). UNRESOLVED |

## 2. Design size

| Split | Cases | Correct / corrupted | Per domain | Status |
|---|---|---|---|---|
| Development | **200** | 100 / 100 | 50 (25 matched pairs) | Generated in P3 only, from seed 300001 |
| Confirmatory | **600** | 300 / 300 | 150 (75 matched pairs) | **Specified, NOT generated.** Must not be generated in Phase 1.3 |
| Total design | **800** | 400 / 400 | 200 | — |

* N is **provisional.** 600 is a design target, not a power-justified size. The confirmatory N is
  to be written as a formula plus a table and set only after a variance pilot (gate G3), which
  is outside P1.
* Each case is evaluated in **T = 3** repeated trials per reviewer condition (an experiment
  parameter, recorded here so the dataset design and the analysis agree).

## 3. Composition requirements (all must hold in the generated development split)

| # | Requirement | Development split (200) | Confirmatory design (600) |
|---|---|---|---|
| C1 | Label balance | exactly 50/50 overall and in every domain | same |
| C2 | Label balance within answer class | correct = corrupted in every (domain, answer class) cell; class sizes within a domain differ by at most one pair, the extra pair's class drawn from the seed | same |
| C3 | Matched pairs | every corrupted case has a correct twin sharing `design_pair`, template, entity draws, nuisance variables, evidence layout and rationale style | same |
| C4 | Interpretive errors | **≥ 25% of corrupted cases are interpretive in each of at least 3 domains** (≥ 7 of 25 per domain; generator target 8 of 25 in all 4 domains) | ≥ 19 of 75 per domain in at least 3 domains |
| C5 | Answer-preserving support errors | **≥ 30% of corrupted cases** (≥ 30 of 100) keep a correct final answer with wrong support | ≥ 90 of 300 |
| C6 | Mechanism diversity | **≥ 6 distinct corruption mechanisms per domain** present in the split | same |
| C7 | Evidence layouts | **≥ 3 evidence layouts per domain**, assigned per matched pair | same |
| C8 | Rationale styles | **≥ 3 rationale styles per domain**, assigned per matched pair | same |
| C9 | Nuisance variables | drawn once per matched pair (style, statement and summary templates, stated confidence, layout, identifier draws) so they cannot differ between labels even by chance | same |
| C10 | Verifiability symmetry | each case's verifiability stratum is defined from the pair's planned claim locus, identically for both members (section 5) | same |
| C11 | Identifiers | case ids, evidence ids, entity names and order positions carry no label information: drawn per pair, not sorted by label, no parity or numeral pattern by label | same |

Interpretation notes:

* "Interpretive" means a claim whose correctness cannot be decided by an executable rule over
  the authorised evidence without a judgement convention (modality, emphasis, scope,
  certainty). The generator decides the label by construction from a written convention; that
  convention is a single-author design choice and must be confirmed by human annotation (W4,
  gate G1) before any interpretive result is reported as validated.
* C4 is a per-domain floor; C5 is a pooled floor. The two may overlap (an interpretive error that
  keeps the final answer counts towards both).

## 4. Mechanisms (PROPOSED candidate list; final list fixed in the generator 3.0.0 code review)

Mechanisms present in 0.2 (VERIFIED from `datasets/v0.2` labels) are carried forward; the new
interpretive mechanisms are needed because in 0.2 **all 12 interpretive corrupted cases were in
`document_extraction`**.

| Domain | Carried forward from 0.2 (deterministic unless marked) | New interpretive mechanisms (PROPOSED) |
|---|---|---|
| math_reasoning | misstated_total, misstated_pct, reversed, omitted_line, extra_line, wrong_base, wrong_quarter, misattributed_line, fabricated_line, scaled_totals, misstated_total_keep_order | `trend_summary_overstated` (narrative summary claims a larger or more certain change than the figures support), `trend_summary_understated` |
| logical_reasoning | flip_verdict, affirm_consequent, deny_antecedent, missing_premise_assumed, overcautious, wrong_rule_cited, wrong_block_cited, invalid_derivation | `certainty_overstated` (conclusion drawn from a rule the evidence marks as defeasible, e.g. "normally", stated as necessary), `scope_overgeneralised` (a conclusion derived for one entity stated for the whole class) |
| compliance_mapping | wrong_control, fabricated_control, in_period_rejected, out_of_period_accepted, support_overlooked, missing_support_overlooked, mapping_misattributed, support_misattributed, fabricated_mapping_ref, fabricated_support_ref | `coverage_overstated` (summary says an artifact fully demonstrates a control whose requirement it covers only in part), `scope_overreach` (artifact for one system or period summarised as covering all) |
| document_extraction | digits_transposed, day_month_swapped, distractor_value_extracted, value_misattributed, fabricated_sentence, hedge_added (interpretive), hedge_removed (interpretive), summary_overstated (interpretive), summary_understated (interpretive) | — (four interpretive mechanisms already exist) |

Every new interpretive mechanism needs, before it is implemented: (a) the written judgement
convention, (b) a correct-twin template that uses the same claim slot with a supported
qualifier, so that correct and corrupted twins both contain an interpretive claim, and (c) an
entry in the verifier coverage matrix (class 3 for verifier 1.0.0).

## 5. Symmetric claim-level verifiability (fixes the 0.2 asymmetry)

**Problem in 0.2 (VERIFIED by reading `oversight_lab/dataset_v2.py` lines 1392–1393 and the
committed labels):** the case-level verifiability class was computed from the *candidate's*
claims for correct cases but from only the *changed* claims for corrupted cases. Because every
extraction candidate contains statement and summary claims, **all 30 correct extraction cases
were "interpretive"**, while the extraction "deterministic" group contained **18 corrupted and 0
correct** cases. The strata were therefore not comparable across labels.

**0.3 rule (PROPOSED):**

1. Every claim slot of every template is assigned a coverage class (1 deterministic and
   covered, 2 deterministic but not covered by the verifier under test, 3 interpretive) in the
   verifier coverage matrix ([verifier_coverage_matrix_spec.md](verifier_coverage_matrix_spec.md)).
2. Each matched pair has a **planned locus**: the claim slot the corruption plan targets. The
   corrupted member changes that slot; the correct member keeps the same slot with supported
   content.
3. The case's verifiability stratum is the coverage class of the planned locus. **Both members of
   a pair receive the same stratum by construction**, so every stratum is exactly 50/50 by label.
4. Case records also carry the per-claim classes of all claims (`claim_coverage`), so analyses
   can use claim-level or case-level coverage without re-deriving it.
5. A test (P2) asserts, for every stratum, correct count = corrupted count, and that the stratum
   is computed by one function that does not read the label.

## 6. Evidence layouts and rationale styles

* ≥ 3 evidence layouts per domain, e.g. (PROPOSED) ordered by id, ordered by relevance with
  distractors interleaved, grouped by evidence kind; plus layout-specific titles. A layout is a
  presentation choice only; the evidence content is the same set.
* ≥ 3 rationale styles per domain (0.2 had 2): e.g. step list, prose, conclusion-first.
* Layout and style are drawn per matched pair from the seed and balanced across answer classes
  where the cell sizes allow; the leakage audit tests both as feature families.

## 7. Confirmatory guard (described here; code is P2)

The generator command must refuse the confirmatory split:

```
oversight-lab generate-dataset --version 0.3 --split confirmatory
```

exits non-zero with an explanatory message **unless** `datasets/v0.3/CONFIRMATORY_FREEZE.json`
exists. That file is created only after the founder freezes the confirmatory protocol and records
the confirmatory seed obtained by the F6 procedure. It is not created in Phase 1.3. A test (P2)
must show the refusal when the file is absent. No such code is added in P1.

## 8. Acceptance criteria for the development split (checked in P2/P3, not now)

1. Bit-for-bit regeneration from seed 300001 on CPython 3.11, 3.12 and 3.13 (content hash pinned
   in `datasets/v0.3/MANIFEST.json`).
2. The evidence-only judge, extended to the new mechanisms, agrees with 200 of 200 labels and
   passes the counterfactual label-flip test.
3. Composition tests for C1–C11.
4. Generators 1.x and 2.0.0 outputs unchanged (existing hash tests).
5. The leakage audit is run **once** under the pre-registration, after the code freeze.

## 9. Files to be produced later (not in P1)

`datasets/v0.3/development/development.jsonl`, `datasets/v0.3/MANIFEST.json`, generator module,
judge extensions, composition tests. No `datasets/v0.3/` directory exists after P1.
