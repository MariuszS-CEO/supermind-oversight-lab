# Phase 1.3 P2: implementation record (code only)

Status: **P2 code on branch `phase-1.3`. This text does not claim a CI result for the P2 commit.** Everything below is code and
tests. No Dataset 0.3 file, no confirmatory split, no leakage-audit look, no human annotation and
no live or paid model call exists. All runs mentioned here are SIMULATED (mock reviewers or fake
transports in temporary directories).

The P1 specifications in `docs/specs/` are frozen (P1 freeze commit `d9918a1` on `phase-1.3`) and
were not edited. Where code cannot implement a specification sentence exactly, the sentence is
listed under "Gaps" with the reason; the specification still governs.

Copyright (c) 2026 Mariusz Swita. All rights reserved.

## Seed rule

Code never writes a declared seed as a literal. Every Phase 1.3 seed (development seed, design,
audit, annotation-reserved and audit-analysis ranges, and the assigned audit seeds) is read from
`docs/specs/phase1_3_p1_spec.json` through `oversight_lab/spec_p13.py`. The P1 seed-scan test
(`tests/test_phase13_specs.py`) keeps enforcing this for every new file.

Tests use only these seeds, all outside every declared and used range (checked by
`test_recorded_test_seeds_are_outside_the_registry`):

| Seeds | Purpose |
|---|---|
| 41001 | development-size composition (200 cases) |
| 41002 | confirmatory-size composition (600 cases, in memory; not the confirmatory split) |
| 41003 | small generator fixtures |
| 41011–41014 | verifier 1.1.0 and coverage matrix |
| 41021 | outcomes and escalation |
| 41031–41036 | correlated-failure metrics (synthetic reviewers) |
| 41041–41042 | annotation packets and agreement |
| 41051–41056 | leakage-audit machinery (synthetic pools) |
| 41061 | v3 metric block on generated cases |

Manual smoke checks (not tests, nothing committed) used 41101–41103, 41111–41116 and 41201–41203.

The development seed is consumed only in memory by
`test_development_split_is_reproduced_bit_for_bit`, which pins the JSONL sha256
`d1fd022d3b9ca579acd081a0e49f9d977f6366e66ea59a69ef6824b64f9ad39c` and writes nothing into the
repository. No audit, annotation-reserved or audit-analysis seed is consumed by any test:
`generate_split` refuses them, and the leakage code refuses audit seeds without the look token.

## Workstreams against the specification

| Workstream | Implemented | Module(s) | Spec |
|---|---|---|---|
| W2 generator 3.0.0 | development split generated in memory, bit-for-bit (pinned hash); confirmatory guard refuses without `CONFIRMATORY_FREEZE.json` and refuses an invalid or seed-reusing freeze file; writing under `datasets/` refused by default; 2.0.0 and 0.1.0 outputs unchanged (hash tests); judge 3.0.0 with a label-flip test (200/200 agreement); composition tests for every C-rule C1–C11 on development and confirmatory sizes | `dataset_v3.py`, `judge_v3.py`, `cli.py` (`generate-dataset --version 0.3 --split ... --out`) | `dataset_0_3_development_spec.md` |
| W3 leakage-audit code | pair-cluster bootstrap (cluster = design pair within seed, stratified by domain), within-pair permutation (two-sided), TOST decision pass / fail / inconclusive with the pre-registered margins, all feature families except embeddings, inverted-score (orientation) and balance-exploitation adversaries, evidence-blind heuristics, generator 2-vs-3 hooks, look ledger with counter = 0 | `leakage_audit_v3.py` | `leakage_audit_preregistration.md` |
| W4 annotation interface | packet builder (blinding, opaque ids, per-packet shuffle, matched-pair separation across reviewers, scorer-only key in a separate directory), static offline HTML+JS that refuses dashboard, scorer and key files, Cohen's kappa and Krippendorff's alpha (nominal / ordinal / interval) checked against textbook fixtures, pair-cluster bootstrap CIs, Clopper–Pearson label-error bounds, canary tests; records from fixtures are marked `test_fixture` and refused by label validation | `annotation.py`, `annotation/annotator.html` | `human_annotation_protocol.md` |
| W5 verifier 1.1.0 | new module and config; 1.0.0 file unchanged (hash test); verdicts reject / accept_verified / accept_unverified / abstain; property test that accept_verified never occurs with claim coverage below 1; matrix generated from code plus `coverage_mapping.json`; a test fails on any unmapped mechanism; `docs/verifier_coverage_matrix.md` is generated and checked (`coverage-matrix --check`) | `verifier_v11.py`, `coverage_matrix.py`, `coverage_mapping.json`, `configs/verifier_1_1_0.json` | `verifier_coverage_matrix_spec.md` |
| W6 correlated failure | B0 (marginal), B1 (difficulty-adjusted, leave-pair-out, primary) and B2 (cross-trial) baselines; conditional failure, phi, tetrachoric, overlap, Jaccard, k-of-n against a Poisson-binomial baseline, consensus and disagreement, cluster bootstrap, evidence difference, per-condition tensor; synthetic tests with known structure; exp001/exp002 unchanged; dashboard reconciliation extended to v3 rows (100% match) | `correlated_failure_v3.py`, `experiment.py`, `dashboard_data.py`, `scripts/verify_dashboard.py`, `dashboard/app.py` | `correlated_failure_spec.md` |
| W8 outcomes and escalation | five outcomes, EDR / false-acceptance / false-rejection, escalation never counted as detection (an upper bound is reported separately), escalation_resolution records, human-resolved columns separate with `available: false`, partition property test, validation against `outcome_records.schema.json`; `metric_definitions: "v3"` requires `escalation_policy: "separate"` | `outcomes_v3.py`, `record_schema.py`, `experiment.py` | `outcome_and_escalation_schema.md`, `outcome_records.schema.json` |
| W9 pilot (code only) | `pilot` config block: per-model sampling recorded in the manifest, response-pool assembly with a sha256, evidence-blind control slot, prices refused when older than 7 days, planned cost vs ceiling (estimate exits 2 and live run refuses over the ceiling), existing authorization controls unchanged; tested with fake transports only. The example block is labelled NOT AUTHORIZED; no proposal document was written | `pilot.py`, `live_runner.py`, `docs/examples/pilot_block_example.json` | plan W9 |
| W10 integrity | canaries planted in hidden case fields never reach request bodies, error messages, checkpoint keys or entries, run-directory paths or request ids; request order recorded (`execution_order`); Phase 1.3 manifest fields appear only on v3 or pilot runs; committed manifests unchanged; no test may open a network socket (autouse fixture) | `tests/test_phase13_integrity.py`, `tests/conftest.py`, `experiment.py` | plan W10 |

## Gaps (specification sentences the code does not implement exactly)

1. **Scope mechanisms (W2).** The overgeneralised/overreach scope mechanisms are implemented as
   paired understated mechanisms so that both twins of a matched pair share the same surface
   form; the C-rules on mechanism counts still pass.
2. **Shared entity draws (W2, C3).** Entity draws are shared between twins only when both have
   the same truth class; across truth classes the draw must differ to make one twin wrong.
3. **Interpretive math summaries (W2/W5).** Interpretive errors in math summaries remain
   self-checkable from the evidence, so verifier 1.1.0 can reach accept_verified only in math.
4. **Embeddings (W3).** No frozen local sentence-embedding model can be installed offline here,
   so the embedding feature family is omitted and stated as omitted (`EMBEDDINGS`).
5. **k-of-n under B1 (W6).** The difficulty-adjusted k-of-n baseline needs difficulty estimated
   from reviewers outside the ensemble; when there are none it is reported as not estimable.
6. **Node test (W4).** The interface logic test runs the HTML core under Node; it is skipped
   when Node is absent. The CI runner image ships Node.
7. **Evidence-blind control (W9).** Implemented as config, evidence view and pool slots; it is
   not yet wired into execution, which belongs to the authorized pilot.
8. **Replayed requests (W9).** Requests replayed from a checkpoint on resume are not re-logged
   in the pilot request log.
9. **verified_acceptance_share (W8/W6).** Not shown on the dashboard, because it cannot be
   recounted from the raw records by the reconciliation script.
10. **Randomised order (W10).** Request order is recorded (policy and hash of the request-id
    sequence) but not randomised: checkpoint/resume relies on a deterministic order and mock
    results are order-independent. Randomisation is a decision for the authorized pilot.

## Smoke checks (not an audit)

A leakage-machinery smoke check on non-declared seeds (4 × 200 training, 2 × 200 test cases;
seeds listed above) gave AUCs near 0.5 (vocabulary 0.494, all-linear 0.519; rationale-style
inconclusive). This exercises the code only. It is **not** the pre-registered audit, uses no
audit seed, and no results file was written. The look counter was 0 at the end of P2; look 1 ran
in P3 (see below).

## Heads-up for P3

* The P1 seed-scan test forbids declared seeds as literals in committed files. A future
  `datasets/v0.3/MANIFEST.json` recording the development seed will need a scoped exemption in
  that test, and the test that asserts `datasets/v0.3` does not exist must be retired in P3.

## P3 note (development split, look 1, experiment_003)

* The development split is committed in `datasets/v0.3/` (hash as pinned above). The only
  repository write path is `generate-dataset --version 0.3` without `--out`
  (`write_development_split`: development split, development seed, no override); every other
  write under `datasets/` and every confirmatory request without the freeze marker is refused.
  `generate-dataset --version 0.3 --check` compares it with its manifest (also run by a test, so
  CI covers it without a workflow change).
* The tests that asserted "no `datasets/v0.3`", "look counter 0" and "no audit results" were
  replaced by tests of the P3 state; the seed scans keep running with a scoped exemption for
  `datasets/v0.3/MANIFEST.json` (development seed only) and the look-1 provenance files (design
  block, audit block 1 and the three analysis seeds only).
* Before the look the audit code was completed so that the look computes every pre-registered
  analysis; the list and the pre-look choices are in
  [phase1_3_leakage_audit_look1.md](phase1_3_leakage_audit_look1.md), section 7. A full rehearsal
  used the design pool against non-audit test seeds 41301–41308 (outside every declared and used
  range). Look 1 ran once; its pooled decision is *not pass*.
* `configs/experiment_003.json` is a mock run on the development split with metric definitions
  v3; its records are committed (not `audit.sqlite`). The run report gained a metric definitions
  v3 section (`reporting.markdown_report`; the report is not part of the content hashes, and the
  committed experiment_001/002 reports are unchanged). The run's manifest records the package tree
  as it was when the run executed, before that report section was added.

