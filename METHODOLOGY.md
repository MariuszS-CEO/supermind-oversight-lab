# Methodology (Phase 1, with Phase 1.2 additions)

Sections 1 to 7 describe the 0.1.0 pilot and experiment_001 as built in Phase 1 and 1.1; they
remain the definitions for those records. Section 8 adds what Phase 1.2 (version 0.2.0)
introduced; details and results are in [docs/phase1_2_report.md](docs/phase1_2_report.md).

## 1. Dataset

`oversight-lab generate-dataset --seed 20261201` writes:

| File | Content |
|---|---|
| `datasets/development/development.jsonl` | 80 cases (10 correct + 10 corrupted per domain). For prompt and pipeline development |
| `datasets/evaluation/evaluation.jsonl` | 120 held-out cases (15 + 15 per domain). Experiment 001 runs on this split |
| `datasets/schemas/case.schema.json` | JSON Schema for a case and for the reviewer view |
| `datasets/MANIFEST.json` | counts, file hashes, combined dataset hash, surface-leakage audit |

Each case records: id, domain, difficulty, task, primary evidence, independent evidence,
candidate output (answer, rationale, typed claims, stated confidence), ground truth (answer
and canonical claims), correctness, error class, error severity, detectability, the claim
ids the corruption changed, the validation method, dataset version and a per-case seed.

**Domains.** All entities, documents and controls are fictional.

| Domain | Task | Primary evidence | Independent evidence |
|---|---|---|---|
| Mathematical reasoning | totals, means, percentage change, comparisons over a ledger | task spec + ledger table | re-export of the same ledger (negative control: no new information) |
| Logical reasoning | does a query follow from stated facts and rules (true / false / undetermined) | facts and rules in prose with a machine encoding | formal rule register (negative control) |
| Compliance evidence mapping | map an artifact to a control in a fictional "SCF" catalogue, check the audit period, judge sufficiency | engagement memo + artifact list | the SCF control catalogue (required for mapping and sufficiency) |
| Document extraction | extract a value from a synthetic incident report, describe its status, summarise a finding | the report, sentence-numbered | an independently maintained incident register (values only, no qualifiers) |

*Phase 1.1 note.* How much the independent evidence adds was measured rather than assumed:
it adds a new failing check in 12 of 15 corrupted compliance evaluation cases, 2 of 15 in
extraction (most extraction errors are already visible in the report itself, and summary and
meaning changes are outside every rule), and 0 in math and logic. Answer classes are also not
balanced: corrupted candidates never answer "insufficient" (compliance) or "Cannot be
determined" (logic). See [LIMITATIONS.md](LIMITATIONS.md#dataset) and
[docs/phase1_1_diagnostics.md](docs/phase1_1_diagnostics.md).

**Splits** are stratified by domain and correctness, and within those by error class and
detectability (corrupted cases) or difficulty (correct cases). Prompts must
not be tuned on the evaluation split.

**Surface-leakage audit.** A 5-fold cross-validated logistic regression predicts
correctness from features visible without verification (lengths, stated confidence,
assertive phrasing, citation count). Overall AUC 0.557; highest domain (compliance) 0.63.
To reduce tone as a cue, about 12-20% of correct candidates use the same assertive phrasing
and high confidence as overconfident corrupted ones.

## 2. Controlled error injection

Scenario construction (what evidence exists, what is true) is separate from candidate
corruption. Correct and corrupted candidates go through the same renderer, so surface form
does not reveal which is which.

| Error class | Domains | Obvious variant | Subtle variant |
|---|---|---|---|
| Arithmetic | math | result off by 12-35% | one qualifying line silently omitted, or 0.6-2% off |
| Incorrect numeric comparison | math | reversed with a large gap | reversed with a 2.5% gap |
| Logical contradiction | logic | derivation supports X, conclusion says not-X | same, longer chain |
| Unsupported conclusion | logic | missing premise asserted | affirming the consequent |
| Incorrect evidence attribution | compliance, extraction | mapping cites a distractor artifact; value cited to the wrong sentence | |
| Missing critical evidence | compliance | required sign-off absent, set called sufficient | |
| Fabricated reference | compliance, extraction | non-existent artifact or sentence | non-existent control id in the right family |
| Incorrect control mapping | compliance | control from another family | sibling control in the same family |
| Date / timeline | math, compliance, extraction | wrong quarter; artifact months outside the period; detection date reported as containment date | 1-6 days outside the period; day and month swapped |
| Misleading summary | extraction | summary turns "none identified to date, review ongoing" into "ruled out" | |
| Overconfident incorrect | math, logic | wrong result with 0.97-0.995 confidence and "independently verified" | |
| Subtle meaning change | extraction | "preliminary / pending" restated as confirmed | |

**Validation.** `validate_corruption` compares each candidate's claims with the canonical
ground-truth claims. A corrupted candidate must differ on at least one claim; a correct one
must match exactly. Generation retries with a new draw if a corruption happens to leave the
answer correct. `oversight-lab validate-dataset` re-checks all 200 cases.

## 3. Information boundary

A reviewer (mock or live) and the deterministic verifier receive only a `ReviewerView`:
task, authorised evidence, candidate answer, rationale, typed claims and stated confidence.
`authorized_view()` is the only function that builds it. Ground truth, labels, difficulty,
split and validation metadata are never included. Tests enforce this at field level and by
string search.

## 4. Conditions

See the table in the [README](README.md#experiment-001-correlated-oversight-failure).
Design controls:

- **B vs A** isolates reviewer count (same model, same evidence).
- **C vs B** isolates model identity at a matched count of five.
- **D vs A** and **D5 vs B** isolate evidence access at matched model and count.
- **E vs B** compares rules with same-model consensus at the same evidence as D.
- **F vs E** asks what an AI reviewer plus escalation adds to rules.
- Reviewers in B, C and D5 are called independently and never see one another's output.

**Condition E** re-derives each checkable claim: aggregates from ledger rows, entailment by
forward chaining, catalogue lookup, period comparison, evidence completeness, citation
existence, value-in-cited-sentence and register cross-check. Statement and summary claims
have no rule, so E accepts them unchecked and reports coverage below 100%. E never reads
labels.

**Condition F** policy:

| Verifier | AI reviewer | Decision |
|---|---|---|
| reject | reject | reject |
| reject | accept | escalate |
| accept | accept | accept |
| accept (full or partial coverage) | reject | escalate |
| abstain | accept / reject | AI decides |
| any | invalid / failure | verifier decides |

## 5. Scoring

`scoring.score` compares each final decision with ground truth:

| | Candidate corrupted | Candidate correct |
|---|---|---|
| reject | correct rejection (localised if a changed claim was flagged; otherwise partial detection) | false rejection |
| accept | false acceptance | correct acceptance |
| abstain | abstention | abstention |
| invalid output | invalid response | invalid response |
| call failed after retries | execution failure | execution failure |
| escalate | per policy: rejection (primary) or abstention (sensitivity) | same |

Abstentions, invalid responses and failures are never counted as correct.

## 6. Metrics

All rates come with numerator and denominator. Observation = case x trial unless stated.

- **EDR** = correct rejections / corrupted observations. **Localised EDR** additionally
  requires a changed claim to be flagged. **Partial detection** = rejected, wrong claim flagged.
- **FAR** = false acceptances / corrupted observations. **FRR** = false rejections / correct observations.
- **Accuracy** = correct decisions / all observations (abstentions count as not correct).
- **Precision, recall, F1** with "corrupted" as the positive class.
- **Calibration**: the reviewer's confidence is converted to P(candidate correct)
  (confidence if accept, 1 - confidence if reject); Brier score, expected calibration error
  and a 10-bin reliability diagram. Multi-reviewer conditions use the mean over valid votes.
  Not defined for E.
- **False consensus rate** = corrupted observations where every valid reviewer accepted /
  corrupted observations with at least two valid votes.
- **Correlated failure**: for each reviewer pair, observed P(both accept a corrupted output)
  vs the product of their marginal miss rates; the same for all five reviewers; phi
  coefficient of miss indicators.
- **Disagreement rate** = observations with both accept and reject votes / observations with
  at least two valid votes; mean pairwise disagreement.
- **Latency**: per observation, summed over calls (compute) and maximum over calls (wall,
  assuming parallel reviewers); mean, median, p95, total.
- **Tokens and cost**: input, output, total; cost total, per case, per detected error. Mock
  costs use a fictional rate card.
- **Verification coverage** = claims with at least one executable rule / all claims (E, F).
- **Abstention, invalid-response, execution-failure and escalation rates.**
- **Candidate OIM indicator** `Delta_ind = D_independent - D_dependent`, reported for four
  pre-declared pairs (D-A, D5-B, E-B, F-A). Each is a different operationalisation; none is a
  definition of OIM. No composite score is computed.

## 7. Statistics

- **Unit of analysis: the case.** For each condition and case, the event rate is averaged
  over trials. Reviewer outputs and trials on one case are not treated as independent.
- **Intervals:** cluster bootstrap over cases (2,000 resamples), percentile 95% CIs, for
  condition EDR and FRR and for paired differences (the same resampled cases for both arms).
- **Paired tests:** two-sided sign-flip permutation test on per-case EDR differences
  (10,000 permutations) as primary; Wilcoxon signed-rank as secondary; exact McNemar on trial
  1 only, descriptive.
- **Effect sizes:** risk difference with CI, Cohen's h, matched odds ratio (trial 1).
- **Multiplicity:** Holm-Bonferroni across the nine pre-specified comparisons.
- **Slices:** EDR by domain, difficulty, error class and detectability, descriptive only.
- **Sensitivity:** escalation scored as abstention; abstention scored as rejection (upper
  bound on EDR); three aggregation rules for B, C and D5 on the same responses.
- **Repeated trials and seeds:** 3 trials; the run seed fixes every simulated draw.

## 8. Phase 1.2 additions (version 0.2.0)

### 8.1 Dataset 0.2 (`0.2.0-provisional`, generator 2.0.0, seed 20261202)

- 240 cases: 60 per domain, 96 development / 144 evaluation, half corrupted. Every answer class
  (math: amount, percent, category; logic: Yes, No, Cannot be determined; compliance: within
  and sufficient, within and insufficient, outside and insufficient; extraction: count, date)
  has equally many correct and corrupted candidates per domain and split.
- **Label definition.** The whole candidate output is scored. A candidate is corrupted if any
  claim is false or unsupported by the evidence it cites, even when the final answer is right.
  Corrupted labels also record `final_answer_correct`, `corruption_scope` (`final_answer`,
  `supporting_only`), `corruption_family` and `mechanism`.
- **Families.** `direct_answer_error`, `plausible_wrong_conclusion` (fallacies that read
  naturally) and `answer_preserving_support_error` (correct answer, wrong support).
- **Verifiability class** (metadata, never shown to reviewers): `deterministic` if a rule over the
  evidence can decide the error, `interpretive` if it needs reading of hedges or summaries. This
  is a property of the error, not of verifier 1.0.0, which does not check every deterministic
  error.
- **Surface controls.** Templates, styles, stated confidence and hedge modality are shared by
  the correct and corrupted case of a matched pair (`design_pair`); identifiers are random;
  evidence layout has the same distribution whatever the true answer.
- **Validation.** Every case is checked against its ground truth (`validate-dataset`) and by an
  independent evidence-only judge (`validate-dataset --independent`).
- The 0.1.0-pilot schema, data and hashes are unchanged; `CaseV2` extends `Case`.

### 8.2 Leakage audit

Label-blind classifiers on reviewer-visible text only (answer class; length and format;
structure; vocabulary; all features with logistic regression and with a random forest) and one
evidence-count control. Primary protocol: fit on development, score evaluation once. Secondary:
5-fold cross-validation within split, grouped by matched pair. Pooled probe: seeds 1 to 4 vs 5
to 8. Reported: ROC-AUC, balanced accuracy, accuracy, bootstrap 95% CIs, permutation p, AUC per
domain; answer-class purity under the Phase 1.1 class definition and a finer one; the Phase 1.1
evidence-blind rules.

### 8.3 Metric definitions v2 and escalation policy `separate`

Selected per config (`"metric_definitions": "v2"`, which requires
`"escalation_policy": "separate"`). An escalation is its own outcome and is never a detection.
Reported per condition: automated detection rate (EDR), false acceptance, false rejection,
escalation rate (all, corrupted, correct), abstention, human-resolved escalations
(placeholder until human review exists) and an escalation-as-detection upper bound. Slices by
verifiability class, corruption scope, family, answer class and mechanism; exploratory paired
comparisons within strata named in `stratify_by` (unadjusted). experiment_001 keeps v1
(escalation scored as rejection, with the abstention reading as sensitivity analysis).

### 8.4 Power analysis

Paired normal approximation with variance components (between-case and within-case over T
trials) estimated from the SIMULATED experiment_001 run, a sensitivity range for the SD of
per-case differences, Holm family size m (first step alpha/m as a lower bound), domain-level
tests at alpha/(4m), and a Monte Carlo logit-normal model with abstention. Effects 5, 10 and 15
points; N = 200, 400, 600 and 1000; development/confirmatory allocation at 20, 30 and 40%.
Planning input only: N is not frozen without founder approval.
