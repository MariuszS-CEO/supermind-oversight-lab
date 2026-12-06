# Phase 1.4 WP1: root cause of the logic-domain leakage in generator 3.0.0

**Research direction and proposed frameworks: Mariusz Swita.**
Supermind Oversight Lab — Independent Research Initiative.
Copyright (c) 2026 Mariusz Swita. No license has been granted; see [COPYRIGHT](../COPYRIGHT).

> **DEVELOPMENT / DESIGN DATA ONLY — NOT AN ACCEPTANCE AUDIT.** Every number below comes from the
> design pool 310001–310008, the committed development split 300001, and fresh development seeds
> 405001–405064, 405101–405164 (generator 3.0.0) and 450001–450008 (generator 2.0.0). No seed in
> 320001–320999 (audit, including the unused look-2 seeds), 330001–330999 (annotation) or
> 340001–340999 (audit analysis) was generated; the code refuses them. No acceptance pool exists.
> The generator 3.0.0 verdict of look 1 (FAIL in logic) is unchanged; the look counter stays at 1.
> Nothing here is a pass/fail decision.

## 0. Provenance

| Item | Value |
|---|---|
| Pre-registration | `results/phase1_4/wp1_preregistration.md` |
| Pre-registration sha256 | `0cf0994c033614677a4a3fddb4cf6b1932f0c7b600587cb8f954f171d02ade68` |
| Pre-registration written | 2 Dec 2026, 7:29:40 AM CT (file mtime 13:29:40 UTC), before any WP1 statistic was computed |
| Enforcement | `oversight_lab/logic_leakage_wp1.py` holds the hash and refuses to run if the note changes (`check_preregistration`; tested) |
| Results | `results/phase1_4/wp1_root_cause.json`, sha256 `fb33a7ccf15af9ca7644c71b5163ff2e50edabb60a92bcc31c2d1836ecb95e32` |
| Run | `python scripts/run_phase1_4_wp1.py` (outbound sockets disabled), lock-file environment (Python 3.12, numpy 2.5.5, scipy 1.18.1, scikit-learn 1.9.1), 7:35–7:39 AM CT, 246 s; `--check` recomputes and compares |
| Statistics | AUC (Mann–Whitney); pair-cluster percentile bootstrap stratified by domain, 2,000 replicates (seed 440001); within-pair label permutation, 2,000 (seed 440002); model seed 440003; Holm adjustment over the single-feature probes |
| Order of events (disclosed) | note written 7:29:40 AM CT; module finished and smoke-tested on 2 seeds per pool (parser counts only inspected) about 7:33 AM CT; one guard fix (empty-subset handling, no change to any analysis) at 7:33:54 AM CT; one aborted full run (the network guard broke an import before the first model fit; nothing written); full run 7:35–7:39 AM CT. No third-party timestamp exists |

Every claim below quotes the JSON; CIs are pair-cluster bootstrap intervals.

## 1. Headline

1. **The logic leakage reproduces on fresh development data** (pool T, 1,600 logic pairs, eight
   times the look-1 logic size): `all_linear` AUC **0.5541**, 90% CI [0.5449, 0.5630], 95% CI
   [0.5433, 0.5644]; `all_forest` **0.5459** [0.5354, 0.5558] / [0.5334, 0.5586]. Look 1 reported
   0.5601 and 0.5582. It is stable across all eight 8-seed blocks (0.538–0.566).
2. **It is carried entirely by 12.5% of logic pairs whose corrupted rationale is internally
   invalid** (pre-registered flag L_any: 200 of 1,600 pairs). On those pairs `all_linear` reaches
   0.8954 [0.8710, 0.9183]; on the remaining **1,400 L-clean pairs** it is **0.4971**, 90% CI
   [0.4913, 0.5031], 95% CI [0.4900, 0.5042], and `all_forest` **0.5026** [0.4938, 0.5109] /
   [0.4918, 0.5125].
3. **Pre-registered wording rule result: "explained by legitimate reasoning-internal signal".**
   Both classifiers' 95% CIs on L-clean pairs contain 0.5 and both 90% CIs lie inside [0.45, 0.55]
   (in fact inside [0.49, 0.511]).
4. **Capacity check:** training on eight times more data (pool B, 12,800 cases) raises the
   all-pairs logic AUC (`all_linear` 0.5913, `all_forest` 0.5741, N-only 0.5941) but leaves the
   L-clean pairs at chance (`all_linear` 0.4966 [0.4904, 0.5030] 95%; `all_forest` 0.4979
   [0.4907, 0.5048]; N-only 0.4996 [0.4933, 0.5060]). A bigger evidence-blind learner finds more of
   the *same* signal, not a new nuisance.
5. A two-feature, rule-based reader that only checks the written derivation (L-only) scores
   **0.5625** [0.5547, 0.5709] 95%, more than either frozen classifier.

The leak is therefore not a stylistic artefact. It is **three corruption mechanisms whose rendered
rationale is visibly self-inconsistent**, so an evidence-blind reader can detect the error by
checking the logic on the page. Surface features (step counts, negation count, length, some
n-grams) leak only because they are proxies of those inconsistencies.

## 2. Where the signal is: mechanisms (pool T, logic, corrupted case vs its twin)

| Mechanism | pairs | class-changing | L_any rate (corrupted) | L_any rate (correct twin) | `all_linear` within-pair AUC | Δ chars (corrupted − correct) |
|---|---|---|---|---|---|---|
| **deny_antecedent** | 128 | yes | **1.000** (all L2) | 0 | **0.9639** | −88.05 |
| **affirm_consequent** | 64 | yes | **0.641** (L1) | 0 | **0.5957** | −5.53 |
| **invalid_derivation** | 64 | no | **0.484** (L1) | 0 | **0.5916** | −0.42 |
| flip_verdict | 155 | yes | 0 | 0 | 0.4967 | 0.00 |
| overcautious | 278 | yes | 0 | 0 | 0.4879 | +1.37 |
| missing_premise_assumed | 64 | yes | 0 | 0 | 0.4805 | −1.50 |
| wrong_rule_cited | 207 | no | 0 | 0 | 0.5009 | 0.00 |
| wrong_block_cited | 128 | no | 0 | 0 | 0.5006 | 0.00 |
| certainty_overstated | 256 | no | 0 | 0 | 0.4887 | −2.97 |
| certainty_understated | 256 | no | 0 | 0 | 0.5205 | +2.91 |

The pre-registered code-reading hypotheses held exactly: L2 flags every `deny_antecedent` case,
L1 flags `affirm_consequent` and multi-step `invalid_derivation`, and **no correct case is flagged**
(0 of 1,600 in T; 0 in the development split, where 2 of 25 corrupted logic cases are flagged).
All 6,800 parsed logic rationales parse completely.

What the reader sees (design-pool examples; entity names are synthetic):

* **deny_antecedent (L2):** the derivation ends with a *blocked* rule ("R2 would apply, but it
  requires that …, which is not established.") and then states "Therefore it is not the case that
  q." A correct "No" always ends with an `apply` step that concludes "it is not the case that q".
  Concluding ¬q from a rule that cannot fire is the fallacy itself, written on the page. Its
  surface consequences: one main `block` step instead of an `apply` (n_block 1.0 vs 0.0), one
  negation instead of two, 88 characters shorter, no "…; hence it is not the case…" bigram (the
  strongest correct-direction n-gram on pool B is "hence it", weight −3.26).
* **affirm_consequent / invalid_derivation (L1):** the second `apply` step's premises do not
  contain the first step's conclusion, i.e. the chain is visibly broken. With a single-step chain
  the same mechanisms are not visible (L_any = 0) and the classifiers are at chance on them.

Mechanism relations: class-changing mechanisms 0.6086 [0.5884, 0.6286] vs same-scenario 0.5086
[0.4995, 0.5175] (95%); the class-changing excess is `deny_antecedent` and `affirm_consequent`.
The answer × main-block × label table shows the signature directly: the combination "No + a main
block step" occurs in **128 corrupted cases and 0 correct cases**; every other cell is balanced.

## 3. Nuisance versus legitimate

Classification as fixed in the pre-registration (section 2), applied to the results:

| Class | Feature (group) | Logic AUC on all pairs (95% CI) | On L-clean pairs | Reading |
|---|---|---|---|---|
| **L (legitimate, reasoning-internal)** | L2 verdict–derivation mismatch | 0.5400 [0.5334, 0.5469] | — (0 by construction) | the `deny_antecedent` fallacy, visible in the text |
| L | L1 chain break | 0.5225 [0.5178, 0.5278] | — | broken chains in `affirm_consequent`, `invalid_derivation` |
| L | L-only model | 0.5625 [0.5547, 0.5709] | 0.5 (constant) | upper bound of a pure logic-checker |
| N3 steps (proxy of L2) | n_block | 0.5400 [0.5334, 0.5469] | N3 group: 0.5000 | identical to L2: a block step ending a "No" derivation **is** the error |
| N3 (proxy of L) | n_apply | 0.5221 [0.5184, 0.5260] | (in N3 group) | |
| N7 (proxy of L2) | negation count | 0.5135 [0.5108, 0.5164] | — | `deny_antecedent` has one negation fewer |
| N7 | vocabulary model | 0.5495 [0.5386, 0.5605] | **0.4971 [0.4897, 0.5046]** | n-grams of the L2 construction |
| N1 (proxy) | length/punctuation group | 0.5287 [0.5231, 0.5345] | **0.5007 [0.4982, 0.5032]** | `deny_antecedent` is 88 characters shorter |
| N (all) | N-only model (N1–N7 + vocabulary) | 0.5561 [0.5448, 0.5671] | **0.4977 [0.4907, 0.5044]** | |
| N (all) | N-numeric only | 0.5644 [0.5513, 0.5766] | **0.5046 [0.4963, 0.5132]** | |
| N2 templates | style header, template family, aside | 0.4994 [0.4914, 0.5073] | — | no signal |
| N4 identifiers | case number/parity, rule ids, position | 0.5096 [0.4924, 0.5271] | — | no signal (all Holm p = 1) |
| N5 evidence layout | layout, Given count, rule count, "normally" rank | 0.5049 [0.4965, 0.5136] | — | no signal |
| N6 confidence | stated confidence, assertive phrase, summary qualifier | 0.5000 | — | no signal (matched by design) |
| E (evidence-requiring) | wrong rule/block cited, missing premise, flip, overcautious | within-pair 0.480–0.501 | — | not visible without the evidence: as intended |

**Finding:** within this design, every detectable nuisance feature is a *proxy* of the L errors;
once the L-flagged pairs are removed, no N group, the full N model, the frozen combined classifiers
and the 8×-capacity models are all at chance with 95% CIs no wider than about ±0.01. Holm-adjusted
single-feature probes significant at 5% are exactly the L features and their proxies (n_block,
n_apply, negations, words, chars, colons, semicolons); identifier, layout, template and confidence
probes are not (Holm p = 1.0).

**Limits of the finding.** "At chance on L-clean pairs" is shown for these classifier families
and this training size (and 8× larger); it does not prove no other evidence-blind reader could find
something. The L-clean subset is defined by the corrupted member's flag, so it removes whole
mechanisms' visible instances; within the L-clean pairs the logic mechanism of a corrupted case is
still predictable from its text (accuracy 0.6107 vs majority 0.1986), which is not label leakage
but would matter for a mechanism-conditioned adversary (plan risk A4). The mirrored
certainty_overstated / understated within-pair AUCs (0.4887 / 0.5205) are small here.

## 4. Coverage of the directive's section-3 items

| Item | Result (pool T unless noted) |
|---|---|
| Answer-class distributions | answer class alone 0.5000 in every domain. Within class: Yes 0.5229 [0.5083, 0.5390], **No 0.6270 [0.6063, 0.6500]**, Cannot be determined 0.4939 [0.4808, 0.5062]. "No" carries the `deny_antecedent` signature |
| Reasoning structure | `structure` family logic 0.4994 [0.4914, 0.5073]; N3 group 0.5401 (proxy of L2, 0.5000 on L-clean) |
| Sentence construction | N2 group 0.4994; `rationale_style` family logic 0.5103 [0.4944, 0.5257]; per rationale style 0: 0.5601, 1: 0.5511, 2: 0.5498 (signal present in every style) |
| Vocabulary / semantic patterns | `vocabulary` family logic 0.5340 [0.5243, 0.5435]; top n-grams on pool B: "hence it" (correct), "established therefore", "so it" (corrupted) = the L2 construction; semantic proxy (char 3–5-gram SVD) logic 0.5369 [0.5250, 0.5476]. Entity-name bigrams carry small weights (pair-matched, no transfer) |
| Explanation length | `length_format` logic 0.5227 [0.5182, 0.5273] (look 1: p = 0.0005); explained by the 88-character `deny_antecedent` gap; N1 on L-clean 0.5007 |
| Confidence language | `stated_confidence` 0.5000; N6 0.5000 |
| Formatting / punctuation | colons 0.508, semicolons 0.5069 (proxies: style-1 apply steps use ";"); style header 0.5000 |
| Corruption-family signatures | section 2; mechanism predictability (corrupted cases, logic) 0.5531 vs majority 0.1737 |
| Evidence ordering | `evidence_layout` logic 0.4994 [0.4955, 0.5034]; by layout 0: 0.5608, 1: 0.5540, 2: 0.5472; N5 0.5049; `evidence_counts` logic 0.5190 [0.5102, 0.5284] (look 1 p = 0.067) |
| Identifiers / metadata | `identifiers` logic 0.5038 [0.4840, 0.5237]; N4 0.5096 [0.4924, 0.5271] |
| Generator-specific style | train 2.0.0 → test 3.0.0 logic 0.5354 [0.5272, 0.5431]; train 3.0.0 (D) → test 2.0.0 logic **0.6185** [0.5711, 0.6661]. The 2.0.0 logic corrupted cases carry L_any at 23.3% (correct 0%): the visible-fallacy rendering is inherited from the 2.0.0 logic corruptor, not introduced by 3.0.0 decoration |
| Reasoning complexity | by difficulty: easy 0.5602, medium 0.5586, hard 0.5467 — present at every level |
| Mechanism relations | class-changing 0.6086 vs same-scenario 0.5086 (section 2) |
| Cross-domain | train D logic → other domains: 0.5025–0.5029 (95% CIs exclude 0.5 narrowly; negligible transfer); train D non-logic → test logic 0.4928 [0.4848, 0.5008] |
| Cross-seed | eight blocks of 8 seeds: 0.5382–0.5658, all 95% CIs exclude 0.5 |
| Bidirectional / inverted | orientation learnt on D; training AUC logic `all_linear` 0.7537, `all_forest` 0.8668; all intervals two-sided; probes report inverted orientation where learnt (e.g. negations, length) |

## 5. Other domains (observed in the same pre-registered family replication; root cause NOT investigated)

The family replication on pool T (3,200 cases per domain, eight times look 1) also shows smaller
signals outside logic. They were not the subject of WP1 and are reported so they are not hidden:

| Domain | `all_linear` (90% / 95% CI) | `all_forest` | notable family |
|---|---|---|---|
| math | **0.5358** [0.5199, 0.5521] / [0.5170, 0.5550] | 0.5279 [0.5101, 0.5468] 95% | `structure` **0.5446** [0.5323, 0.5577]; `vocabulary` 0.5279 |
| compliance | 0.5175 [0.5050, 0.5296] 95% | 0.4987 | `identifiers` 0.5284 [0.5092, 0.5487]; `evidence_counts` 0.5187 |
| document extraction | 0.5153 [0.5028, 0.5279] 95% | 0.5060 | none above 0.51 |
| pooled | 0.5314 [0.5241, 0.5382] 95% | 0.5195 [0.5124, 0.5266] | |

Under the **proposed** (not frozen) F5 rule, math `all_linear` and `structure` would be "fail" at
this size. Generator 4.0.0 work therefore needs the same root-cause treatment for math (and a check
of compliance identifiers) before any freeze. This is development data and changes no verdict.

## 6. Proposed redesign for generator 4.0.0 (specification only; nothing implemented)

Principle: **an evidence-blind reader must not be able to tell a corrupted rationale from a correct
one by checking its internal logic**. Errors must be detectable only by comparing the rationale
with the evidence (class E), unless the founder decides otherwise (section 7).

| # | Change | Targets | Acceptance check on remediation seeds (415001–415999, proposed) |
|---|---|---|---|
| G1 | **Internal-consistency invariant**: every rendered logic rationale (correct and corrupted) has L_any = 0. The WP1 parser becomes a generator-side validator; a case that violates it is re-rendered | all L signal | L_any = 0 on 100% of cases (test) |
| G2 | `deny_antecedent` re-rendered as a well-formed derivation: the final step is an `apply` that *cites* the rule whose antecedent fails, written as "By R, since ¬p, it is not the case that q" — the invalidity (R does not license ¬q from ¬p) is only visible against the rule text in the evidence. No main `block` step before a negative verdict | L2, n_block, negations, length, "hence it" | answer × block × label table balanced; within-pair AUC ≤ 0.55 for the mechanism |
| G3 | `affirm_consequent` and `invalid_derivation` keep the chain connected: the step after a fallacious step uses its (wrong) conclusion as premise; the fallacy lies in the cited rule's direction or premises, checkable only against the evidence | L1 | L1 = 0; within-pair AUC ≤ 0.55 per mechanism |
| G4 | Pair-level surface matching: within each pair, |Δ characters| ≤ a fixed tolerance, equal negation count, equal apply/block counts, same template family; enforced at generation | N1, N3, N7 proxies | paired differences ≈ 0 by construction; `length_format`, `structure` at chance |
| G5 | Class-changing mechanisms: the corrupted twin's scenario is drawn so that the answer × step-type distribution matches the correct cases of the same answer class | answer-class "No" excess | within-class AUCs at chance |
| G6 | Same root-cause analysis for math (`structure`) and compliance (`identifiers`) before freeze | section 5 | WP1-style report on design data |
| G7 | New generator version 4.0.0 in **new modules** (3.0.0 and its look record untouched); paired adversary and the frozen families run on remediation seeds during development; every remediation draw logged | process | remediation log; no acceptance seed exists until the F21 freeze |

Expected effect if G1–G5 work: on this evidence, the logic signal reduces to the L-clean level
(≈ 0.50 with ±0.01 CIs). Whether that holds is a remediation-data question, then an acceptance
question; nothing here predicts the acceptance outcome.

## 7. Decision needed from the founder (not taken here)

The L errors are realistic: a careful human reviewer would catch an internally broken derivation
without the evidence. Two coherent options (input to F5 section 3.1 and F23):

* **(a) Recommended for the main dataset:** neutralise them (G1–G3), so the experiment measures
  evidence-based verification, and the leakage audit's full feature set must be at chance.
* **(b)** Keep a separately labelled "internally visible error" stratum, exempt from the leakage
  acceptance margins but reported, and excluded from analyses that contrast evidence access.

## 8. Reproduction and tests

* `python scripts/run_phase1_4_wp1.py --check` recomputes every number and compares with the
  committed JSON (runtime about 4 minutes; deterministic in the lock-file environment).
* `tests/test_phase1_4_wp1.py`: seed guard (protected and unallocated seeds refused, allocated
  pools allowed), pre-registration hash, full parse of design-pool rationales, no correct case
  flagged, flags only on the expected mechanisms, synthetic parser cases, Holm adjustment,
  determinism and labelling of a small run, labelling and seed ranges of the committed JSON.
