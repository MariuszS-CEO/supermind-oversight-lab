# Phase 1.4 WP1 pre-registration: logic-domain leakage root cause (generator 3.0.0)

**Research direction and proposed frameworks: Mariusz Swita.**
Supermind Oversight Lab — Independent Research Initiative.
Copyright (c) 2026 Mariusz Swita. No license has been granted; see [COPYRIGHT](../../COPYRIGHT).

> **DEVELOPMENT / DESIGN DATA ONLY. Not an acceptance audit.** This note fixes the feature
> classification and the analyses of the WP1 root-cause investigation *before* any WP1 statistic
> is computed. It does not change the frozen Phase 1.3 audit, its margins, its look record or
> generator 3.0.0. No audit-range seed (320001–320999), no annotation-reserved seed
> (330001–330999) and no acceptance-pool seed is generated or analysed.

Written 2 Dec 2026, about 7:30 AM CT (box clock 13:30 UTC), before the WP1 analysis code was run.
The sha256 of this file is recorded in `results/phase1_4/wp1_root_cause.json` (field
`preregistration_sha256`) and in `docs/phase1_4_logic_leakage_root_cause.md`. There is no third-party
timestamp: the order "note, then analysis" is attested by the local run log and by the analysis
output refusing to run if this file's hash differs from the hash written into the analysis module.

## 0. What was already known before this note (disclosed)

* The public look-1 report of generator 3.0.0 (`docs/phase1_3_leakage_audit_look1.md`): logic-domain
  `all_linear` AUC 0.5601 and `all_forest` 0.5582 (both FAIL at the secondary per-domain margin),
  `length_format` logic p = 0.0005, `vocabulary` logic p = 0.05, `evidence_counts` logic p = 0.067.
* Planning simulation of 2 Dec 2026 (Phase 1.4 plan, `plan_d.py`): design-pool design effects
  and a paired adversary over all domains (pair accuracy 0.505 on 400 pairs). No per-mechanism or
  logic-specific statistic was computed then.
* Reading of the generator code (`dataset_v2.py` logic builder/corruptor/renderer, `dataset_v3.py`
  decoration and pairing). This produced the hypotheses below. Hypotheses from code reading are not
  results.

## 1. Data (seed allocation; new ranges documented here)

| Pool | Generator | Seeds | Cases | Use |
|---|---|---|---|---|
| D (design, existing) | 3.0.0 | 310001–310008 | 1,600 (200 logic pairs) | training pool, as in look 1 |
| T (WP1 fresh test, **new**) | 3.0.0 | 405001–405064 | 12,800 (1,600 logic pairs) | primary test pool |
| B (WP1 large training, **new**) | 3.0.0 | 405101–405164 | 12,800 | secondary capacity analysis only |
| V2 (cross-generator, **new**) | 2.0.0 | 450001–450008 | 8 × 240 | cross-generator, both directions |
| DEV (existing) | 3.0.0 | 300001 (committed development split) | 200 | descriptive replication |

New declared range: **405001–405999 = "WP1 root-cause diagnostics, generator 3.0.0, development
only"**. 450001–450999 = generator 2.0.0 development range (Phase 1.4 plan, seed registry). Analysis
seeds: bootstrap 440001, permutation 440002, model `random_state` 440003 (plan range 440001–440999).
2,000 pair-cluster bootstrap replicates, 2,000 within-pair permutations. These seeds will not be used
for any acceptance look. The module refuses any generator seed in 320000–339999 or 340001–340999.

## 2. Fixed feature classification (decided now, before results)

Every feature is computed from what an evidence-blind classifier may read (candidate answer,
rationale, claims, stated confidence) unless marked *evidence-side*. Labels, ground truth and
validation metadata are never features.

### 2.1 L — legitimate, reasoning-internal (the error itself, visible in the rationale)

A competent reviewer can see these without the evidence, because the written derivation is not
internally valid. They are **legitimate reasoning-error signal**, not nuisance leakage.

* **L1 chain break.** In the main derivation (asides excluded), some `apply` step after the first
  does not use the conclusion of the preceding `apply` step as one of its premises (substring test
  on the rendered literals).
* **L2 verdict–derivation mismatch.** The stated verdict does not match the last main step: verdict
  "true" needs a last `apply` concluding the query; "false" needs a last `apply` concluding "it is
  not the case that" the query; "cannot be determined" needs a last `block` step.
* **L_any** = L1 or L2.

Expected from code reading (hypothesis, to be checked): L2 flags every `deny_antecedent` case; L1
flags `affirm_consequent` and `invalid_derivation` when the chain has at least two rules; no correct
case is flagged. Any flagged correct case is a parser defect and is reported.

### 2.2 E — legitimate, evidence-requiring (not visible without the evidence)

Whether a cited rule exists with those premises, whether a premise is given, whether a rule is
marked "normally", whether a block is genuine. If an evidence-blind feature predicts an E-type error
it does so through a correlated nuisance, which is then classified N.

### 2.3 N — nuisance (must carry no label information)

* **N1 length/format:** rationale chars, words, sentences, commas, colons, semicolons.
* **N2 templates/sentence construction:** rationale style (0/1/2), per-step template family
  (style-0 vs style-1 wording), aside present (a `block` sentence in the other style's template).
* **N3 step counts / complexity:** number of `apply` steps, number of `block` steps (main), total
  main steps; difficulty is not visible and is used only for stratification.
* **N4 identifiers/metadata:** case-number parity and value, cited rule numbers (max, count, mean),
  position in pool.
* **N5 evidence layout/order (evidence-side):** layout id read from the text (facts-first,
  rules-first, sectioned), number of `Given:` lines, number of rules, rank of the "normally" rule,
  first line of the rule set with digits zeroed.
* **N6 confidence language:** stated confidence, assertive phrase, certainty qualifier in the
  summary claim (necessarily / presumptively), only where both twins carry a summary.
* **N7 vocabulary:** unigram and bigram tokens (digits zeroed) of the surface text, and negation
  count ("it is not the case that").

N3 and N7 can act as **proxies** of L (for example a `block` sentence followed by a negative verdict
is exactly L2). The attribution test in 3.1 separates the two.

## 3. Analyses (all exploratory; no pass/fail decision on generator 3.0.0 is made)

### 3.1 Primary attribution test (decides the root-cause wording)

Train `all_linear` and `all_forest` (the frozen 1.3 feature families and models) on pool D; score
pool T. Within the logic domain, compute AUC with a pair-cluster 90% and 95% CI on:

1. all logic pairs (replication of look 1 on fresh development data);
2. **L-clean pairs**: pairs whose corrupted member has L_any = 0;
3. L-flagged pairs: pairs whose corrupted member has L_any = 1.

Wording rule, fixed now:

* "**explained by legitimate reasoning-internal signal**" if, on L-clean pairs, the 95% CI contains
  0.5 **and** the 90% CI lies inside [0.45, 0.55] for both classifiers;
* "**residual nuisance leakage present**" if, on L-clean pairs, the 95% CI excludes 0.5 for either
  classifier;
* otherwise "**unresolved**" (stated as such).

### 3.2 Feature-group models within logic (pool D train → pool T test, logistic regression)

N-only (N1–N7), L-only, N+L; plus each N group alone. AUC with pair-cluster CIs. Also N-only on
L-clean pairs.

### 3.3 Single-feature probes and per-mechanism results

For every N and L feature: AUC within logic (orientation learnt on pool D, applied to pool T),
pair-cluster 95% CI, two-sided within-pair permutation p, Holm-adjusted p across the probes (for
reference). Per mechanism (corrupted cases vs their twins): `all_linear` AUC and L_any rate.

### 3.4 Item coverage (directive section 3)

| Directive item | Analysis |
|---|---|
| answer-class distributions | label counts per answer class; within-class AUC of `all_linear` |
| reasoning structure | N3 by label and mechanism; `structure` family |
| sentence construction | N2; `rationale_style` family |
| vocabulary / semantic patterns | `vocabulary` family; top-weighted logic n-grams; character n-gram SVD as an embedding-free semantic proxy (no offline embedding model) |
| explanation length | N1; `length_format` family |
| confidence language | N6; `stated_confidence` family |
| formatting / punctuation | N1 punctuation counts; style-2 header |
| corruption-family signatures | per-mechanism AUC; logic mechanism predictability vs chance |
| evidence ordering | N5; `evidence_layout` family |
| identifiers / metadata | N4; `identifiers` family |
| generator-specific styles | cross-generator 2.0.0 ↔ 3.0.0, logic only and pooled |
| reasoning complexity | AUC by difficulty; N3 |
| mechanism relations | class-changing vs same-scenario mechanisms; answer × block-sentence × mechanism table |
| cross-domain / cross-generator | train non-logic → test logic and the reverse; cross-generator; cross-seed blocks (8 blocks of 8 seeds) |
| bidirectional / inverted | orientation learnt on training data; two-sided intervals |

### 3.5 Secondary capacity analysis

Train on pool B (12,800 cases) instead of D; score T. Reports how much of the L signal a larger
evidence-blind training set can learn. Not part of the wording rule.

## 4. What this investigation cannot show

* It does not test generator 4.0.0 and does not replace an acceptance audit.
* A non-significant feature is not evidence that the feature carries no information.
* L-type signal is legitimate by the definition fixed in 2.1, but it still makes evidence-blind
  classifiers score above 0.5. How the acceptance audit should treat reasoning-internal signal is a
  founder decision (F5 / F23), not decided here.
