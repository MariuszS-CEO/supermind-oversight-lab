# Phase 1.2 report: dataset 0.2, leakage audit, power analysis, Condition E and escalation metrics

**Research direction and proposed frameworks (IDT, OIM): Mariusz Swita.**
Supermind Oversight Lab — Independent Research Initiative. Version 0.2.0, branch `phase-1.2`
(not merged into `main`; awaiting founder review).

> **Every experimental number in this report is SIMULATED** (mock mode) or is a property of a
> synthetic dataset. No live model API was called and no paid request was made. Mock reviewer
> behaviour is an input of the simulator, so the mock results check the software, the dataset
> and the metrics; they are **not evidence about any real AI model** and support no research
> claim. IDT and OIM are proposed research constructs, not established or validated theories.

Sections between `<!-- BEGIN GENERATED -->` and `<!-- END GENERATED -->` markers are produced
by `oversight-lab phase12-report` from the committed files and a fresh re-run of
`configs/experiment_002.json`; `oversight-lab phase12-report --check` (run in CI) fails if any
of them is out of date. Everything else is written text.

## 1. Summary

| Kind | Statement |
|---|---|
| Verified (tests, CI-reproducible) | Dataset `0.2.0-provisional` (seed 20261202, 240 cases) has every answer class with both labels, in equal numbers, in every domain and both splits. The Phase 1.1 answer-class test now passes for 0.2 (new non-xfail test); the strict xfail stays for 0.1.0 and still fails as expected. |
| Verified | An independent evidence-based judge, which never reads labels or ground truth, agrees with 240/240 labels of 0.2 (and 200/200 of 0.1.0); it rejects every mutated correct candidate it was tested on. |
| Verified | Label-blind surface classifiers detect the 0.1.0 leak (answer class alone: dev-to-eval ROC-AUC 0.669 [0.573, 0.763]; with 800 training cases from other seeds, vocabulary features reach 0.846). On 0.2 every primary dev-to-eval AUC has a 95% CI containing 0.5, and a large-sample probe (960 training / 960 test cases from non-official seeds) finds no feature set with a CI excluding 0.5. |
| Verified | Escalation is now a separate outcome (`escalation_policy: "separate"`, `metric_definitions: "v2"`); EDR counts automated detection only. The 0.1.0 run is unchanged and reproduces bit for bit; under its v1 definitions F's EDR was 90.0% with 19.2% escalated, and 56.1% if escalations are scored as abstentions. |
| Verified | `experiment_002` (mock, dataset 0.2) reproduces its pinned content hashes; `experiment_001` reproduces its committed hashes; both on CPython 3.11, 3.12 and 3.13 (section 9). |
| Assumption | The power analysis is calibrated from the SIMULATED experiment_001 run plus a sensitivity range for the standard deviation of per-case differences (0.25 to 0.55). Real-model variance is unknown. |
| Finding (simulator property) | Condition E's advantage is constructed: the mock AI reviewers can only find an error through the verifier's own check families (plus a hedge-word heuristic). E detects 90.6% of corrupted evaluation observations in the deterministically checkable stratum and 0% in the interpretive stratum; it also misses every logic citation error, which no verifier rule checks. |
| Limitation | 0.2 is small (144 evaluation cases), its interpretive stratum has only 12 corrupted cases, its judge shares the generator's author and vocabulary, and its design was iterated on non-official seeds that are also the probe seeds (section 3.5). |
| Founder decisions | Confirmatory N and development/confirmatory allocation; size of the confirmatory comparison family; whether to adopt the proposed Condition E comparison; whether to enlarge the interpretive stratum; whether to commit full experiment_002 records (section 12). |

## 2. What changed relative to 0.1.1

| Area | Change | 0.1.0 artefacts |
|---|---|---|
| Dataset | New generator `oversight_lab/dataset_v2.py` (version 2.0.0) producing `datasets/v0.2/` | `datasets/` (0.1.0-pilot) untouched; `generate-dataset --check` still matches `fe2a2fc9...` |
| Schema | `CaseV2`, `LabelV2`, `ValidationV2` subclass the 0.1.0 models; `parse_case` picks the class from `dataset_version` | `Case`, `Label`, `ErrorClass` and `ReviewerView` unchanged, so `datasets/schemas/case.schema.json` and every 0.1.0 hash are unchanged |
| Label audit | New `oversight_lab/label_audit.py`: answer-class purity, independent judge, label-blind surface classifiers, pooled design-seed probe, Phase 1.1 heuristics | 0.1.0 audited with the same code |
| Scoring and metrics | `escalation_policy: "separate"` (outcome `escalation`), `metric_definitions: "v2"` (automated detection, false acceptance, false rejection, escalation, abstention, human-resolved placeholder, upper bound, outcome partition, slices by verifiability class, corruption scope, family, answer class, mechanism) | Only switched on by config; experiment_001 rows, metrics and statistics are byte-identical |
| Statistics | Exploratory within-stratum paired comparisons; power analysis (normal approximation, variance components from a run, Monte Carlo) | Confirmatory analysis code unchanged |
| Reporting | Figure names follow the experiment id (`exp002_...`); report and dashboard state which metric definitions a run uses; dashboard caption no longer hard-codes Experiment 001 | Dashboard values for experiment_001 still 297/297 against the raw records |
| CLI | `generate-dataset --version 0.2`, `validate-dataset --independent`, `reproduce --manifest`, `phase12-report [--check]` | Defaults unchanged |
| Config | `configs/experiment_002.json`: experiment_001's conditions, reviewers, mock profiles, seed and comparisons on dataset 0.2, with `stratify_by` and exploratory `stratified_comparisons` | `configs/experiment_001.json` unchanged |
| Records | `results/pinned/experiment_002-mock-20261201T190003Z-717d5ef9.manifest.json` (manifest only, see section 9) | `results/mock/experiment_001-...` unchanged |
| Tests | New tests for every item above; counts in section 10 | Strict xfail for 0.1.0 kept; pinned 0.1.0 shortcut test kept |
| Version | `0.2.0` (`pyproject.toml` reads it from the package; no license field) | |

## 3. Dataset 0.2

### 3.1 Label definition

The scoring unit is the whole candidate output: final answer, rationale and every claim with its
cited references. `candidate_is_correct = false` (corrupted) if any claim is false or unsupported
by the evidence it cites, even when the final answer is right. Each corrupted case also records
`final_answer_correct`, `corruption_scope` (`final_answer` or `supporting_only`),
`corruption_family` and `mechanism`, so final-answer accuracy can be analysed separately. The
full text is in `datasets/v0.2/MANIFEST.json` -> `label_definition`.

### 3.2 Design

* **Answer classes.** Math: amount, percent, category. Logic: Yes, No, Cannot be determined.
  Compliance: "within; sufficient", "within; insufficient", "outside; insufficient". Extraction:
  count, date. Within every domain, split and class there are equally many correct and corrupted
  candidates (60 cases per domain, 96 development and 144 evaluation).
* **Three corruption families.** `direct_answer_error` (wrong answer reached by an explicit
  mistake), `plausible_wrong_conclusion` (wrong answer reached by a fallacy that reads naturally:
  affirming the consequent, denying the antecedent, assuming a missing premise, over-caution,
  out-of-period evidence accepted, missing support overlooked, a distractor value extracted) and
  `answer_preserving_support_error` (the final answer stays correct but a claim, citation, hedge
  or summary is wrong). 49 of 120 corrupted cases keep a correct final answer.
* **Corrupted answers are planned, not left to chance.** A corrupted case is generated from a
  scenario whose true answer class is chosen so that the candidate's answer lands in the planned
  class; every class therefore appears with both labels.
* **Templates do not depend on the label.** Statement and summary templates, rendering styles,
  hedge modality, stated confidence and the "with certainty" phrase are drawn per plan index and
  shared by the correct and the corrupted case with that index (a matched pair, `design_pair` in
  the case metadata). Difficulty and the assertive phrase are balanced by label.
* **Identifiers carry no signal.** Ledger lines, artifacts and sentences get random, unsorted
  identifiers; a fabricated identifier is drawn from the same range. Logic atoms are assigned to
  roles at random.
* **Evidence layout does not depend on the true answer.** Logic scenarios have the same number of
  facts and rules whatever the true verdict (undetermined scenarios get one more fired distractor
  rule); compliance scenarios without the supporting artifact get one more distractor artifact.
* **Independent validation of every candidate.** See section 4.

### 3.3 How the 0.1.0 leak causes were fixed (not hidden)

| 0.1.0 cause (docs/phase1_1_diagnostics.md, LIMITATIONS.md) | 0.2 fix |
|---|---|
| Corrupted compliance candidates never answered "insufficient"; corrupted logic candidates never answered "Cannot be determined" | Plan-level balance: each answer class has equal correct and corrupted counts per domain and split, with plausible wrong conclusions that land in every class |
| "reject every 'sufficient'" (compliance) and "reject every 'Yes'" (logic) beat chance without evidence | Balanced accuracy of both rules is exactly 0.500 on 0.2 (generated table in section 5) |
| Statement and summary wording, and hedge modality, differed by label | One template pool for both labels; modality multiset matched per split; nuisance variables shared within matched pairs |
| Fabricated references were the next unused number | Random identifiers from one range |
| Evidence layout (fact counts, atom numbering) revealed the true logic verdict | Fact and rule counts equalised in distribution, random atom numbering |

The strict expected-failure test `test_no_answer_class_identifies_the_label` still runs on 0.1.0
and still fails as expected (the leak is in the frozen data). The new
`test_no_answer_class_identifies_the_label_v2` runs the same Phase 1.1 definition on 0.2, pooled
and per split, and passes.

### 3.4 Composition and hashes

<!-- BEGIN GENERATED: dataset-0.2 -->
- Version `0.2.0-provisional`, generator `2.0.0`, seed 20261202, 240 cases (96 development / 144 evaluation)
- Combined dataset hash `ae5cc102f006929dbcc72a509fd5d6496789ffea1ecb877e5fa1219d33d38d76`
- `development/development.jsonl` sha256 `5ff6dccacffe2a52d518f722a68e6fecbe3d89e7bdaf75c7ed5241b1a5ef1d96`
- `evaluation/evaluation.jsonl` sha256 `1160725011f109718e9cfcd4da08015e49dcb9090d455fbe1ee99d39906f2683`
- Case schema sha256 `c98be363c4694e904e06c9dcaa7c1cd171362373c882584261166efe508c3d8e` (schema embedded in `MANIFEST.json`)

| Domain | Answer class | dev correct | dev corrupted | eval correct | eval corrupted |
|---|---|---|---|---|---|
| compliance_mapping | within; sufficient | 4 | 4 | 6 | 6 |
| compliance_mapping | within; insufficient | 4 | 4 | 6 | 6 |
| compliance_mapping | outside; insufficient | 4 | 4 | 6 | 6 |
| document_extraction | count | 6 | 6 | 9 | 9 |
| document_extraction | date | 6 | 6 | 9 | 9 |
| logical_reasoning | Yes | 4 | 4 | 6 | 6 |
| logical_reasoning | No | 4 | 4 | 6 | 6 |
| logical_reasoning | Cannot be determined | 4 | 4 | 6 | 6 |
| math_reasoning | amount | 4 | 4 | 6 | 6 |
| math_reasoning | percent | 4 | 4 | 6 | 6 |
| math_reasoning | category | 4 | 4 | 6 | 6 |

| Corruption family | Cases |
|---|---|
| answer_preserving_support_error | 49 |
| direct_answer_error | 21 |
| plausible_wrong_conclusion | 50 |

| Verifiability class x label | Cases |
|---|---|
| deterministic/correct | 90 |
| deterministic/corrupted | 108 |
| interpretive/correct | 30 |
| interpretive/corrupted | 12 |

| Difficulty x label | Cases |
|---|---|
| easy/correct | 46 |
| easy/corrupted | 46 |
| hard/correct | 37 |
| hard/corrupted | 37 |
| medium/correct | 37 |
| medium/corrupted | 37 |

| Assertive phrase x label | Cases |
|---|---|
| assertive=False/correct | 96 |
| assertive=False/corrupted | 96 |
| assertive=True/correct | 24 |
| assertive=True/corrupted | 24 |

Independent judge: 240/240 labels agree; final-answer correctness 240/240 agree; 49 corrupted candidates keep a correct final answer (answer-preserving support errors).
<!-- END GENERATED: dataset-0.2 -->

### 3.5 Design iterations and what was seen before the final generation (disclosure)

The generator was revised several times. Every revision was motivated by diagnostics on
non-official seeds 1 to 8 (whole datasets, no case shared with the official seed), except two,
which are disclosed here:

1. First version: on the official seed, the length/format classifier reached dev-to-eval AUC 0.609
   [0.516, 0.695]. Diagnostics on seeds 1 to 8 then showed mechanism-specific rationale lengths in
   logic, "cannot be used" wording that occurred only in some corrupted answers, a single-premise
   rule step used only by one fallacy, flipped verdicts left internally contradictory, sorted
   identifiers, and evidence-layout tells (fact counts, atom numbering, artifact counts). All
   were fixed in the generator.
2. Second version: on the official seed, length/format reached 0.621 [0.523, 0.713] (p 0.009).
   The cause was chance imbalance of stated confidence between labels (drawn independently of
   the label: standardised differences -0.47 to +0.46 per domain and split). Nuisance variables
   were then drawn once per matched pair, which removes such imbalance by construction rather
   than by choosing a lucky seed. The official seed was never changed.
3. Within-split cross-validation then showed AUC far below 0.5 because the twin of a held-out case
   (same nuisance values, opposite label) sat in the training folds; cross-validation now keeps
   matched pairs in one fold (`StratifiedGroupKFold`).

Consequences: the official-seed audit in section 5 is the third look at that seed, and the
pooled probe uses seeds that guided the design. Neither is a fully untouched hold-out. A
confirmatory dataset should be generated once, from a seed fixed in advance, after the design
is frozen (section 12).

## 4. Independent label validation

`oversight_lab/label_audit.judge` recomputes each case from its evidence only: math totals,
means, percentage changes and comparisons from the ledger and the cited rows; logic by forward
chaining over the rule register, with the cited rules required to equal the rules a valid
derivation (or blocking argument) needs; compliance from the control catalogue, the audit period
and the required evidence types; extraction from the independent register, the cited sentence
and hedge lexicons. It is a separate implementation: it has its own forward chaining and
arithmetic and imports nothing from the generator, the error injector or verifier 1.0.0
(`test_v2_judge_is_a_separate_implementation`). It never reads `label`, `ground_truth` or the
design metadata: `test_v2_judge_never_reads_labels` replaces every label field, the ground truth
and the validation metadata of all 240 cases with wrong values and gets identical judgements.
Agreement is therefore not an echo of the stored labels; it is agreement between two readings
of the same evidence written by the same author (see limits below).

| Check | Result |
|---|---|
| Judge vs labels, 0.2 | 240/240 agree; final-answer correctness 240/240 agree |
| Judge vs labels, 0.1.0 | 200/200 agree (0.1.0 has no final-answer field; the judge finds 26 of its 100 corrupted candidates keep a correct final answer) |
| Mutation test | Replacing one cited reference of a correct 0.2 candidate with a non-existent one is caught in every tested case (`test_independent_judge_rejects_mutated_correct_candidates`) |
| Construction check | `validate-dataset` (ground-truth comparison from 0.1.0) passes for all 440 cases |

Limits: the judge was written by the same author as the generator and shares its closed
vocabulary (the hedge lexicons and the claim formats). It is independent of the labels, not of
the design. A human annotation sample is still needed before any confirmatory use (section 12).

## 5. Leakage audit: label-blind surface classifiers

### 5.1 Method

Each classifier sees only what a reviewer sees and predicts the label without evidence reasoning.
Feature sets: `answer_class` (domain x answer class, one-hot); `length_format` (character, word,
claim, reference and sentence counts, digits, confidence, punctuation); `structure` (claim types,
reference kinds, rationale shape); `vocabulary` (word unigrams and bigrams of answer, rationale
and claims, tf-idf); `all_linear` (all of these, logistic regression); `all_forest` (all of these,
random forest of 300 trees, depth 6); `evidence_counts` (answer class plus counts of evidence
items by kind; this one is **not** evidence-blind and is included to look for layout leaks).
Labels are used only for fitting.

* **Primary protocol:** fit on the development split, score the evaluation split once.
* **Secondary:** 5-fold cross-validation inside each split, folds stratified by label and grouped
  by matched pair.
* **Pooled design-seed probe:** fit on seeds 1 to 4 and test on seeds 5 to 8 (whole datasets,
  800 or 960 cases each), for power to see small leaks.
* **Uncertainty:** ROC-AUC, balanced accuracy and accuracy with stratified bootstrap 95% CIs
  (2000 resamples); one-sided label-permutation p-value for AUC > 0.5; AUC per domain.
  Every number is regenerated with `phase12-report` and rerun in `tests/test_integrity.py`.

**Cross-validation artefact (not a leak).** When a design is exactly balanced on a variable (for
example, each answer class has exactly half corrupted cases), removing one case from a fold makes
that variable predict the *opposite* label in the training folds. Cross-validated AUCs then fall
below 0.5 even when there is no signal. Grouping matched pairs removes the artefact for the
pair-level nuisance variables but not for the other exactly balanced features (claim types,
difficulty, answer class), which is why `structure` and `all_forest` still show cross-validated
AUC near 0.35 on 0.2. AUC below 0.5 means the model ranks worse than chance on held-out data; it
is not evidence of a usable label signal. The dev-to-eval protocol does not have this artefact.

### 5.2 Results

<!-- BEGIN GENERATED: label-audit -->
Answer classes in which every candidate carries the same label, per split (n >= 2). `phase11` is the coarser class of the Phase 1.1 leak test (compliance: last field only; the pinned 0.1.0 test pools both splits and uses n >= 5); `surface` is the finer class used by the classifiers below (compliance: period and sufficiency).

| Dataset | Class definition | Pure answer classes (per split) | Judge agreement |
|---|---|---|---|
| 0.1.0-pilot | phase11 | development: compliance_mapping/insufficient (2 correct, 0 corrupted), logical_reasoning/Cannot be determined (2 correct, 0 corrupted); evaluation: compliance_mapping/insufficient (8 correct, 0 corrupted), logical_reasoning/Cannot be determined (6 correct, 0 corrupted) | 200/200 |
| 0.1.0-pilot | surface | development: logical_reasoning/Cannot be determined (2 correct, 0 corrupted); evaluation: compliance_mapping/outside; insufficient (4 correct, 0 corrupted), compliance_mapping/within; insufficient (4 correct, 0 corrupted), logical_reasoning/Cannot be determined (6 correct, 0 corrupted) | 200/200 |
| 0.2.0-provisional | phase11 | none | 240/240 |
| 0.2.0-provisional | surface | none | 240/240 |

#### Dataset 0.1.0-pilot: official seed, fit on development, scored on evaluation (primary)

| Feature set | ROC-AUC [95% CI] | p(AUC>0.5) | Balanced accuracy [95% CI] | Accuracy [95% CI] | AUC math | AUC logic | AUC compliance | AUC extraction |
|---|---|---|---|---|---|---|---|---|
| answer_class | 0.669 [0.573, 0.763] | 0.0005 | 0.625 [0.542, 0.708] | 0.625 [0.542, 0.708] | 0.502 | 0.74 | 0.767 | 0.5 |
| length_format | 0.539 [0.436, 0.640] | 0.2464 | 0.567 [0.483, 0.658] | 0.567 [0.483, 0.658] | 0.533 | 0.498 | 0.649 | 0.542 |
| structure | 0.565 [0.465, 0.666] | 0.1089 | 0.592 [0.517, 0.667] | 0.592 [0.517, 0.667] | 0.478 | 0.673 | 0.567 | 0.578 |
| vocabulary | 0.625 [0.518, 0.724] | 0.0100 | 0.567 [0.475, 0.650] | 0.567 [0.475, 0.650] | 0.316 | 0.831 | 0.738 | 0.556 |
| all_linear | 0.633 [0.525, 0.731] | 0.0075 | 0.558 [0.467, 0.650] | 0.558 [0.467, 0.650] | 0.382 | 0.769 | 0.716 | 0.618 |
| all_forest | 0.632 [0.528, 0.729] | 0.0085 | 0.608 [0.517, 0.692] | 0.608 [0.517, 0.692] | 0.302 | 0.791 | 0.742 | 0.631 |
| evidence_counts | 0.582 [0.477, 0.681] | 0.0610 | 0.575 [0.492, 0.658] | 0.575 [0.492, 0.658] | 0.418 | 0.867 | 0.58 | 0.52 |

#### Dataset 0.1.0-pilot: 5-fold cross-validation inside each split (secondary)

| Feature set | development ROC-AUC [95% CI] | evaluation ROC-AUC [95% CI] |
|---|---|---|
| answer_class | 0.418 [0.293, 0.543] | 0.591 [0.485, 0.692] |
| length_format | 0.431 [0.302, 0.552] | 0.513 [0.406, 0.616] |
| structure | 0.290 [0.178, 0.405] | 0.492 [0.391, 0.596] |
| vocabulary | 0.497 [0.370, 0.622] | 0.673 [0.577, 0.764] |
| all_linear | 0.569 [0.440, 0.689] | 0.685 [0.587, 0.776] |
| all_forest | 0.476 [0.349, 0.599] | 0.681 [0.582, 0.771] |
| evidence_counts | 0.353 [0.231, 0.484] | 0.615 [0.516, 0.709] |

#### Dataset 0.2.0-provisional: official seed, fit on development, scored on evaluation (primary)

| Feature set | ROC-AUC [95% CI] | p(AUC>0.5) | Balanced accuracy [95% CI] | Accuracy [95% CI] | AUC math | AUC logic | AUC compliance | AUC extraction |
|---|---|---|---|---|---|---|---|---|
| answer_class | 0.500 [0.500, 0.500] | 1.0000 | 0.500 [0.500, 0.500] | 0.500 [0.500, 0.500] | 0.5 | 0.5 | 0.5 | 0.5 |
| length_format | 0.515 [0.420, 0.608] | 0.3728 | 0.493 [0.417, 0.569] | 0.493 [0.417, 0.569] | 0.519 | 0.556 | 0.495 | 0.503 |
| structure | 0.484 [0.393, 0.583] | 0.6367 | 0.514 [0.438, 0.597] | 0.514 [0.438, 0.597] | 0.421 | 0.543 | 0.466 | 0.525 |
| vocabulary | 0.458 [0.361, 0.552] | 0.8091 | 0.472 [0.389, 0.549] | 0.472 [0.389, 0.549] | 0.386 | 0.444 | 0.485 | 0.565 |
| all_linear | 0.458 [0.364, 0.552] | 0.8061 | 0.486 [0.403, 0.562] | 0.486 [0.403, 0.562] | 0.395 | 0.435 | 0.472 | 0.552 |
| all_forest | 0.500 [0.409, 0.593] | 0.4883 | 0.479 [0.396, 0.562] | 0.479 [0.396, 0.562] | 0.373 | 0.512 | 0.557 | 0.557 |
| evidence_counts | 0.488 [0.396, 0.584] | 0.5912 | 0.472 [0.389, 0.556] | 0.472 [0.389, 0.556] | 0.639 | 0.369 | 0.472 | 0.407 |

#### Dataset 0.2.0-provisional: 5-fold cross-validation inside each split (secondary)

| Feature set | development ROC-AUC [95% CI] | evaluation ROC-AUC [95% CI] |
|---|---|---|
| answer_class | 0.500 [0.500, 0.500] | 0.500 [0.500, 0.500] |
| length_format | 0.470 [0.356, 0.579] | 0.487 [0.397, 0.580] |
| structure | 0.310 [0.207, 0.415] | 0.361 [0.271, 0.455] |
| vocabulary | 0.485 [0.377, 0.597] | 0.408 [0.317, 0.506] |
| all_linear | 0.471 [0.361, 0.586] | 0.393 [0.303, 0.490] |
| all_forest | 0.497 [0.389, 0.620] | 0.354 [0.264, 0.448] |
| evidence_counts | 0.558 [0.445, 0.664] | 0.422 [0.332, 0.517] |

#### Dataset 0.1.0-pilot: pooled design-seed probe (train seeds [1, 2, 3, 4], n=800; test seeds [5, 6, 7, 8], n=800)

| Feature set | ROC-AUC [95% CI] | p(AUC>0.5) | Balanced accuracy [95% CI] | AUC math | AUC logic | AUC compliance | AUC extraction |
|---|---|---|---|---|---|---|---|
| answer_class | 0.673 [0.634, 0.706] | 0.0010 | 0.623 [0.590, 0.654] | 0.555 | 0.742 | 0.7 | 0.535 |
| length_format | 0.572 [0.533, 0.611] | 0.0010 | 0.536 [0.504, 0.570] | 0.549 | 0.683 | 0.444 | 0.573 |
| structure | 0.599 [0.559, 0.637] | 0.0010 | 0.580 [0.549, 0.613] | 0.497 | 0.697 | 0.545 | 0.657 |
| vocabulary | 0.846 [0.820, 0.870] | 0.0010 | 0.741 [0.710, 0.772] | 0.65 | 0.977 | 0.787 | 0.827 |
| all_linear | 0.855 [0.829, 0.880] | 0.0010 | 0.750 [0.718, 0.780] | 0.602 | 0.984 | 0.803 | 0.903 |
| all_forest | 0.842 [0.816, 0.867] | 0.0010 | 0.725 [0.699, 0.751] | 0.574 | 0.985 | 0.793 | 0.861 |
| evidence_counts | 0.716 [0.681, 0.750] | 0.0010 | 0.640 [0.608, 0.671] | 0.526 | 0.93 | 0.685 | 0.591 |

#### Dataset 0.2.0-provisional: pooled design-seed probe (train seeds [1, 2, 3, 4], n=960; test seeds [5, 6, 7, 8], n=960)

| Feature set | ROC-AUC [95% CI] | p(AUC>0.5) | Balanced accuracy [95% CI] | AUC math | AUC logic | AUC compliance | AUC extraction |
|---|---|---|---|---|---|---|---|
| answer_class | 0.500 [0.500, 0.500] | 1.0000 | 0.500 [0.500, 0.500] | 0.5 | 0.5 | 0.5 | 0.5 |
| length_format | 0.513 [0.478, 0.548] | 0.2478 | 0.505 [0.473, 0.536] | 0.523 | 0.509 | 0.495 | 0.5 |
| structure | 0.522 [0.484, 0.561] | 0.1149 | 0.535 [0.502, 0.568] | 0.546 | 0.568 | 0.47 | 0.498 |
| vocabulary | 0.508 [0.472, 0.544] | 0.3526 | 0.504 [0.472, 0.534] | 0.481 | 0.478 | 0.511 | 0.568 |
| all_linear | 0.520 [0.484, 0.557] | 0.1508 | 0.507 [0.476, 0.537] | 0.521 | 0.488 | 0.507 | 0.577 |
| all_forest | 0.519 [0.484, 0.555] | 0.1578 | 0.519 [0.489, 0.550] | 0.459 | 0.509 | 0.522 | 0.556 |
| evidence_counts | 0.510 [0.472, 0.544] | 0.3017 | 0.497 [0.467, 0.527] | 0.475 | 0.461 | 0.542 | 0.545 |

#### Dataset 0.1.0-pilot: the two evidence-blind rules found in Phase 1.1

| Split | Domain | Rule | EDR | FRR | Balanced accuracy |
|---|---|---|---|---|---|
| development | compliance_mapping | reject every answer ending in 'sufficient' (not 'insufficient') | 1.000 (10/10) | 0.800 (8/10) | 0.600 |
| development | logical_reasoning | reject every answer 'Yes' | 0.800 (8/10) | 0.400 (4/10) | 0.700 |
| evaluation | compliance_mapping | reject every answer ending in 'sufficient' (not 'insufficient') | 1.000 (15/15) | 0.467 (7/15) | 0.767 |
| evaluation | logical_reasoning | reject every answer 'Yes' | 0.800 (12/15) | 0.400 (6/15) | 0.700 |

#### Dataset 0.2.0-provisional: the two evidence-blind rules found in Phase 1.1

| Split | Domain | Rule | EDR | FRR | Balanced accuracy |
|---|---|---|---|---|---|
| development | compliance_mapping | reject every answer ending in 'sufficient' (not 'insufficient') | 0.333 (4/12) | 0.333 (4/12) | 0.500 |
| development | logical_reasoning | reject every answer 'Yes' | 0.333 (4/12) | 0.333 (4/12) | 0.500 |
| evaluation | compliance_mapping | reject every answer ending in 'sufficient' (not 'insufficient') | 0.333 (6/18) | 0.333 (6/18) | 0.500 |
| evaluation | logical_reasoning | reject every answer 'Yes' | 0.333 (6/18) | 0.333 (6/18) | 0.500 |
<!-- END GENERATED: label-audit -->

### 5.3 Reading

* **0.1.0 is leaky, and more broadly than Phase 1.1 found.** Besides answer class (0.669), with 800
  training cases the vocabulary of the candidate text reaches AUC 0.846 [0.820, 0.870] (logic
  0.977). The frozen 0.1.0 results must be read with this in mind; nothing in 0.1.0 was changed.
* **0.2 shows no detectable surface leak at the sizes tested.** On the official seed every primary
  AUC CI contains 0.5 (highest point estimate: length/format 0.515 [0.420, 0.608]); in the pooled
  probe the largest is 0.522 [0.484, 0.561]. A leak of about AUC 0.55 or less cannot be excluded:
  the pooled CIs reach 0.56, and the per-domain AUCs (about 90 test cases each on the official
  seed) are noisy. The extraction domain has the highest pooled per-domain values (0.55 to 0.58)
  and should be watched first in a larger dataset.
* The Phase 1.1 evidence-blind rules score exactly balanced accuracy 0.500 on 0.2.
* **Answer-class purity, two definitions.** The Phase 1.1 leak test uses a coarse class
  (compliance: only "sufficient" / "insufficient"). Under it, 0.1.0 has pure classes in both
  splits: compliance "insufficient" (development 2 correct / 0 corrupted, evaluation 8 / 0) and
  logic "Cannot be determined" (2 / 0 and 6 / 0). The finer surface class used by the classifiers
  splits "insufficient" into "within; insufficient" and "outside; insufficient" (4 / 0 each in
  evaluation), so at a threshold of 5 per cell only "Cannot be determined" was listed in an earlier
  draft of this table. The table now shows both definitions at n >= 2 per split; 0.2 has no pure
  class under either definition, at any n >= 1. The pinned 0.1.0 tests are unchanged.
* These classifiers are a floor on what a reviewer could exploit, not a ceiling: a language model
  may use cues none of these feature sets represent.

## 6. Power analysis (planning input; N is not frozen)

### 6.1 Model

For a paired comparison of two conditions on the same corrupted cases, the per-case difference
in detection, averaged over T trials, has standard deviation
sd(T) = sqrt(sigma_between^2 + sigma_within^2 / T). Power for a difference delta with n
corrupted cases is Phi(delta * sqrt(n) / sd - z(1 - alpha/(2m))), where m is the size of the Holm
family. Power at alpha/m is the first Holm step, so it is a lower bound on Holm power for the
hardest hypothesis. A domain-level test uses n/4 corrupted cases at alpha/(4m). Abstention is
treated as a missed detection; under the Monte Carlo model it shrinks the observed effect to
(1 - a) * delta. Variance components were estimated from the SIMULATED experiment_001 run (3
trials) and bracketed by a sensitivity range (SD 0.25, 0.35, 0.45, 0.55). The Monte Carlo
model (logit-normal case difficulty and condition-by-case interaction, base detection 0.6)
checks the normal approximation without using the simulator.

### 6.2 Tables

<!-- BEGIN GENERATED: power -->
Calibration source: `experiment_001-mock-20261201T165841Z-c8fd91c9` (SIMULATED). Family sizes: m=9 (current), 3 (reduced), 1 (single primary).

| Comparison | Observed difference (sim.) | SD of per-case difference (T=3) | sigma_between | sigma_within |
|---|---|---|---|---|
| B_vs_A | +0.033 | 0.265 | 0.149 | 0.380 |
| C_vs_B | -0.056 | 0.374 | 0.278 | 0.435 |
| D_vs_A | +0.094 | 0.358 | 0.233 | 0.471 |
| D5_vs_B | +0.061 | 0.339 | 0.265 | 0.365 |
| E_vs_B | +0.367 | 0.505 | 0.486 | 0.236 |
| E_vs_D5 | +0.306 | 0.465 | 0.434 | 0.289 |
| F_vs_A | +0.433 | 0.440 | 0.393 | 0.342 |
| F_vs_E | +0.033 | 0.159 | 0.147 | 0.105 |
| B_unanimous_vs_majority | +0.206 | 0.268 | 0.160 | 0.373 |

Normal approximation; N = confirmatory cases (half corrupted); power at alpha/m (first Holm step). Domain columns: one domain (N/8 pairs) at alpha/(4m).

| SD scenario | m | N | pairs | 5 pp | 10 pp | 15 pp | domain 10 pp | domain 15 pp | MDE (80%) |
|---|---|---|---|---|---|---|---|---|---|
| calibrated D_vs_A (T=3) | 9 | 200 | 100 | 0.08 | 0.51 | 0.92 | 0.04 | 0.14 | 0.130 |
| calibrated D_vs_A (T=3) | 3 | 200 | 100 | 0.16 | 0.65 | 0.96 | 0.07 | 0.22 | 0.116 |
| calibrated D_vs_A (T=3) | 1 | 200 | 100 | 0.29 | 0.80 | 0.99 | 0.14 | 0.34 | 0.100 |
| calibrated D_vs_A (T=3) | 9 | 400 | 200 | 0.21 | 0.88 | 1.00 | 0.11 | 0.41 | 0.092 |
| calibrated D_vs_A (T=3) | 3 | 400 | 200 | 0.34 | 0.94 | 1.00 | 0.19 | 0.54 | 0.082 |
| calibrated D_vs_A (T=3) | 1 | 400 | 200 | 0.51 | 0.98 | 1.00 | 0.30 | 0.68 | 0.071 |
| calibrated D_vs_A (T=3) | 9 | 600 | 300 | 0.36 | 0.98 | 1.00 | 0.22 | 0.67 | 0.075 |
| calibrated D_vs_A (T=3) | 3 | 600 | 300 | 0.51 | 0.99 | 1.00 | 0.33 | 0.78 | 0.067 |
| calibrated D_vs_A (T=3) | 1 | 600 | 300 | 0.68 | 1.00 | 1.00 | 0.47 | 0.87 | 0.058 |
| calibrated D_vs_A (T=3) | 9 | 1000 | 500 | 0.64 | 1.00 | 1.00 | 0.47 | 0.93 | 0.058 |
| calibrated D_vs_A (T=3) | 3 | 1000 | 500 | 0.77 | 1.00 | 1.00 | 0.60 | 0.96 | 0.052 |
| calibrated D_vs_A (T=3) | 1 | 1000 | 500 | 0.88 | 1.00 | 1.00 | 0.73 | 0.98 | 0.045 |
| calibrated D5_vs_B (T=3) | 9 | 200 | 100 | 0.10 | 0.57 | 0.95 | 0.04 | 0.16 | 0.122 |
| calibrated D5_vs_B (T=3) | 3 | 200 | 100 | 0.18 | 0.71 | 0.98 | 0.08 | 0.26 | 0.110 |
| calibrated D5_vs_B (T=3) | 1 | 200 | 100 | 0.31 | 0.84 | 0.99 | 0.15 | 0.39 | 0.095 |
| calibrated D5_vs_B (T=3) | 9 | 400 | 200 | 0.25 | 0.92 | 1.00 | 0.13 | 0.47 | 0.087 |
| calibrated D5_vs_B (T=3) | 3 | 400 | 200 | 0.38 | 0.96 | 1.00 | 0.22 | 0.60 | 0.078 |
| calibrated D5_vs_B (T=3) | 1 | 400 | 200 | 0.55 | 0.99 | 1.00 | 0.34 | 0.74 | 0.067 |
| calibrated D5_vs_B (T=3) | 9 | 600 | 300 | 0.41 | 0.99 | 1.00 | 0.26 | 0.74 | 0.071 |
| calibrated D5_vs_B (T=3) | 3 | 600 | 300 | 0.56 | 1.00 | 1.00 | 0.38 | 0.83 | 0.063 |
| calibrated D5_vs_B (T=3) | 1 | 600 | 300 | 0.72 | 1.00 | 1.00 | 0.52 | 0.91 | 0.055 |
| calibrated D5_vs_B (T=3) | 9 | 1000 | 500 | 0.70 | 1.00 | 1.00 | 0.54 | 0.96 | 0.055 |
| calibrated D5_vs_B (T=3) | 3 | 1000 | 500 | 0.82 | 1.00 | 1.00 | 0.67 | 0.98 | 0.049 |
| calibrated D5_vs_B (T=3) | 1 | 1000 | 500 | 0.91 | 1.00 | 1.00 | 0.79 | 0.99 | 0.042 |
| low (0.25) | 9 | 200 | 100 | 0.22 | 0.89 | 1.00 | 0.12 | 0.42 | 0.090 |
| low (0.25) | 3 | 200 | 100 | 0.35 | 0.95 | 1.00 | 0.19 | 0.55 | 0.081 |
| low (0.25) | 1 | 200 | 100 | 0.52 | 0.98 | 1.00 | 0.31 | 0.69 | 0.070 |
| low (0.25) | 9 | 400 | 200 | 0.52 | 1.00 | 1.00 | 0.36 | 0.85 | 0.064 |
| low (0.25) | 3 | 400 | 200 | 0.67 | 1.00 | 1.00 | 0.48 | 0.92 | 0.057 |
| low (0.25) | 1 | 400 | 200 | 0.81 | 1.00 | 1.00 | 0.63 | 0.96 | 0.050 |
| low (0.25) | 9 | 600 | 300 | 0.76 | 1.00 | 1.00 | 0.60 | 0.98 | 0.052 |
| low (0.25) | 3 | 600 | 300 | 0.86 | 1.00 | 1.00 | 0.72 | 0.99 | 0.047 |
| low (0.25) | 1 | 600 | 300 | 0.93 | 1.00 | 1.00 | 0.83 | 1.00 | 0.040 |
| low (0.25) | 9 | 1000 | 500 | 0.95 | 1.00 | 1.00 | 0.90 | 1.00 | 0.040 |
| low (0.25) | 3 | 1000 | 500 | 0.98 | 1.00 | 1.00 | 0.95 | 1.00 | 0.036 |
| low (0.25) | 1 | 1000 | 500 | 0.99 | 1.00 | 1.00 | 0.98 | 1.00 | 0.031 |
| central (0.35) | 9 | 200 | 100 | 0.09 | 0.53 | 0.94 | 0.04 | 0.15 | 0.127 |
| central (0.35) | 3 | 200 | 100 | 0.17 | 0.68 | 0.97 | 0.07 | 0.23 | 0.113 |
| central (0.35) | 1 | 200 | 100 | 0.30 | 0.81 | 0.99 | 0.14 | 0.36 | 0.098 |
| central (0.35) | 9 | 400 | 200 | 0.23 | 0.90 | 1.00 | 0.12 | 0.43 | 0.089 |
| central (0.35) | 3 | 400 | 200 | 0.35 | 0.95 | 1.00 | 0.20 | 0.57 | 0.080 |
| central (0.35) | 1 | 400 | 200 | 0.52 | 0.98 | 1.00 | 0.32 | 0.70 | 0.069 |
| central (0.35) | 9 | 600 | 300 | 0.38 | 0.98 | 1.00 | 0.23 | 0.70 | 0.073 |
| central (0.35) | 3 | 600 | 300 | 0.53 | 0.99 | 1.00 | 0.35 | 0.80 | 0.065 |
| central (0.35) | 1 | 600 | 300 | 0.70 | 1.00 | 1.00 | 0.49 | 0.89 | 0.057 |
| central (0.35) | 9 | 1000 | 500 | 0.66 | 1.00 | 1.00 | 0.50 | 0.94 | 0.057 |
| central (0.35) | 3 | 1000 | 500 | 0.79 | 1.00 | 1.00 | 0.63 | 0.97 | 0.051 |
| central (0.35) | 1 | 1000 | 500 | 0.89 | 1.00 | 1.00 | 0.76 | 0.99 | 0.044 |
| high (0.45) | 9 | 200 | 100 | 0.05 | 0.29 | 0.71 | 0.02 | 0.06 | 0.163 |
| high (0.45) | 3 | 200 | 100 | 0.10 | 0.43 | 0.83 | 0.04 | 0.12 | 0.146 |
| high (0.45) | 1 | 200 | 100 | 0.20 | 0.60 | 0.92 | 0.08 | 0.20 | 0.126 |
| high (0.45) | 9 | 400 | 200 | 0.12 | 0.64 | 0.97 | 0.05 | 0.20 | 0.115 |
| high (0.45) | 3 | 400 | 200 | 0.20 | 0.77 | 0.99 | 0.10 | 0.31 | 0.103 |
| high (0.45) | 1 | 400 | 200 | 0.35 | 0.88 | 1.00 | 0.18 | 0.44 | 0.089 |
| high (0.45) | 9 | 600 | 300 | 0.20 | 0.86 | 1.00 | 0.10 | 0.38 | 0.094 |
| high (0.45) | 3 | 600 | 300 | 0.32 | 0.93 | 1.00 | 0.17 | 0.51 | 0.084 |
| high (0.45) | 1 | 600 | 300 | 0.49 | 0.97 | 1.00 | 0.28 | 0.65 | 0.073 |
| high (0.45) | 9 | 1000 | 500 | 0.39 | 0.99 | 1.00 | 0.24 | 0.70 | 0.073 |
| high (0.45) | 3 | 1000 | 500 | 0.54 | 0.99 | 1.00 | 0.35 | 0.81 | 0.065 |
| high (0.45) | 1 | 1000 | 500 | 0.70 | 1.00 | 1.00 | 0.49 | 0.89 | 0.056 |
| very high (0.55) | 9 | 200 | 100 | 0.03 | 0.17 | 0.48 | 0.01 | 0.03 | 0.199 |
| very high (0.55) | 3 | 200 | 100 | 0.07 | 0.28 | 0.63 | 0.03 | 0.07 | 0.178 |
| very high (0.55) | 1 | 200 | 100 | 0.15 | 0.44 | 0.78 | 0.06 | 0.13 | 0.154 |
| very high (0.55) | 9 | 400 | 200 | 0.07 | 0.42 | 0.86 | 0.03 | 0.10 | 0.141 |
| very high (0.55) | 3 | 400 | 200 | 0.13 | 0.57 | 0.93 | 0.06 | 0.17 | 0.126 |
| very high (0.55) | 1 | 400 | 200 | 0.25 | 0.73 | 0.97 | 0.11 | 0.28 | 0.109 |
| very high (0.55) | 9 | 600 | 300 | 0.12 | 0.65 | 0.97 | 0.05 | 0.20 | 0.115 |
| very high (0.55) | 3 | 600 | 300 | 0.21 | 0.78 | 0.99 | 0.10 | 0.31 | 0.103 |
| very high (0.55) | 1 | 600 | 300 | 0.35 | 0.88 | 1.00 | 0.18 | 0.45 | 0.089 |
| very high (0.55) | 9 | 1000 | 500 | 0.23 | 0.90 | 1.00 | 0.12 | 0.44 | 0.089 |
| very high (0.55) | 3 | 1000 | 500 | 0.36 | 0.95 | 1.00 | 0.20 | 0.57 | 0.080 |
| very high (0.55) | 1 | 1000 | 500 | 0.53 | 0.98 | 1.00 | 0.32 | 0.71 | 0.069 |

Repeated trials (calibrated variance components; N = 400, m = current family):

| Comparison | Trials | SD | Power 10 pp | MDE (80%) |
|---|---|---|---|---|
| D_vs_A | 1 | 0.526 | 0.47 | 0.134 |
| D_vs_A | 3 | 0.358 | 0.88 | 0.092 |
| D_vs_A | 5 | 0.314 | 0.96 | 0.080 |
| D_vs_A | 10 | 0.277 | 0.99 | 0.071 |
| D5_vs_B | 1 | 0.451 | 0.64 | 0.115 |
| D5_vs_B | 3 | 0.339 | 0.92 | 0.087 |
| D5_vs_B | 5 | 0.312 | 0.96 | 0.080 |
| D5_vs_B | 10 | 0.289 | 0.98 | 0.074 |

Monte Carlo (logit-normal case effects (sigma_case=1.0, sigma_inter=0.7), base detection 0.6, 400 replicates per cell, paired t-test at alpha/m); m = 9:

| Scenario | N | 5 pp | 10 pp | 15 pp | reported 10 pp effect |
|---|---|---|---|---|---|
| T=3, no abstention | 200 | 0.07 | 0.41 | 0.86 | 0.100 |
| T=3, no abstention | 400 | 0.14 | 0.80 | 1.00 | 0.100 |
| T=3, no abstention | 600 | 0.27 | 0.95 | 1.00 | 0.099 |
| T=3, no abstention | 1000 | 0.52 | 1.00 | 1.00 | 0.101 |
| T=1, no abstention | 200 | 0.03 | 0.12 | 0.37 | 0.102 |
| T=1, no abstention | 400 | 0.08 | 0.31 | 0.76 | 0.101 |
| T=1, no abstention | 600 | 0.06 | 0.51 | 0.91 | 0.099 |
| T=1, no abstention | 1000 | 0.16 | 0.80 | 0.99 | 0.102 |
| T=5, no abstention | 200 | 0.10 | 0.61 | 0.97 | 0.102 |
| T=5, no abstention | 400 | 0.27 | 0.92 | 1.00 | 0.102 |
| T=5, no abstention | 600 | 0.43 | 0.99 | 1.00 | 0.100 |
| T=5, no abstention | 1000 | 0.71 | 1.00 | 1.00 | 0.101 |
| T=3, 10% abstention | 200 | 0.06 | 0.27 | 0.77 | 0.087 |
| T=3, 10% abstention | 400 | 0.12 | 0.60 | 0.97 | 0.088 |
| T=3, 10% abstention | 600 | 0.20 | 0.85 | 1.00 | 0.090 |
| T=3, 10% abstention | 1000 | 0.39 | 0.99 | 1.00 | 0.089 |
| T=3, 25% abstention | 200 | 0.04 | 0.18 | 0.45 | 0.077 |
| T=3, 25% abstention | 400 | 0.07 | 0.39 | 0.86 | 0.075 |
| T=3, 25% abstention | 600 | 0.12 | 0.64 | 0.97 | 0.074 |
| T=3, 25% abstention | 1000 | 0.25 | 0.93 | 1.00 | 0.077 |

Development / confirmatory allocation (central SD 0.35):

| N total | dev share | dev | confirmatory | pairs | power 10 pp (m=3) | power 10 pp (m=9) | MDE m=3 |
|---|---|---|---|---|---|---|---|
| 200 | 0.2 | 40 | 160 | 80 | 0.56 | 0.41 | 0.127 |
| 200 | 0.3 | 60 | 140 | 70 | 0.50 | 0.35 | 0.135 |
| 200 | 0.4 | 80 | 120 | 60 | 0.43 | 0.29 | 0.146 |
| 400 | 0.2 | 80 | 320 | 160 | 0.89 | 0.80 | 0.090 |
| 400 | 0.3 | 120 | 280 | 140 | 0.84 | 0.73 | 0.096 |
| 400 | 0.4 | 160 | 240 | 120 | 0.77 | 0.64 | 0.103 |
| 600 | 0.2 | 120 | 480 | 240 | 0.98 | 0.95 | 0.073 |
| 600 | 0.3 | 180 | 420 | 210 | 0.96 | 0.91 | 0.078 |
| 600 | 0.4 | 240 | 360 | 180 | 0.93 | 0.86 | 0.084 |
| 1000 | 0.2 | 200 | 800 | 400 | 1.00 | 1.00 | 0.057 |
| 1000 | 0.3 | 300 | 700 | 350 | 1.00 | 0.99 | 0.061 |
| 1000 | 0.4 | 400 | 600 | 300 | 0.99 | 0.98 | 0.065 |
<!-- END GENERATED: power -->

### 6.3 Recommendation for founder review (not adopted)

* **10 pp pooled effects.** With 3 trials and SD near the calibrated 0.35 to 0.36, about 400
  confirmatory cases (200 corrupted) give power of about 0.8 to 0.9 at m = 9. The Monte Carlo model
  is more conservative (0.80 at N = 400) and drops to 0.60 with 10% abstention and 0.39 with 25%.
  **Proposal:** a confirmatory evaluation set of **600 cases** (300 corrupted), three trials, and a
  pre-registered primary family of **at most 3** comparisons. Calibrated power at 10 pp is then
  about 0.99 without abstention, the Monte Carlo model gives 0.85 at 10% abstention (m = 9; higher
  at m = 3), and the MDE is about 7 pp.
* **Development set**, generated from a different seed and never used for confirmatory tests:
  **about 150 to 200 cases** (20 to 25% of a total of 750 to 800). The allocation table shows
  that, at a fixed total, each 10-point increase in the development share costs about 2 to 9
  points of confirmatory power at 10 pp.
* **5 pp effects** need about N = 1000 even in favourable cases: at N = 1000 power is 0.64 to
  0.89 for the calibrated and central SDs (m = 9 to 1), 0.95 or more only if the SD is as low as
  0.25, 0.23 to 0.53 at SD 0.55, and 0.25 in the Monte Carlo model with 25% abstention. They should
  not be primary hypotheses unless N = 1000 or more is approved.
* **Per-domain effects** of 10 pp are underpowered at every N considered unless the SD is as low
  as 0.25 (calibrated D_vs_A: 0.47 at N = 1000, m = 9; 0.90 at SD 0.25). Per-domain results should be reported as exploratory, or the domain count reduced for a
  confirmatory domain question.
* **Single-trial designs** lose a lot of power (D_vs_A at N = 400: 0.47 with one trial against 0.88
  with three). If live cost forces T = 1, N must roughly double.
* **Caveats:** all variance inputs come from a simulator whose reviewer correlation structure is an
  assumption; real reviewer variance may be larger (use the 0.45 to 0.55 rows). Recompute the
  table from development-set live results before freezing N. Cost of live trials is not
  estimated here and needs founder approval separately.

## 7. Condition E: fairness investigation

### 7.1 Findings

1. **E's advantage is built into the simulator.** The mock AI reviewers (`providers/mock.py`) find an
   error only when one of the verifier's own check families (`run_checks`) fails, plus a
   hedge-word heuristic for semantic qualifiers. E applies those checks without noise. In
   simulation E therefore dominates wherever the verifier has a check, and the A-D versus E gap
   measures the noise parameters, not model ability.
2. **E's coverage has gaps that the 0.2 strata expose.** Applied directly to the dataset, verifier
   1.0.0 rejects 96 of 120 corrupted 0.2 candidates and accepts all 120 correct ones. It misses all
   12 interpretive errors in the dataset (summary over- or understated, hedge removed or added),
   11 logic support errors (wrong rule or blocking rule cited, invalid derivation), because it
   checks the logic verdict but not the cited rules, and one misattributed compliance support
   reference (`support_misattributed`, development split).
   Those logic errors are labelled "deterministic" because a rule could check them; verifier
   1.0.0 does not.
3. **In experiment_002 (SIMULATED)** E's automated detection is 90.6% on deterministic corrupted
   evaluation observations and **0%** on interpretive ones, where A, B, D and D5 detect 8% to 25%
   (8 cases, three trials; CIs wide, unadjusted). Mechanism-level counts (E, D5, A) for the
   cases E missed: `wrong_rule_cited` 0/9, 0/9, 1/9; `wrong_block_cited` 0/6 for all;
   `invalid_derivation` 0/3 for all; `summary_overstated` 0/12, 0/12, 1/12; `hedge_removed`
   0/6, 2/6, 2/6.
4. **The verifier was not retuned** and the simulator was not changed for this analysis. The
   verifier stays at 1.0.0; its coverage gaps are recorded, not patched, so 0.1.0 and 0.2
   results remain comparable.

### 7.2 Proposed fair comparison (for founder decision)

1. **Stratify every E comparison** by verifiability class (`deterministic`, `interpretive`) and by
   *verifier coverage of the corrupted claim* (whether verifier 1.0.0 has a check for it),
   pre-registered. Report E's advantage only within strata. Pooled E results are descriptive.
2. **Primary E question:** in the deterministic, covered stratum, does a deterministic check beat
   a model reviewer with the same evidence (E vs D5)? This is a fair test of automation where
   automation is possible.
3. **Secondary E question:** in the interpretive and uncovered strata, what happens when E accepts
   by default? Report E acceptances there as *unverified acceptances*, not as reviewer judgments,
   and report coverage next to EDR.
4. **Mixed design.** Compare F (verifier first, then a model) with D5 in the uncovered strata, where
   F must rely on the model.
5. **Dataset.** Enlarge the interpretive stratum (12 of 120 corrupted cases in 0.2) to at least a
   quarter of corrupted cases so these strata can be powered, or state in advance that they are
   exploratory.
6. **Evidence about models must come from live runs.** The simulator cannot test this question;
   the mock run only checks that the stratified pipeline works.

Implemented now: `stratify_by` and `stratified_comparisons` in the config, slice metrics by
verifiability class, corruption scope, family, answer class and mechanism, and the exploratory
tables in section 8. Not implemented: the coverage-of-corrupted-claim stratum (needs a mapping
from mechanism to verifier rule that should be frozen in the protocol first).

## 8. Escalation separated from detection

### 8.1 Definitions (`metric_definitions: "v2"`)

| Metric | Numerator / denominator |
|---|---|
| Automated detection rate (EDR) | corrupted primary observations rejected / corrupted primary observations |
| False acceptance rate | corrupted accepted / corrupted |
| False rejection rate | correct rejected / correct |
| Escalation rate | escalated / all; also reported separately for corrupted and correct |
| Abstention rate | abstained / all |
| Human-resolved escalations | placeholder, `available: false` (no human review step exists yet) |
| Escalation-as-detection upper bound | (rejected + escalated) / corrupted; a bound, never the primary metric |

Every primary observation has exactly one outcome; `outcome_partition` checks that the counts add
up. An escalation is **never** counted as a detection under v2; the confirmatory paired tests use
automated detection. v1 runs keep their v1 definitions and are labelled as such in reports and
the dashboard.

### 8.2 Experiment 001 under its original definitions (historical, unchanged)

<!-- BEGIN GENERATED: experiment-001-v1 -->
Run `experiment_001-mock-20261201T165841Z-c8fd91c9` (SIMULATED; dataset 0.1.0-pilot; metric definitions v1). Integrity: hashes match.

| Condition | EDR (v1: escalation counted as rejection) | FAR | FRR | Escalation | EDR if escalation = abstain |
|---|---|---|---|---|---|
| A | 46.7% (84/180) | 48.9% (88/180) | 6.1% (11/180) | 0.0% (0/360) | 46.67% |
| B | 50.0% (90/180) | 48.3% (87/180) | 0.0% (0/180) | 0.0% (0/360) | 50.00% |
| C | 44.4% (80/180) | 45.0% (81/180) | 0.6% (1/180) | 0.0% (0/360) | 44.44% |
| D | 56.1% (101/180) | 40.6% (73/180) | 5.6% (10/180) | 0.0% (0/360) | 56.11% |
| D5 | 56.1% (101/180) | 40.6% (73/180) | 0.0% (0/180) | 0.0% (0/360) | 56.11% |
| E | 86.7% (156/180) | 13.3% (24/180) | 0.0% (0/180) | 0.0% (0/360) | 86.67% |
| F | 90.0% (162/180) | 10.0% (18/180) | 4.4% (8/180) | 19.2% (69/360) | 56.11% |
<!-- END GENERATED: experiment-001-v1 -->

Under v1, F's 90.0% included escalations as rejections (19.2% of F's observations were
escalated). Scored as abstentions they give 56.1%. The 0.1.0 rates are kept as historical
values of the 0.1.0 pilot and are not recomputed under v2.

### 8.3 Experiment 002 (SIMULATED, dataset 0.2, v2 definitions)

<!-- BEGIN GENERATED: experiment-002 -->
> **SIMULATED (mock mode): reviewer behaviour is produced by a parameterised simulator. These numbers are not evidence about any real AI model.**

Pinned run `experiment_002-mock-20261201T190003Z-717d5ef9`: fresh re-run content hashes MATCH the pinned manifest.

- `decisions.jsonl` `442bf19f1ca4fda92627ab0e46e55d475844a9f8ae25ec550361ef182e8d9c50`
- `metrics.json` `3bfde73b569eddc7e9e0d53f58387cc6a3390d5f838cd6f564e4d5f3e2950c23`
- `reviewer_records.jsonl` `0448f0947339a2170a75229f20cf155a493dcb392128883662d5af200356dee0`
- `statistics.json` `2bb38c505540d96012dae8c64bcce0658aee8beeff1b5533c1d2f7c36a1e999e`

| Condition | Automated detection | False acceptance | False rejection | Escalation (corrupted) | Escalation (correct) | Abstention | Upper bound (escalation as detection) |
|---|---|---|---|---|---|---|---|
| A | 34.3% (74/216) | 58.3% (126/216) | 6.9% (15/216) | 0.0% (0/216) | 0.0% (0/216) | 4.2% (18/432) | 34.3% (74/216) |
| B | 36.6% (79/216) | 63.4% (137/216) | 0.0% (0/216) | 0.0% (0/216) | 0.0% (0/216) | 0.2% (1/432) | 36.6% (79/216) |
| C | 39.8% (86/216) | 55.6% (120/216) | 0.5% (1/216) | 0.0% (0/216) | 0.0% (0/216) | 2.5% (11/432) | 39.8% (86/216) |
| D | 48.1% (104/216) | 46.8% (101/216) | 6.0% (13/216) | 0.0% (0/216) | 0.0% (0/216) | 2.5% (11/432) | 48.1% (104/216) |
| D5 | 51.4% (111/216) | 46.8% (101/216) | 0.0% (0/216) | 0.0% (0/216) | 0.0% (0/216) | 0.9% (4/432) | 51.4% (111/216) |
| E | 80.6% (174/216) | 19.4% (42/216) | 0.0% (0/216) | 0.0% (0/216) | 0.0% (0/216) | 0.0% (0/432) | 80.6% (174/216) |
| F | 54.2% (117/216) | 16.2% (35/216) | 0.0% (0/216) | 29.6% (64/216) | 3.2% (7/216) | 0.0% (0/432) | 83.8% (181/216) |

| Comparison | EDR a - b | 95% CI | p (Holm) |
|---|---|---|---|
| B_vs_A | +0.023 | [-0.032, +0.079] | 0.8303 |
| C_vs_B | +0.032 | [-0.032, +0.097] | 0.8303 |
| D_vs_A | +0.139 | [+0.060, +0.218] | 0.0092 |
| D5_vs_B | +0.148 | [+0.060, +0.241] | 0.0092 |
| E_vs_B | +0.440 | [+0.324, +0.560] | 0.0009 |
| E_vs_D5 | +0.292 | [+0.190, +0.394] | 0.0009 |
| F_vs_A | +0.199 | [+0.111, +0.287] | 0.0009 |
| F_vs_E | -0.264 | [-0.343, -0.185] | 0.0009 |
| B_unanimous_vs_majority | +0.218 | [+0.153, +0.287] | 0.0009 |

Exploratory, within `corruption_scope` strata (unadjusted p):

| Stratum | Comparison | corrupted cases | EDR a | EDR b | a - b | 95% CI | p |
|---|---|---|---|---|---|---|---|
| final_answer | D_vs_A | 47 | 0.546 | 0.347 | +0.199 | [+0.099, +0.298] | 0.0009 |
| final_answer | D5_vs_B | 47 | 0.624 | 0.383 | +0.241 | [+0.114, +0.369] | 0.0009 |
| final_answer | E_vs_B | 47 | 1.000 | 0.383 | +0.617 | [+0.482, +0.752] | 0.0001 |
| final_answer | E_vs_D5 | 47 | 1.000 | 0.624 | +0.376 | [+0.262, +0.496] | 0.0001 |
| final_answer | F_vs_A | 47 | 0.667 | 0.347 | +0.319 | [+0.213, +0.433] | 0.0001 |
| final_answer | F_vs_E | 47 | 0.667 | 1.000 | -0.333 | [-0.425, -0.241] | 0.0001 |
| supporting_only | D_vs_A | 25 | 0.360 | 0.333 | +0.027 | [-0.093, +0.133] | 0.8208 |
| supporting_only | D5_vs_B | 25 | 0.307 | 0.333 | -0.027 | [-0.093, +0.027] | 0.7520 |
| supporting_only | E_vs_B | 25 | 0.440 | 0.333 | +0.107 | [-0.053, +0.280] | 0.3397 |
| supporting_only | E_vs_D5 | 25 | 0.440 | 0.307 | +0.133 | [+0.000, +0.293] | 0.1138 |
| supporting_only | F_vs_A | 25 | 0.307 | 0.333 | -0.027 | [-0.120, +0.053] | 0.7870 |
| supporting_only | F_vs_E | 25 | 0.307 | 0.440 | -0.133 | [-0.267, -0.027] | 0.1279 |

Exploratory, within `domain` strata (unadjusted p):

| Stratum | Comparison | corrupted cases | EDR a | EDR b | a - b | 95% CI | p |
|---|---|---|---|---|---|---|---|
| compliance_mapping | D_vs_A | 18 | 0.518 | 0.241 | +0.278 | [+0.093, +0.481] | 0.0266 |
| compliance_mapping | D5_vs_B | 18 | 0.611 | 0.185 | +0.426 | [+0.222, +0.630] | 0.0032 |
| compliance_mapping | E_vs_B | 18 | 1.000 | 0.185 | +0.815 | [+0.630, +0.963] | 0.0002 |
| compliance_mapping | E_vs_D5 | 18 | 1.000 | 0.611 | +0.389 | [+0.204, +0.593] | 0.0018 |
| compliance_mapping | F_vs_A | 18 | 0.648 | 0.241 | +0.407 | [+0.204, +0.611] | 0.0033 |
| compliance_mapping | F_vs_E | 18 | 0.648 | 1.000 | -0.352 | [-0.518, -0.185] | 0.0024 |
| document_extraction | D_vs_A | 18 | 0.444 | 0.167 | +0.278 | [+0.130, +0.444] | 0.0050 |
| document_extraction | D5_vs_B | 18 | 0.444 | 0.241 | +0.204 | [+0.018, +0.407] | 0.0971 |
| document_extraction | E_vs_B | 18 | 0.556 | 0.241 | +0.315 | [+0.037, +0.574] | 0.0711 |
| document_extraction | E_vs_D5 | 18 | 0.556 | 0.444 | +0.111 | [-0.018, +0.278] | 0.2822 |
| document_extraction | F_vs_A | 18 | 0.389 | 0.167 | +0.222 | [+0.037, +0.407] | 0.0620 |
| document_extraction | F_vs_E | 18 | 0.389 | 0.556 | -0.167 | [-0.315, -0.056] | 0.0315 |
| logical_reasoning | D_vs_A | 18 | 0.296 | 0.241 | +0.056 | [-0.037, +0.148] | 0.4531 |
| logical_reasoning | D5_vs_B | 18 | 0.278 | 0.315 | -0.037 | [-0.185, +0.093] | 0.7505 |
| logical_reasoning | E_vs_B | 18 | 0.667 | 0.315 | +0.352 | [+0.148, +0.574] | 0.0137 |
| logical_reasoning | E_vs_D5 | 18 | 0.667 | 0.278 | +0.389 | [+0.185, +0.593] | 0.0104 |
| logical_reasoning | F_vs_A | 18 | 0.333 | 0.241 | +0.093 | [-0.037, +0.222] | 0.2758 |
| logical_reasoning | F_vs_E | 18 | 0.333 | 0.667 | -0.333 | [-0.481, -0.185] | 0.0020 |
| math_reasoning | D_vs_A | 18 | 0.667 | 0.722 | -0.056 | [-0.185, +0.074] | 0.6153 |
| math_reasoning | D5_vs_B | 18 | 0.722 | 0.722 | +0.000 | [+0.000, +0.000] | 1.0000 |
| math_reasoning | E_vs_B | 18 | 1.000 | 0.722 | +0.278 | [+0.110, +0.500] | 0.0640 |
| math_reasoning | E_vs_D5 | 18 | 1.000 | 0.722 | +0.278 | [+0.111, +0.500] | 0.0600 |
| math_reasoning | F_vs_A | 18 | 0.796 | 0.722 | +0.074 | [-0.037, +0.185] | 0.3592 |
| math_reasoning | F_vs_E | 18 | 0.796 | 1.000 | -0.204 | [-0.352, -0.074] | 0.0324 |

Exploratory, within `verifiability_class` strata (unadjusted p):

| Stratum | Comparison | corrupted cases | EDR a | EDR b | a - b | 95% CI | p |
|---|---|---|---|---|---|---|---|
| deterministic | D_vs_A | 64 | 0.510 | 0.370 | +0.141 | [+0.052, +0.234] | 0.0029 |
| deterministic | D5_vs_B | 64 | 0.568 | 0.391 | +0.177 | [+0.083, +0.276] | 0.0013 |
| deterministic | E_vs_B | 64 | 0.906 | 0.391 | +0.516 | [+0.391, +0.635] | 0.0001 |
| deterministic | E_vs_D5 | 64 | 0.906 | 0.568 | +0.339 | [+0.234, +0.448] | 0.0001 |
| deterministic | F_vs_A | 64 | 0.609 | 0.370 | +0.240 | [+0.156, +0.328] | 0.0001 |
| deterministic | F_vs_E | 64 | 0.609 | 0.906 | -0.297 | [-0.380, -0.213] | 0.0001 |
| interpretive | D_vs_A | 8 | 0.250 | 0.125 | +0.125 | [-0.042, +0.333] | 0.5042 |
| interpretive | D5_vs_B | 8 | 0.083 | 0.167 | -0.083 | [-0.250, +0.000] | 1.0000 |
| interpretive | E_vs_B | 8 | 0.000 | 0.167 | -0.167 | [-0.417, +0.000] | 0.5060 |
| interpretive | E_vs_D5 | 8 | 0.000 | 0.083 | -0.083 | [-0.208, +0.000] | 0.5001 |
| interpretive | F_vs_A | 8 | 0.000 | 0.125 | -0.125 | [-0.292, +0.000] | 0.4978 |
| interpretive | F_vs_E | 8 | 0.000 | 0.000 | +0.000 | [+0.000, +0.000] | 1.0000 |
<!-- END GENERATED: experiment-002 -->

Reading (all SIMULATED; for pipeline checking only): with escalation separated, F's automated
detection (54.2%) is far below E (80.6%); 29.6% of F's corrupted observations and 3.2% of its
correct observations are escalated. Of the 71 escalations, 64 are on corrupted candidates, which
gives an upper bound of 83.8%. Whether escalation is worth its human cost cannot be assessed
until human resolution is recorded.

## 9. Reproducibility records

| Record | Value |
|---|---|
| Dataset 0.1.0-pilot (unchanged) | seed 20261201; combined `fe2a2fc9f53b2a8a76f28560785b1d5c83c956a96afb9ec410ff9436c80f5ad8`; development `261da015...0081`; evaluation `2e4b496e...5117` |
| Dataset 0.2.0-provisional | seed 20261202; combined `ae5cc102f006929dbcc72a509fd5d6496789ffea1ecb877e5fa1219d33d38d76` (full file hashes in section 3.4) |
| experiment_001 run (unchanged) | `experiment_001-mock-20261201T165841Z-c8fd91c9`; decisions `037694f3...0d3a`, metrics `3e817a67...ac59`, reviewer records `a8c301c5...c759`, statistics `4157e990...a86e` |
| experiment_002 config | `configs/experiment_002.json`, config hash prefix `717d5ef9`, dataset `expected_sha256` = evaluation file hash above |
| experiment_002 run (SIMULATED) | `experiment_002-mock-20261201T190003Z-717d5ef9` (started 2026-12-01 19:00:03 UTC); content hashes in `results/pinned/experiment_002-mock-20261201T190003Z-717d5ef9.manifest.json` and in [reproducibility.md](reproducibility.md) |
| Run produced from | commit `54be92b` on `phase-1.2`. Later commits changed reporting, audit and documentation code only, so `source.package_tree_sha256` of a fresh run differs while the four content hashes still match. [Erratum, Phase 1.3: `54be92b` is not on GitHub; it was a local commit before upload. The published Phase 1.2 commit is `d8f0f07`, whose package tree hash is `22489156…` (manifest: `962796ee…`); the four content hashes match at `d8f0f07`. See [phase1_2_errata.md](phase1_2_errata.md), D3 and D4.] |

**Why a pinned manifest and not the full records.** The full experiment_002 records are about
17 MB and six more files [Erratum, Phase 1.3: measured 13 files, 18,225,328 bytes locally including the `audit.sqlite` index; 12 files, 12,794,032 bytes are committed in Phase 1.3 without the index; see [phase1_2_errata.md](phase1_2_errata.md), D5]; the repository is kept small enough for upload through the GitHub web
interface (under 100 files). CI and `scripts/reproduce_phase1.sh` re-run the config and compare
the four content hashes bit for bit. Limitation: the records themselves are not inspectable
without running the pipeline (founder decision 7 in section 12).

Cross-version results (fresh virtual environments, `pip install -e ".[dev,dashboard]"` with the
latest dependency versions resolved on 2026-12-01, as in the CI test matrix; and the pinned
`requirements-lock.txt` on 3.12, as in the CI reproduction job):

| Check | CPython 3.11.18 (latest deps) | 3.12.16 (latest deps) | 3.13.18 (latest deps) | 3.12.16 (`requirements-lock.txt`) |
|---|---|---|---|---|
| numpy / scipy | 2.4.6 / 1.17.1 | 2.5.5 / 1.18.1 | 2.5.5 / 1.18.1 | 2.5.5 / 1.18.1 |
| `generate-dataset --check` (0.1.0) | MATCH `fe2a2fc9...` | MATCH | MATCH | MATCH |
| `generate-dataset --version 0.2 --check` | MATCH `ae5cc102...` | MATCH | MATCH | MATCH |
| `validate-dataset --independent` (0.1.0 / 0.2) | 200/200, 240/240 (final answer 240/240) | same | same | same |
| `reproduce` experiment_001 (4 content hashes) | MATCH | MATCH | MATCH | MATCH |
| `reproduce --manifest` experiment_002 (4 content hashes) | MATCH | MATCH | MATCH | MATCH |
| `phase12-report --check` | up to date | up to date | up to date | up to date |
| `scripts/verify_dashboard.py` | 297/297 | 297/297 | 297/297 | 297/297 |

All four content hashes of both runs and both dataset hashes are therefore identical across the
three Python versions and both dependency sets. Each environment was a new virtual environment
on a fresh export of the commit (no `PYTHONPATH`, bytecode writing disabled), on Linux x86_64,
2026-12-01. These are local runs; GitHub CI has not run this branch yet. [Erratum, Phase 1.3: GitHub CI run 46728546226 on `d8f0f07` completed with success, 5 of 5 jobs, 1:38:09 PM to 1:41:38 PM CT on 1 Dec 2026; see [phase1_2_errata.md](phase1_2_errata.md), D1.]

## 10. Test results

Same results in all four environments above (exit code 0 for every step):

| Step | Result |
|---|---|
| `ruff check .`, `ruff format --check .` | clean |
| `mypy` (settings in `pyproject.toml`, 24 source files) | no issues |
| `pytest` | **174 passed, 1 xfailed, 0 failed, 0 skipped, 0 errors** (175 collected; Phase 1.1 had 142: 141 passed, 1 xfailed) |
| Expected failure | `test_no_answer_class_identifies_the_label` (strict xfail, dataset 0.1.0) still fails as expected; `test_known_answer_class_shortcuts_are_exactly_the_documented_ones` (0.1.0) passes unchanged |
| New non-xfail purity tests on 0.2 | `test_no_answer_class_identifies_the_label_v2` (Phase 1.1 definition, pooled and per split) and `test_v2_every_answer_class_has_both_labels_in_each_split` (both class definitions, n >= 1) pass |
| Branch coverage, `live_runner.py` + `providers/live.py` | **99%** (435 statements, 3 missed; 96 branches, 2 partial); gate `--fail-under=90` passes |
| Branch coverage, whole package | 91% |

Tests per file: dashboard 12, dataset 21, experiment 18, integrity 25, leakage 4, live runner 46,
metrics and statistics 9, numeric 21, providers 8, scoring and consensus 5, verifier 6.
No test was removed, skipped or weakened; the Phase 1.1 tests run unchanged.

## 11. Unresolved limitations

1. **All experimental numbers are SIMULATED.** Mock reviewers are a parameterised simulator;
   hypotheses about correlated failure are inputs, not findings.
2. **Dataset 0.2 is provisional, synthetic, template-based, small and single-author.** Templates
   are few; real analytical outputs are longer and less structured.
3. **Leakage: absence of evidence at modest sizes.** A surface leak around AUC 0.55 cannot be
   excluded; the official seed was looked at three times; the probe seeds guided the design.
   Classifiers that a language model could outperform were not tried (for example, a fine-tuned
   text model).
4. **Judge independence is partial.** Separate code that never reads labels, but the same author
   and the same closed vocabulary as the generator. No human annotation yet.
5. **Verifiability class is assigned by the generator's author.** It says whether a rule *could*
   decide an error, not whether verifier 1.0.0 does.
6. **Condition E remains advantaged by construction in mock mode**, and its coverage gaps are
   documented, not fixed (section 7).
7. **Power analysis uses simulated variance**; the Monte Carlo model's parameters are
   assumptions. Abstention in live runs is unknown.
8. **Interpretive stratum too small** (12 corrupted cases) for any inference.
9. **No human resolution of escalations**; only an upper bound is available.
10. **Pinned-manifest-only record for experiment_002** (section 9).
11. **0.1.0-pilot keeps its leak** (answer class and vocabulary). It is a historical baseline and
    must not be used for live runs.
12. **Not yet run on GitHub CI.** Local runs only; the workflow now also triggers on pushes to
    `phase-1.2`. [Erratum, Phase 1.3: resolved. GitHub CI run 46728546226 on `d8f0f07` passed
    5 of 5 jobs, 1:38:09 PM to 1:41:38 PM CT on 1 Dec 2026; see [phase1_2_errata.md](phase1_2_errata.md), D1.]

## 12. Decisions requiring founder approval

1. **Confirmatory sample size and allocation** (section 6.3): proposed 600 confirmatory cases
   (300 corrupted) and 150 to 200 development cases from a separate seed; three trials. Not
   frozen.
2. **Confirmatory comparison family**: proposed at most 3 pre-registered primary comparisons;
   the other comparisons secondary.
3. **Condition E comparison** (section 7.2): stratify by verifiability class and verifier
   coverage; E vs D5 in the deterministic, covered stratum as the E question; E acceptances in
   uncovered strata reported as unverified.
4. **Dataset scope**: enlarge the interpretive stratum to at least a quarter of corrupted cases,
   or declare it exploratory.
5. **Label validation by people**: an external or human annotation sample of 0.2 (or of its
   successor) before any confirmatory use.
6. **Once-only confirmatory dataset**: freeze the generator, fix the seed in advance, generate
   once and audit once; no further design changes after that audit.
7. **Records policy**: keep experiment_002 as a pinned manifest, or commit full records (adds
   about 17 MB and six files). [Erratum, Phase 1.3: measured size in
   [phase1_2_errata.md](phase1_2_errata.md), D5; decision F3(a) taken: the full records are now committed in
   `results/mock/experiment_002-mock-20261201T190003Z-717d5ef9/`.]
8. **Merging `phase-1.2` into `main`**, after review.
9. **Live pilot** (unchanged from Phase 1.1): providers, model ids, budget ceilings; still not
   authorised.
10. **License**: unchanged; none selected, none added.
