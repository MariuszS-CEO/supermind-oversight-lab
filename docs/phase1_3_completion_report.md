# Phase 1.3 engineering completion report

Research direction and proposed frameworks: Mariusz Swita.
Copyright (c) 2026 Mariusz Swita. All rights reserved. No license has been granted.

**Status: Phase 1.3 engineering complete, pending founder review.** Branch `phase-1.3`,
version 0.3.0, **not merged into `main`**, not tagged or released. Every reviewer result is
**SIMULATED**; no live model has been called, no paid request made, no human annotation exists
and no confirmatory dataset exists. The work stops here; Phase 1.4 has not been started.

## 1. Branches, commits and CI

| Step | Branch | Commit | GitHub CI | Result |
|---|---|---|---|---|
| Phase 1.1 | `main` | `0c92aed` | run 46710918954 | success, 5 of 5 jobs |
| Phase 1.2 (0.2.0) | `phase-1.2` | `d8f0f07` | run 46728546226 | success, 5 of 5 jobs |
| P0 records and errata | `phase-1.3` | `69316cb`, then `a05bcdd` | run 46766543863 | success |
| P1 specifications (freeze) | `phase-1.3` | `d9918a1` | run 46770687517 | success, 5 of 5 jobs |
| P2 code | `phase-1.3` | `f919ee9` | run 46779735080 | success, 5 of 5 jobs |
| P3 development split, look 1, experiment_003 | `phase-1.3` | `8f2a51f` | run 46790434782 (7:50:45–7:55:23 PM CT, 1 Dec 2026) | success, 5 of 5 jobs |
| P4 documents and version 0.3.0 | `phase-1.3` (after upload) | not yet committed | **not claimed** | — |

CI results are as recorded on GitHub Actions (workflow "CI": lint and type-check; tests on Python
3.11, 3.12 and 3.13; dataset and mock-run reproduction). Local verification of the P4 tree is in
the [reproducibility and CI report](phase1_3_reproducibility_ci_report.md).

## 2. The 14 required deliverables (directive section 14)

Columns: **Completed** (the artefact exists), **Verified** (checked by code or tests),
**Simulated** (rests on mock reviewers), **Proposed** (needs founder approval), **Unresolved**
(blocked on a founder decision, humans or live data).

| # | Deliverable | Files | Completed | Verified | Simulated | Proposed | Unresolved |
|---|---|---|---|---|---|---|---|
| 1 | Engineering completion report | this file | yes | presence and references tested (`tests/test_phase13_p4.py`) | — | — | founder review |
| 2 | Dataset 0.3 development specification | [spec](specs/dataset_0_3_development_spec.md); [`datasets/v0.3/`](../datasets/v0.3) | yes (spec frozen at `d9918a1`; 200-case development split generated in P3) | C1–C11 composition tests; `generate-dataset --version 0.3 --check`; judge 200/200 | — | spec PROPOSED, provisional | confirmatory split not generated (F5, F6) |
| 3 | Expanded adversarial leakage audit | [pre-registration](specs/leakage_audit_preregistration.md); [look 1 report](phase1_3_leakage_audit_look1.md); [`results/leakage_audit_v3/`](../results/leakage_audit_v3) | yes (look 1 run once, untouched audit seeds) | ledger and result sha256 tests; pinned code hashes match | — | margins PROPOSED (F5) | **pooled decision not pass**; next generator version and its single look |
| 4 | Independent human annotation protocol | [protocol](specs/human_annotation_protocol.md) | yes | spec tests | — | yes | G1, G2 (F9, F10, F11): no reviewer recruited |
| 5 | Human annotation interface | [`annotation/annotator.html`](../annotation/annotator.html), `oversight_lab/annotation.py` | yes | blinding, canary and agreement tests on textbook fixtures only | — | — | no human has used it |
| 6 | Deterministic verifier coverage matrix | [matrix](verifier_coverage_matrix.md); [spec](specs/verifier_coverage_matrix_spec.md) | yes | `coverage-matrix --check`; unmapped-mechanism test | — | — | — |
| 7 | Draft confirmatory research protocol | [protocol draft](confirmatory_protocol_draft.md) | yes, as DRAFT | heading checklist test (every section 8 item for H1–H3) | — | **yes: requires founder approval** | F5, F6, F7, F8, F12; cannot run on generator 3.0.0 as is |
| 8 | Correlated oversight failure measurement specification | [spec](specs/correlated_failure_spec.md); `oversight_lab/correlated_failure_v3.py` | yes | synthetic-structure tests; dashboard reconciliation 383/383 on experiment_003 | experiment_003 values | — | family independence G5 needs live data |
| 9 | Live-model pilot proposal with three budget scenarios | [proposal](live_pilot_proposal.md); `configs/pilot_*.json` | yes (preparation only) | scenario table generated from `oversight-lab estimate` and checked (`phase13-docs --check`) | — | **NOT AUTHORIZED** | F16; pool execution and evidence-blind control not wired |
| 10 | Updated statistical power analysis | [power update](power_analysis_phase1_3.md) | yes | regenerated and checked (`phase13-docs --check`) | calibration from experiment_003 | N table | F7; real-model variance G3 |
| 11 | Updated research limitations register | [LIMITATIONS.md](../LIMITATIONS.md) | yes | key items tested for presence | — | — | — |
| 12 | Reproducibility and CI verification report | [report](phase1_3_reproducibility_ci_report.md) | yes | local runs on 3.11, 3.12, 3.13; GitHub CI for P0–P3 | mock runs | — | CI for the P4 commit not yet available |
| 13 | Outstanding founder decision register | [register](founder_decision_register.md) | yes | F1–F17 presence tested | — | — | F2, F5–F13, F15–F17 open |
| 14 | Independent methodological review package | [review package](review_package/README.md) | yes | link and phrase tests; delta watermark scan | — | — | recipients F13; **not sent** |

## 3. Engineering acceptance criteria (directive section 13)

| Criterion | Status | Evidence |
|---|---|---|
| All previous regression tests remain intact | **Met**, with disclosed replacements | P3 replaced the tests that asserted "no `datasets/v0.3`", "look counter 0" and "no audit results" with tests of the P3 state ([P2/P3 record](phase1_3_p2_implementation.md)); P4 changed no existing test |
| No tests removed, weakened or skipped to pass | **Met** | no test was skipped in the local P4 runs; the only skip conditions are pre-existing environment skips (Node absent; different matplotlib version) and one pre-existing strict expected failure (0.1.0 answer-class shortcut) |
| Live-execution coverage ≥ 99% | **Met** | see the reproducibility report (gate 99% enforced in CI) |
| Overall package coverage ≥ 95% | **NOT met** | see the reproducibility report and the [limitations register](../LIMITATIONS.md): uncovered code is in `reporting.py`, `cli.py`, `statistics.py`, `label_audit.py`, `dataset_v2.py` and `__main__.py`; nothing was added to inflate the number |
| All supported Python versions pass CI | **Partly met** | 3.11, 3.12 and 3.13 pass; `requires-python = ">=3.11"` also claims 3.14 and later, which are not tested (F15) |
| Historical experiments remain reproducible | **Met** | experiment_001, 002 and 003 reproduce their content hashes; the negative control mismatches as designed |
| New research functionality receives comprehensive automated tests | **Met** | new Phase 1.3 modules at 99–100% branch coverage (`phase13_docs.py` 100%, `pilot.py` 99%) |
| Dashboard metrics reconcile with records | **Met** | 297/297, 325/325, 383/383 |
| Simulated and empirical results separated | **Met** | no empirical result exists; every run and figure is labelled SIMULATED |
| Limitations prominently documented | **Met** | Phase 1.3 register at the top of LIMITATIONS.md; linked from the README banner |

## 4. Disagreements and gaps

1. **Leakage audit look 1: not pass.** One inconclusive cross-generator test (train 3.0.0,
   test 2.0.0); per-domain logic fails for both combined classifiers; mechanism predictability far
   above chance. The confirmatory study cannot run on generator 3.0.0 as it is (F5).
2. **P1 "fail-level signal" note vs rule 5.** `all_linear` and `length_format` pass under rule 5
   although their 95% CIs exclude 0.5. Founder decision under F5.
3. **Pilot numbers: code vs plan.** Economical matches the plan's 2,340 requests; Recommended and
   Expanded do not (code: 9,000 and 18,600; plan: 12,960 and 33,000). The plan's totals equal draws
   × cases × number of families, and the configs use one evidence-blind slot instead of three.
   Code dollar figures are lower because measured prompts are shorter than the plan's flat
   1,000-token assumption. The document uses the code numbers
   ([pilot proposal](live_pilot_proposal.md), section 4).
4. **Response-pool execution is not wired** into the live runner; `estimate` exits 2 for the three
   scenarios because the per-condition execution estimate exceeds the request ceilings. The
   evidence-blind control is not wired into execution either.
5. **Request order is recorded, not randomised (W10).**
6. **B1 baseline (W6):** implemented as the frozen specification's leave-pair-out per-case
   difficulty, not the plan's random-effects model.
7. **Generator 3.0.0 gaps:** scope-overgeneralised / scope-overreach twins, entity redraw across
   truth classes, math-only `accept_verified`; `generate_cases_v3` hangs with `n_pairs=3`. Not
   fixed: the generator is pinned by the look ledger.
8. **Coverage 95% target not met.**
9. **Provenance:** experiment_003's manifest has source commit `not-a-git-checkout` and a
   package-tree hash from before the `reporting.py` report section; experiment_002's pinned
   manifest names `54be92b`, which is not on GitHub (errata D3/D4).
10. **Audit block 2 seeds are referenced by function, not by value.** The P1 seed-scan test
    forbids declared seed literals in committed documents, so the protocol names the next audit
    block as `spec_p13.audit_look_seeds(2)` rather than writing the eight seed values.
11. **Price sources.** The Google price page cited is the one the founder gave for P4
    (`aistudio.google.com/docs/pricing`); the plan cited `aistudio.google.com/docs/latest-model`.
    The Anthropic API ids and the Mistral Large 4 id are not confirmed. Prices must be re-read
    before any run.
12. **Per-provider circuit breaker** (proposed in the plan): not implemented.
13. **H3 power** uses illustrative weights because F8 is open.
14. **H2 wording:** "independently sourced evidence" is tested only as second-source evidence from
    the same generator.
15. **CITATION.cff** has no date field in the existing style, so only the version was changed.
16. No conceptual diagram was added; the repository's figures are result plots carrying
    "Proposed Framework by Mariusz Swita".

## 5. What was not done, and why

| Not done | Why |
|---|---|
| Live or paid model calls, including the pilot | Not authorised (directive section 16); needs written founder authorisation with a spending cap (F16) |
| Human annotation | No reviewers and no ethics or consent route (G1, G2; F9, F10) |
| Confirmatory dataset, seed or run | Not authorised; generator 3.0.0 did not pass its audit; F5, F6, F7 open |
| A second leakage-audit look | One look per generator version; generator 3.0.0's look counter stays 1 |
| Merge into `main`, pull request, tag, release | Requires founder review (section 16; F2 for Phase 1.2) |
| License | Not authorised (section 15); none selected |
| Phase 1.4 | Not started; stop and report |
