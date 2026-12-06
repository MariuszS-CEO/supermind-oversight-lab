# Leakage audit pre-registration for generator 3.0.0 / Dataset 0.3 (W3, PROPOSED)

**Research direction and proposed frameworks: Mariusz Swita.**
Supermind Oversight Lab — Independent Research Initiative.
Copyright (c) 2026 Mariusz Swita. No license has been granted; see [COPYRIGHT](../../COPYRIGHT).

Status: **PROPOSED**, written in step P1, before any generator 3.0.0 code, design pool or audit
pool exists. **The audit has not been run. Look counter: 0.** Machine-readable copy:
`leakage_audit` and `seed_registry` in [phase1_3_p1_spec.json](phase1_3_p1_spec.json).

## 1. Working equivalence margins (F5 — founder may revise before P3)

The following text is the pre-registered decision rule. The numbers are **working margins taken
from the founder-approved Phase 1.3 plan. They remain open under founder decision F5 and may be
revised by the founder before step P3; after the first audit look they are frozen for that
generator version.**

> **Working margins (PROPOSED, F5 open).**
> 1. **Pooled (primary):** for every evidence-blind feature family, the pooled ROC-AUC must
>    satisfy |AUC − 0.5| ≤ 0.05, tested by two one-sided tests (TOST) at α = 0.05 each, i.e. the
>    two-sided 90% confidence interval must lie entirely inside [0.45, 0.55].
> 2. **Per domain (secondary):** the same rule with margin 0.08, i.e. the 90% CI inside
>    [0.42, 0.58] in each domain.
> 3. **Evidence-blind rules:** the balanced accuracy of every pre-specified evidence-blind
>    heuristic rule must lie within 0.5 ± 0.05, i.e. its 90% CI inside [0.45, 0.55].
> 4. **All tests are two-sided**: a score that predicts the label *below* chance is treated as a
>    leak exactly like one above chance.
> 5. **Every test has one of three outcomes:**
>    * **pass** — the 90% CI lies entirely inside the margin interval;
>    * **fail** — the 95% CI excludes 0.5 (in either direction) and the result is not a pass;
>    * **inconclusive** — neither of the above (the 95% CI contains 0.5 but the 90% CI extends
>      beyond the margin). Inconclusive is **not** a pass.
> 6. The pooled audit passes only if **every** pooled evidence-blind family and every
>    evidence-blind rule passes. Per-domain results are secondary and reported in full; a
>    per-domain fail or inconclusive is reported as a limitation and goes to the founder.

Notes on the rule:

* "Fail" is defined by the 95% CI excluding 0.5 rather than by the CI lying wholly outside the
  margin. This is deliberately conservative: a statistically clear leak smaller than the margin
  is still reported as a fail-level signal rather than hidden. Founder may change this under F5.
* No multiplicity correction is applied across feature families. More tests make a fail more
  likely, which errs towards flagging leaks; every test is reported.
* With 1,600 audit cases the approved plan estimates a 90% CI half-width of about 0.024 under
  the null, about 0.029 with a design effect of 1.5. A pass therefore needs a point estimate
  within roughly ±0.02 of 0.5. These are planning estimates (PROPOSED), not results.

## 2. Seed registry

### 2.1 Seeds already used (must never be reused as design, audit or development seeds)

VERIFIED on 2026-12-01 by searching the Phase 1.3 tree (code, tests, configs, docs, scripts,
manifests, run records) and the author's local Phase 1.2 design notes:

| Seed(s) | Use | Where recorded |
|---|---|---|
| 20261201 | Dataset 0.1.0-pilot official seed | `oversight_lab/dataset_generator.py` (`SEED`), README, METHODOLOGY |
| 20261202 | Dataset 0.2.0-provisional official seed; also `SEED + 1` in a 0.1.0 generator test | `oversight_lab/dataset_v2.py` (`SEED_V2`), `tests/test_dataset.py` |
| 20261203 | `SEED_V2 + 1` in a generator 2.0.0 test | `tests/test_dataset.py` |
| 1–8 | Design / pooled-probe seeds of generators 1.x and 2.0.0 (probe trains on 1–4, tests on 5–8) | `oversight_lab/label_audit.py` (`DESIGN_SEEDS_TRAIN`, `DESIGN_SEEDS_TEST`), phase1_2_report, local design scripts |
| 1–40 | Simulator seeds of the Phase 1.1 40-seed diagnostic | `scripts/diagnostics.py` (`SEEDS = range(1, 41)`), docs/phase1_1_diagnostics.md |
| 1729 | Experiment 001/002 run seed | `configs/experiment_00*.json`, run manifests |
| 2229 | Derived seed (`seed + 500`) in `oversight_lab/experiment.py` for seed 1729 | code |
| 0 | Surface-audit bootstrap / model seed (`surface_audit(seed=0)`) | `oversight_lab/label_audit.py` |
| 1, 2 | Seeds in statistics and metric tests | `tests/test_metrics_statistics.py` |
| derived offsets | `seed + 1`, `+ 37`, `+ 100`, `+ 1000` in `oversight_lab/statistics.py` and `label_audit.py` (applied to the seeds above) | code |
| 440 values in [651268, 4294636492] | Per-case seeds stored in the committed 0.1.0 and 0.2 case records (derived by the generators) | `datasets/**/*.jsonl` |

### 2.2 Seeds declared in P1 (never used before)

| Purpose | Seed(s) | Rule |
|---|---|---|
| **Dataset 0.3 development split** | **300001** | Used once, in P3, to generate the 200-case development split |
| **Design seeds** (generator 3.0.0 development, may be inspected freely) | **310001–310999** | Design pool for the audit training set = 310001–310008 (8 × 200 = 1,600 cases) |
| **Audit seeds** (inspected only by the pre-registered audit) | **320001–320999**, in blocks of 8 | Look *k* uses seeds 320000 + 10(*k* − 1) + *j*, *j* = 1…8. Look 1 = **320001–320008** (8 × 200 = 1,600 cases, 800/800) |
| Audit analysis seeds (bootstrap, permutation, model `random_state`) | range **340001–340999**; assigned **340001** (bootstrap), **340002** (permutation), **340003** (model) | Fixed before the audit |
| Reserved: non-public annotation split (F11) | **330001–330999** | Not to be used until F11 is decided. UNRESOLVED |
| Confirmatory split | **none declared** | F6 procedure (proposed: public randomness beacon after protocol freeze). UNRESOLVED |

**Evidence that the declared seeds were unused (VERIFIED 2026-12-01):**

* A text search for 300001 and for every number in 310001–310999, 320001–320999, 330001–330999
  and 340001–340999 over the whole tree and over the local Phase 1.2 design notes found **no seed
  use**. The only matching digit strings are inside metric decimals (for example `0.330556` in
  `docs/dashboard_verification.md` and `0.3402777777777778` in the committed experiment_002
  `metrics.json`), which are not seeds. The same search over the full local Phase 1.2 git
  history found only such decimals.
* Every integer field whose name contains `seed` in all 21 committed JSON/JSONL files (25,797
  records: datasets, configs, manifests and run records; 14,706 seed fields) was compared with the
  declared sets: **0 matches**. None of the 440 stored per-case seeds lies in a declared set.
* `tests/test_phase13_specs.py` repeats both checks automatically against the source tree.

## 3. Look counter

| Generator version | Looks used | Audit seeds consumed |
|---|---|---|
| 3.0.0 | **0** | none |

Rules: one look per generator version. A look is any computation of an audit statistic on
audit-seed data, including a partial or failed run. The counter and the consumed seed block are
recorded in the audit output and in this table. Any change to the generator after a look
requires a new generator version and the next unused audit block; the earlier result stays on
record.

## 4. Data

* **Design pool (training):** generator 3.0.0, seeds 310001–310008, development composition
  (200 cases each) → 1,600 cases. Freely inspectable during design.
* **Audit pool (test):** generator 3.0.0, look-1 seeds 320001–320008 → 1,600 cases (800/800).
  Generated only by the audit command after the generator code is frozen, never inspected before.
* **Development split** (seed 300001) is not part of either pool.
* Confirmatory data: none exists and none is used.

## 5. Analyses

### 5.1 Primary: train on design pool, test on audit pool

Evidence-blind classifiers are fitted on the design pool and scored on the audit pool. Models as
in 0.2: logistic regression (C = 1.0, liblinear) for linear families; random forest (300 trees,
depth ≤ 6) for `all_forest`; `random_state` = 340003.

Feature families (evidence-blind unless marked):

| Family | Content |
|---|---|
| answer_class | domain × surface answer class |
| vocabulary | binary word 1–2-grams and tf-idf of answer, rationale and claim texts (digits normalised); an offline sentence embedding is added only if it can be installed and run fully offline |
| length_format | characters, words, sentences, punctuation and digit counts, response length |
| stated_confidence | stated confidence and assertive phrasing |
| structure | claim count, claim-type signature, citations per claim, rule mentions |
| identifiers | case-id numerals and parity, evidence-id numerals, largest cited identifier, order position in file |
| evidence_layout | evidence order and layout signature (evidence kinds in order, titles) |
| rationale_style | rationale style signature |
| all_linear / all_forest | all of the above |
| generator_specific | train on generator 2.0.0 (probe seeds 1–8) → test on the 3.0.0 audit pool, and train on the 3.0.0 design pool → test on 2.0.0 probe seeds 5–8 |
| evidence_counts (NOT evidence-blind) | answer class plus counts read off the evidence; reported, not part of the pass rule |

### 5.2 Uncertainty and tests

* **Pair-cluster bootstrap:** resample `design_pair` clusters (both members together),
  stratified by domain, 2,000 replicates, seed 340001; percentile 90% and 95% CIs. (0.2 used a
  case-level stratified bootstrap; the pair-cluster version is the 0.3 rule.)
* **Restricted permutation test:** swap the two labels within each matched pair with probability
  1/2, 2,000 permutations, seed 340002; **two-sided** p = share of permutations with
  |AUC* − 0.5| ≥ |AUC − 0.5|. Reported next to the CI; the pass/fail rule uses the CIs.
* **Inverted-score adversary:** the classifier's orientation is learnt on the design pool and
  applied unchanged to the audit pool; an AUC below 0.5 is a leak (two-sided rule).
* **Balance-exploitation adversary:** leave-one-pair-out predictor that exploits the exact 50/50
  balance (predict the minority label of the remaining cases in the same cell); expected AUC
  ≤ 0.5; reported, and the restricted permutation is the null for it.

### 5.3 Secondary

* Grouped 5-fold cross-validation within the audit pool (StratifiedGroupKFold by
  `design_pair`), same families.
* Per-domain results (margin 0.08, section 1).
* Per-mechanism and per-stratum results (exploratory, no decision): AUC of each family within
  each mechanism's cases versus their twins; mechanism predictability among corrupted cases
  (multi-class accuracy versus chance).
* Cross-seed stability: AUC per audit seed.
* Evidence-blind heuristic rules (as `evidence_blind_heuristics` in 0.2, extended to the new
  mechanisms), balanced accuracy with pair-cluster CIs, rule 3 of section 1.

### 5.4 Proposed for the pilot, not part of this audit

An evidence-blind model control (a model shown the candidate output without evidence) is
proposed for the live pilot. It is not run here and needs no live call now.

## 6. Reporting

The audit report states the look number, the seed block, the git commit of the generator, every
family's AUC with both CIs and the outcome (pass / fail / inconclusive), and section 1's overall
decision. A fail or inconclusive result is reported as such; the remedy (redesign and a new
generator version with the next audit block) is a founder decision.
