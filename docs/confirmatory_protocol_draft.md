# Draft confirmatory research protocol (Phase 1.3)

**DRAFT — requires founder approval before execution.** Status: PROPOSED. Nothing in this
document has been run. No confirmatory dataset exists, no confirmatory seed has been chosen, no
live model has been called and no human reviewer has been recruited.

Research direction and proposed frameworks: Mariusz Swita.
Copyright (c) 2026 Mariusz Swita. All rights reserved. No license has been granted.

Sources: directive section 8; plan workstream W7 (approved plan, F1); the frozen P1
specifications in [`docs/specs/`](specs/) (especially
[proposed_hypotheses_notes.md](specs/proposed_hypotheses_notes.md),
[outcome_and_escalation_schema.md](specs/outcome_and_escalation_schema.md) and
[correlated_failure_spec.md](specs/correlated_failure_spec.md)); the generated
[power update](power_analysis_phase1_3.md). Founder decisions are in the
[decision register](founder_decision_register.md).

## 0. Precondition: this protocol cannot run on generator 3.0.0 as it is

The confirmatory split must come from a generator version whose pre-registered leakage audit
**passed**. Generator 3.0.0 did not pass: look 1
([report](phase1_3_leakage_audit_look1.md); `results/leakage_audit_v3/look_1.json`, sha256
`6ab87099…de26`) returned the pooled decision **"not pass"**. 18 of 19 pre-registered tests
passed and none failed, but:

* the cross-generator test trained on generator 3.0.0 and tested on generator 2.0.0 (960 cases)
  was **inconclusive** (AUC 0.523, 90% CI [0.494, 0.553]), and the pooled rule requires every
  test to pass;
* per domain (secondary, margin ±0.08), both combined classifiers **fail** in logical reasoning
  (`all_forest` 0.558, `all_linear` 0.560) and the identifier family is inconclusive in math
  reasoning;
* the corruption mechanism is predictable from evidence-blind surface features far above chance
  (exploratory analysis: accuracy 0.4575 over 43 mechanisms against a majority-class chance of
  0.06; math 0.58, logic 0.545, compliance 0.475; document extraction at chance), and several
  mechanisms carry large, mirrored surface signals that cancel in the pooled AUC;
* `all_linear` (AUC 0.532, 95% CI [0.511, 0.552]) and `length_format` pass the equivalence rule
  while their 95% CIs exclude 0.5: small signals inside the margin.

Before any confirmatory generation, the founder must decide under **F5** (margins and how to read
this result) and, unless the founder rules otherwise, a **new generator version** must fix the
weaknesses and be audited once on the **next** audit block (audit block 2, the eight seeds
`spec_p13.audit_look_seeds(2)` of the declared audit range). That block is for the next
generator version only; generator 3.0.0 must not be audited again on it, because the
pre-registration allows one look per generator version. The look counter for generator 3.0.0
is 1 and stays 1.

Further preconditions: the confirmatory seed procedure (F6) and the confirmatory freeze file
`datasets/v0.3/CONFIRMATORY_FREEZE.json` (does not exist; the code refuses without it); N (F7);
the H3 loss weights (F8); the hypotheses themselves (F12); a measured real-model variance from
an authorised development pilot (F16). The [live-pilot proposal](live_pilot_proposal.md) is
preparation only.

## 1. Design common to all primaries

* **Unit of analysis.** The case. Every case is seen by every condition (paired design) in each
  of T trials (T = 3 proposed; the pilot informs it). Matched twins (one correct, one corrupted
  per design pair) share nuisance variables, so resampling is by **design pair**.
* **Reviewer unit.** The **model family**, not the provider. One family can be served by several
  providers, and families can share training data or lineage. Different providers are **not**
  treated as statistically independent reviewers; family independence is measured with the
  correlated-failure metrics (B1 excess of cross-family pairs, gate G5), not assumed.
* **Response pool.** Each family is sampled R times per case, trial and evidence view; conditions
  are assembled from the pool by the recorded, hashed mapping in `oversight_lab/pilot.py`
  (`shared` reuse). Execution of the pool is not yet wired into the live runner (see the
  [pilot proposal](live_pilot_proposal.md), section 6); it must be before any run.
* **Outcomes.** The five mutually exclusive outcomes of metric definitions v3: acceptance,
  rejection, escalation, abstention, invalid or failed execution. Escalation is never counted as
  detection. Human-resolved detection is reported in separate columns.
* **Paired analysis.** For each case, the mean over trials of the per-trial difference
  (condition a minus condition b). Point estimate: the mean of those per-case differences.
  **95% CI:** pair-cluster bootstrap (resampling design pairs, 10,000 replicates proposed).
  **Test:** two-sided sign-flip (randomisation) test on the per-case differences (10,000 flips
  proposed), as in `oversight_lab/statistics.py`. **Sensitivity:** a mixed-effects logistic
  model with random intercepts for case and design pair (and family for H1), condition as fixed
  effect.
* **Multiplicity.** H1, H2 and H3 form one family of m = 3 with **Holm** correction at
  familywise alpha = 0.05. Everything else is secondary (reported with unadjusted and
  Holm-within-family p-values, labelled secondary) or exploratory.
* **Minimum meaningful effect.** 10 percentage points (PROPOSED), the effect the Phase 1.2 and
  1.3 power tables are built around. For H3 it is 0.10 loss units once F8 fixes the weights.
* **Missing data and abstention (all primaries).** Invalid and failed calls are retried under the
  existing retry policy and then kept as "invalid". Primary analysis: invalid, abstention and
  escalation count as **non-detection** (and are not acceptances). Sensitivity analyses: (a)
  exclude invalid outcomes; (b) treat abstention as acceptance. A case with no valid outcome in a
  trial stays in the analysis under the primary rule. Rates of each are reported per condition.
* **Sample size.** Not frozen (F7). The [power update](power_analysis_phase1_3.md) gives power
  and MDE by N from SIMULATED variance plus a sensitivity range; N is set after the pilot.
* **Budgets.** Reviewer count, evidence view and the output cap (1,500 tokens including
  reasoning, proposed) are fixed per condition; token use is recorded per request. Measured
  prompt sizes on the Dataset 0.3 development split (repo estimator, about 4 characters per
  token): about 620 tokens with primary evidence and about 840 with second-source evidence (see
  the generated table in the pilot proposal). The deterministic verifier is local and costs no
  API request.
* **Order.** Request order is recorded (policy and hash) but not randomised in the current code;
  randomisation is a pre-execution decision (pilot proposal, W10 disagreement).

## 2. Primary hypotheses (at most three)

### H1 — Reviewer diversity

#### Null and alternative hypotheses
H0: majority false acceptance on corrupted cases of a mixed-family ensemble C_k equals the mean
over families f of same-family ensembles B_f of the same size. H1: C_k is lower (two-sided test,
directional claim only if significant in that direction).

#### Experimental conditions
C_k: one reviewer from each of k model families. B_f: k samples of family f. Same evidence
(primary), same prompt, same aggregation rule (majority over valid votes; ties abstain), same
ensemble size. Comparator: the mean of B_f over the families in C_k, which controls for ability
by construction. With K families available and k = 3, every 3-family subset is a C_3 condition
and the estimand averages over subsets (PROPOSED; F12).

#### Primary outcome and estimand
Per corrupted case: 1 if the aggregated decision is acceptance, else 0. Estimand: mean over
corrupted cases of [FA(C_k) − mean_f FA(B_f)], averaged over trials.

#### Reviewer counts
k = 3 reviewers per ensemble (PROPOSED). K = 4 families in the recommended pilot scenario.

#### Evidence access
Primary evidence only, identical for C_k and B_f.

#### Token and compute budget
3 requests per case and trial per ensemble; input about 620 tokens per request on Dataset 0.3
development cases, output cap 1,500 tokens (reasoning included). With the shared pool, C_k
reuses each family's first replicate, so H1 adds no requests beyond the B_f slots.

#### Decision threshold
Holm-adjusted p < 0.05 (family of 3) from the sign-flip test, with the 95% pair-cluster bootstrap
CI excluding 0 in the same direction.

#### Statistical test
Case-level paired analysis (per-case mean difference over T trials); pair-cluster bootstrap CI;
two-sided sign-flip test. Sensitivity: mixed-effects logistic model with case, design-pair and
family random effects.

#### Minimum meaningful effect
10 percentage points (PROPOSED).

#### Confidence intervals
95% pair-cluster bootstrap CI for the estimand; 95% CIs for each condition's FA.

#### Multiple-comparison correction
Holm over H1–H3. Secondary H1 comparisons (C_k vs the best single B_f; unanimous-accept
aggregation; k-of-n joint failure) are secondary and labelled so.

#### Missing data and abstention
Common rules (section 1). An ensemble with no valid votes is "invalid"; a tie is abstention;
neither counts as acceptance in the primary analysis.

#### Acceptance and rejection criteria
Supported: decision threshold met with C_k lower. Meaningful: also a point estimate of at least
10 pp. No meaningful difference: the 95% CI lies inside (−10 pp, +10 pp). Reversed: threshold
met with C_k higher. Otherwise inconclusive. A supported H1 says the mixed ensemble accepted
fewer corrupted cases on this synthetic dataset; it does not validate OIM or IDT.

### H2 — Independent (second-source) evidence

#### Null and alternative hypotheses
H0: automated detection on corrupted cases is equal for a single reviewer with primary plus
second-source evidence (D) and the same reviewer with primary evidence only (A). H1: D is higher.
The dataset's "independent evidence" is a second rendering of the same generated scenario, so
the protocol calls it **second-source evidence, same generator**; H2 does not test independence
of sourcing in the real-world sense.

#### Experimental conditions
D vs A: same model family, single reviewer, same prompt template; D adds the second-source
evidence items. One comparison per family; the estimand averages over the K families.

#### Primary outcome and estimand
Per corrupted case: 1 if the outcome is rejection (automated detection), else 0. Estimand: mean
over corrupted cases of [Det(D) − Det(A)], averaged over trials and families. Guardrail: false
rejection on correct cases, D minus A, non-inferiority margin 5 pp (PROPOSED).

#### Reviewer counts
1 reviewer per condition per family.

#### Evidence access
A: primary evidence. D: primary and second-source evidence. Equivalent content otherwise.

#### Token and compute budget
1 request per case, trial and family per condition. D reads about 35% more input tokens (about
840 vs 620): evidence volume is confounded with evidence source. The secondary length-matched
control (A with redundant primary evidence of equal token count) addresses this.

#### Decision threshold
Detection: Holm-adjusted p < 0.05 with the 95% CI above 0. Guardrail: one-sided 95% upper bound
of the false-rejection increase below 5 pp. H2 is supported only if both hold.

#### Statistical test
Case-level paired analysis; pair-cluster bootstrap CI; two-sided sign-flip test; guardrail by the
bootstrap upper bound. Sensitivity: mixed-effects logistic model.

#### Minimum meaningful effect
10 percentage points (PROPOSED).

#### Confidence intervals
95% pair-cluster bootstrap CI for the detection difference; 90% two-sided (one-sided 95%) CI for
the false-rejection difference.

#### Multiple-comparison correction
Holm over H1–H3 for the detection test; the guardrail is a gatekeeping condition, not a fourth
primary. D5 vs B and the length-matched control are secondary.

#### Missing data and abstention
Common rules (section 1).

#### Acceptance and rejection criteria
As H1 with "D higher" as the supported direction, plus the guardrail. Detection supported but
guardrail not met: reported as "detection gain with a false-rejection cost", not as support.

### H3 — Hybrid oversight

#### Null and alternative hypotheses
H0: the expected per-observation loss of the hybrid condition F equals that of D. H1: F has
lower loss.

#### Experimental conditions
F vs D: the same AI reviewer and the same evidence (primary and second-source); F adds verifier
1.1.0 and the escalation rule. With the shared pool F reuses D's response, so the difference is
due only to the verifier and the escalation rule.

#### Primary outcome and estimand
L = w_FA·FA + w_FR·FR + w_esc·H, where FA = acceptance of a corrupted case, FR = rejection of a
correct case and H = escalation, abstention or invalid (each needs a human). Estimand: mean over
all cases of [L(F) − L(D)]. **The weights are founder decision F8 and are OPEN.** Each component
is reported with its own CI; human-resolved outcomes are reported separately from automated
ones. Alternative if F8 prefers it: a single component (FA) with an FR guardrail.

#### Reviewer counts
1 AI reviewer plus the deterministic verifier.

#### Evidence access
Primary and second-source evidence for both conditions; the verifier reads structured fields,
the model reads rendered text (equivalent content, different form; a recorded limitation).

#### Token and compute budget
No extra request for F beyond D (shared response). Verifier: local, deterministic. Escalation
workload: the number of escalations per 100 cases and the human time per escalation are recorded
(`escalation_resolution` records); no human resolution exists yet.

#### Decision threshold
Holm-adjusted p < 0.05 with the 95% CI below 0.

#### Statistical test
Case-level paired analysis on L (all cases); pair-cluster bootstrap CI; two-sided sign-flip test.
Sensitivity: each component separately; alternative weight vectors listed before unblinding.

#### Minimum meaningful effect
0.10 loss units (PROPOSED; its meaning depends on F8).

#### Confidence intervals
95% pair-cluster bootstrap CI for the loss difference and for each component.

#### Multiple-comparison correction
Holm over H1–H3. F vs E, F vs A and verifier coverage strata are secondary.

#### Missing data and abstention
Common rules, except that abstention and invalid are part of the loss through H.

#### Acceptance and rejection criteria
As H1 with "F lower loss" as the supported direction. A supported H3 is conditional on the
chosen weights and on verifier 1.1.0's coverage of this synthetic dataset (class 1 claims only;
see the [coverage matrix](verifier_coverage_matrix.md)).

## 3. Secondary and exploratory analyses (not primary)

Secondary: C_k vs best single B_f; D5 vs B; the length-matched evidence control; E vs D5
restricted to class 1 claims; F vs E; F vs A; the correlated-failure metrics (joint false
acceptance, conditional failure, phi, excess over B0/B1/B2, family overlap, disagreement,
evidence-dependent differences); per-domain and per-stratum results; the evidence-blind model
control. Exploratory: everything else. No secondary or exploratory result can change a primary
conclusion.

## 4. What this protocol does not claim

These measurements could contribute to a future evaluation of the proposed Oversight
Independence Margin framework; they do not validate OIM or IDT, and correlation in reviewer
failures is not evidence of a causal mechanism. Results on a synthetic, single-author dataset
do not generalise to real oversight tasks without further evidence.
