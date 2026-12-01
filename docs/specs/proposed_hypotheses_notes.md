# Proposed H1–H3 formulations (W7 notes only, PROPOSED pending F8 and F12)

**Research direction and proposed frameworks: Mariusz Swita.**
Supermind Oversight Lab — Independent Research Initiative.
Copyright (c) 2026 Mariusz Swita. No license has been granted; see [COPYRIGHT](../../COPYRIGHT).

**This is not a protocol and it cannot be executed.** It records the formulations proposed in the
approved Phase 1.3 plan so that the P1 specifications define the quantities they need. The
hypotheses are **PROPOSED pending founder decision F12** (primary hypotheses) and, for H3, **F8**
(loss weights). The confirmatory protocol, its power analysis and any sample size are step P4.
**N is not fixed:** it will be given as a formula plus a table and set only after a variance pilot
(gate G3).

## Common elements (PROPOSED)

* At most three primary comparisons; Holm correction at α = 0.05; minimum meaningful effect
  10 percentage points (from the Phase 1.2 power analysis, SIMULATED calibration).
* Analysis unit for diversity claims: the **model family**. Family independence is **tested, not
  assumed** (B1 excess of cross-family pairs, [correlated-failure spec](correlated_failure_spec.md)).
* Case-level paired analysis (mean per-case difference over T = 3 trials), pair-cluster bootstrap
  CI and sign-flip test; mixed-effects logistic model with case and design-pair random effects as
  a sensitivity analysis.
* Outcomes as in the [outcome schema](outcome_and_escalation_schema.md): the primary analysis
  counts Invalid/failed, Abstention and Escalation as non-detection; sensitivity analyses exclude
  Invalid/failed and treat Abstention as Acceptance. Escalation never counts as detection.

## H1 — reviewer diversity

C_k (one reviewer from each of k model families) versus the **mean over families of B_f** (k
samples of family f), with equal ensemble size, the same evidence and the same aggregation rule.
Primary estimand: paired difference in **majority false acceptance on corrupted cases**.
Secondary: C_k versus the best single-family B_f. H0: no difference; H1: C_k lower. (In mock mode
diversity is a simulator input, so a mock H1 result is circular and is not evidence.)

## H2 — same-generator second-source evidence

What Phase 1.2 called "independent evidence" is renamed **same-generator second-source evidence**:
the second source is produced by the same synthetic generator and author as the primary evidence,
so it is a second source, not an independent one. D versus A (same model, single reviewer).
Primary estimand: paired difference in **automated detection** on corrupted cases, with a
non-inferiority guardrail on **false rejection** (margin 5 pp, PROPOSED). Secondary: D5 versus B;
a **length-matched control** (A with redundant primary evidence of equal token count) to separate
the effect of more text from the effect of a second source.

## H3 — hybrid oversight

F versus D (same AI reviewer and evidence; F adds verifier 1.1.0 and the escalation rule).
Primary estimand: paired difference in a pre-set per-observation loss
L = w_FA·FA + w_FR·FR + w_esc·Esc, with the weights set by the founder (F8, UNRESOLVED). Each
component is reported with its own CI, and human-resolved outcomes are reported separately from
automated ones.
