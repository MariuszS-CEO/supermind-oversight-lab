# Leakage audit of generator 3.0.0, look 1 (Phase 1.3 step P3)

**Research direction and proposed frameworks: Mariusz Swita.**
Supermind Oversight Lab — Independent Research Initiative.
Copyright (c) 2026 Mariusz Swita. No license has been granted; see [COPYRIGHT](../COPYRIGHT).

> **SIMULATED data, synthetic cases.** This audit asks whether evidence-blind statistical classifiers can tell correct from corrupted candidates in *synthetic* Dataset 0.3 cases. It says nothing about real AI models, real reviewers or real-world oversight, and it does not validate any hypothesis. The margins are **PROPOSED** working margins (founder decision **F5 still open**).

**Pooled decision: NOT PASS.** 18 of 19 tests in the pass rule passed, 0 failed and 1 was inconclusive: `generator_specific/train_v3_test_v2`. Under the pre-registered rule the audit passes only if every test passes, so the result is *not pass*. An inconclusive result is **not a pass** and is **not a demonstrated leak**: the interval is too wide to decide either way. The remedy (a new generator version and the next audit block, or a founder decision under F5) is not taken here; the generator and the margins were not changed after this look.

Source of every number below: [`results/leakage_audit_v3/look_1.json`](../results/leakage_audit_v3/look_1.json) (sha256 `6ab8709904b2fcfa1892d01ccaa1812ea8922b61f783d925fc88425ec250de26`, also recorded in the ledger [`looks.json`](../results/leakage_audit_v3/looks.json)). Nothing in this report was recomputed on audit-seed data.

## 1. The look

| Item | Value |
|---|---|
| Look number | **1** (one look per generator version; look counter after this look: 1) |
| Confirmation phrase | `I confirm audit look 1 of generator 3.0.0 on seeds 320001-320008` |
| Audit seeds (test pool) | 320001–320008 (8 × 200 = 1600 cases, 800 corrupted) |
| Design seeds (training pool) | 310001–310008 (8 × 200 = 1600 cases) |
| Generator | generator 3.0.0, development composition (`dataset_v3.generate_cases_v3`, 200 cases per seed) |
| Analysis seeds | bootstrap 340001, permutation 340002, model `random_state` 340003 (assigned in P1) |
| Replicates | 2000 pair-cluster bootstrap replicates; 2000 within-pair permutations; 200 permutations for the grouped-CV null |
| Generator commit | `f919ee9cc5f5a18e7edf390ccd897fd18be7f672` (P2, branch `phase-1.3`) |
| Specification freeze | P1 freeze commit `d9918a1` (margins, seeds, analyses) precedes P2 `f919ee9`, which precedes this look (git order on `phase-1.3`: d9918a1 → f919ee9 → this P3 delta) |
| Started / completed | 2026-12-01 7:02:38 PM CT / 7:23:56 PM CT (ledger: 2026-12-02T01:02:38Z / 01:23:56Z) |
| Network | none (sockets disabled in `scripts/run_leakage_audit_look.py`) |
| Embeddings | omitted: no sentence-embedding model can be installed and run fully offline here |

Pool hashes (sha256 of the pool serialised as dataset JSONL, generation order). **The pool case files are not committed**; only these hashes are recorded.

| Pool | Seed | n | sha256 |
|---|---|---|---|
| design | 310001 | 200 | `ed7055f60a9084e627be2b16baa912125f29a37df9c23be73bc3b7b95dcb689e` |
| design | 310002 | 200 | `e57972f2c3aa032643f2a233a2d50b04171ce9be289c2d3077a5f5e4cfb2e9a8` |
| design | 310003 | 200 | `22c3bf0e7a117817c325469b8fad1af939fb966bb2124fa08509a2afe9220fb6` |
| design | 310004 | 200 | `468296d7eddb5cdf3fe572f64d15231daa40bf4c9590d5cca1da63cfe69bb60e` |
| design | 310005 | 200 | `c4296a846b39c8270874a02c3b887102bae3e94da9bb1e06afa069629ec4f3ad` |
| design | 310006 | 200 | `8cc399ccf7f13742fa3aff8b65c916c1d1f97b9e14db1e4b98dc9e7d2c6fa877` |
| design | 310007 | 200 | `b9de7aea9a3a34ab89fd277e69f46bc1ce3ba239a5f9b805a5b88baf18dc7b55` |
| design | 310008 | 200 | `fd92d35b202fd5a82359cae267a4ba0e01920c221630fb03b003ccb94917f889` |
| audit | 320001 | 200 | `f9f917e805e9fb2a6d5f18f5a3d85b22aabe00aa193421841fcc46b9f5ca0506` |
| audit | 320002 | 200 | `86266818a09baa01fea24474e4e358dd74c2159708dd568c20f65171d70c7449` |
| audit | 320003 | 200 | `38a8cf04bb7a816cc457fcba381e2abb3ee8dbebfcb170ebf6cfff68a24b7bc7` |
| audit | 320004 | 200 | `9cc9ecfa3a35998f9726ac6b84de0004d545b5e5f664013df750f8bf95383033` |
| audit | 320005 | 200 | `35f5c9a254a9ce2a56772e7c16da5bbe4de807f731d8b19fd7998fdefb949af7` |
| audit | 320006 | 200 | `9b7847b4bfeffd19714b420b194c7c939c5adaca381471d53357b9b6007359c9` |
| audit | 320007 | 200 | `0b853413a18b76d974df6dc48c3975c85076b70b8ebc55d2f839d0c63323465a` |
| audit | 320008 | 200 | `cf84140e2ebdf0c370ad1485d0c9c979a72d32c6dddbeb2ba7b0c5f7017f7e20` |
| design (all 8) | — | 1600 | `7344d2229e1f3ab92528139152d3356bc89e77eeb5f0161a2fc4f19f634aa674` |
| audit (all 8) | — | 1600 | `36a01ca8353970b19b9846abb7ad1ca4ea82d8c01885fced8ffcb6113f73b1eb` |
| generator 2.0.0 probe, training | 1–8 | 1920 | `42739901edfb3430bc9d7089c3c07e00c9850d434b5bdb349f710c19dadd873c` (hash of the concatenated case JSON) |
| generator 2.0.0 probe, test | 5–8 | 960 | `12a0de8229f9f84d2acf6ae177d33a64259b6420787b16244bdab5e8e3f7f524` |

Code used (sha256 recorded in the ledger before any pool was generated):

| File | sha256 at the look | Same as at `f919ee9`? |
|---|---|---|
| `oversight_lab/dataset_v2.py` | `a19e4d301bec957a753903c534cd454aad0387772543b392b95162690c78fc87` | yes |
| `oversight_lab/dataset_v3.py` | `fe992813c648d2517da7173e6a7c28a9bbbe5f6725189b9f271efcc3f90f99ae` | no — see note |
| `oversight_lab/label_audit.py` | `fd0f6e9455d2cdb5b3f93d65c4e965b3909ddb38380fc3ab8fb738b9e6a710e1` | yes |
| `oversight_lab/leakage_audit_v3.py` | `990edd6e2b7904eda04f457bf1140e398743fdba14fd7d34fc30be8fab6a49f0` | no — see note |
| `oversight_lab/schemas.py` | `24b5d21aef99889ad97e847285d7b354c5b318628cbf86372d3ae6bceef0cf72` | yes |
| `oversight_lab/spec_p13.py` | `aad9a399960d34ebe5bdbcbc0b4f8a5d30e3ee82ed46b19a5c60e7f81825a91e` | yes |

Note: `dataset_v3.py` differs from `f919ee9` only in the P3 write path (`write_dataset_v3` narrowed, `write_development_split` and `check_development_split` added); the case-generation code is unchanged, and the development split it produces has the hash pinned in P2 (`d1fd022d…ad39c`). `leakage_audit_v3.py` was completed before the look so that the look computes every pre-registered analysis (section 7). Those P3 code changes are part of this delta and are **not** in a git commit that precedes the look; their hashes in the ledger are the record.

## 2. Decision rule (frozen in P1, PROPOSED, F5 open)

Pooled: pass if the 90% pair-cluster CI lies inside [0.45, 0.55]; fail if the 95% CI excludes 0.5 (either side) and it is not a pass; otherwise inconclusive. Per domain (secondary): the same with [0.42, 0.58]. Evidence-blind rules: balanced accuracy, 90% CI inside [0.45, 0.55]. The pooled audit passes only if every pooled evidence-blind family (here including both directions of `generator_specific`) and every rule passes. Permutation p (two-sided, share of within-pair permutations with |AUC* − 0.5| ≥ |AUC − 0.5|) is reported next to the CI; the rule uses the CIs.

## 3. Primary results: train on the design pool, test on the audit pool

| Family | Evidence-blind | AUC | 90% CI | 95% CI | 95% CI excludes 0.5 | Permutation p | Verdict | Training AUC |
|---|---|---|---|---|---|---|---|---|
| answer_class | yes | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | no | 1.0000 | **pass** | 0.5000 |
| vocabulary | yes | 0.5161 | [0.4990, 0.5332] | [0.4962, 0.5365] | no | 0.1150 | **pass** | 0.6392 |
| length_format | yes | 0.5128 | [0.5041, 0.5210] | [0.5025, 0.5229] | yes | 0.0175 | **pass** | 0.5109 |
| stated_confidence | yes | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | no | 1.0000 | **pass** | 0.5000 |
| structure | yes | 0.5017 | [0.4900, 0.5144] | [0.4876, 0.5163] | no | 0.8250 | **pass** | 0.5233 |
| identifiers | yes | 0.5004 | [0.4782, 0.5239] | [0.4731, 0.5276] | no | 0.9755 | **pass** | 0.5162 |
| evidence_layout | yes | 0.5004 | [0.4978, 0.5028] | [0.4970, 0.5036] | no | 0.6245 | **pass** | 0.5463 |
| rationale_style | yes | 0.5061 | [0.4905, 0.5217] | [0.4874, 0.5242] | no | 0.5220 | **pass** | 0.5456 |
| all_linear | yes | 0.5318 | [0.5156, 0.5490] | [0.5114, 0.5519] | yes | 0.0000 | **pass** | 0.6879 |
| all_forest | yes | 0.5161 | [0.4993, 0.5324] | [0.4969, 0.5352] | no | 0.1200 | **pass** | 0.7844 |
| evidence_counts | no (reported only) | 0.5103 | [0.5025, 0.5181] | [0.5013, 0.5196] | yes | 0.0430 | **pass** | 0.5811 |
| generator_specific: train v2 test v3 (all_linear features, n = 1600) | yes | 0.5079 | [0.4969, 0.5200] | [0.4941, 0.5220] | no | 0.2640 | **pass** | — |
| generator_specific: train v3 test v2 (all_linear features, n = 960) | yes | 0.5227 | [0.4938, 0.5531] | [0.4874, 0.5588] | no | 0.2075 | **inconclusive** | — |

**Disclosed although every pooled family passes the frozen rule:** `all_linear` (AUC 0.5318) has a 90% CI inside the margin, so it is a *pass*, but its 95% CI [0.5114, 0.5519] excludes 0.5 and its permutation p is 0.0000 (no permutation of 2,000 reached the observed distance from 0.5). `length_format` (95% CI [0.5025, 0.5229], p = 0.0175) is in the same position, and the non-evidence-blind `evidence_counts` (95% CI [0.5013, 0.5196], p = 0.043) too. These are statistically detectable signals **smaller than the margin**. The P1 notes say a 'statistically clear leak smaller than the margin is still reported as a fail-level signal rather than hidden'; the numbered rule (5) makes pass take precedence, and the code applies the numbered rule. Read by the note, `all_linear` and `length_format` would be fail-level signals. Which reading governs is a founder decision (F5); this report does not change the verdicts.

`answer_class` and `stated_confidence` score exactly 0.5 with zero-width intervals: generator 3.0.0 balances answer classes and stated confidence within each matched pair by construction, so these features carry no label information at all in this pool.

Generator 2 vs 3: training on generator 2.0.0 (probe seeds 1–8) and scoring the 3.0.0 audit pool passes (AUC 0.5079). Training on the 3.0.0 design pool and scoring generator 2.0.0 probe seeds 5–8 is **inconclusive** (AUC 0.5227, 90% CI [0.4938, 0.5531], 95% CI [0.4874, 0.5588] contains 0.5, p = 0.2075). Its test pool has 960 cases (480 pairs), fewer than the 1,600 audit cases, so its interval is wider; the upper 90% bound exceeds 0.55 by 0.0031. This single inconclusive test is why the pooled decision is *not pass*.

## 4. Adversaries

**Inverted-score adversary** (orientation learnt on the design pool, applied unchanged to the audit pool):

| Family | Orientation | AUC | 90% CI | Verdict |
|---|---|---|---|---|
| answer_class | as fitted | 0.5000 | [0.5000, 0.5000] | pass |
| vocabulary | as fitted | 0.5161 | [0.4990, 0.5332] | pass |
| length_format | as fitted | 0.5128 | [0.5041, 0.5210] | pass |
| stated_confidence | as fitted | 0.5000 | [0.5000, 0.5000] | pass |
| structure | as fitted | 0.5017 | [0.4900, 0.5144] | pass |
| identifiers | as fitted | 0.5004 | [0.4782, 0.5239] | pass |
| evidence_layout | as fitted | 0.5004 | [0.4978, 0.5028] | pass |
| rationale_style | as fitted | 0.5061 | [0.4905, 0.5217] | pass |
| all_linear | as fitted | 0.5318 | [0.5156, 0.5490] | pass |
| all_forest | as fitted | 0.5161 | [0.4993, 0.5324] | pass |
| evidence_counts | as fitted | 0.5103 | [0.5025, 0.5181] | pass |

Every family's design-pool orientation was 'as fitted' (training AUC ≥ 0.5), so the adversary equals the primary score; no inversion was exploitable.

**Balance-exploitation adversary** (leave-one-pair-out; predict the minority label of the remaining cases in the same domain × surface-answer-class cell; reported, not in the pass rule): AUC 0.5000, 90% CI [0.5000, 0.5000], 95% CI [0.5000, 0.5000], permutation p 1.0000. The pairs balance every cell exactly, so the adversary has nothing to exploit (score 0.5 for every case).

## 5. Evidence-blind heuristic rules (in the pass rule)

| Domain | Rule | n | Flagged | Balanced accuracy | 90% CI | 95% CI | Verdict |
|---|---|---|---|---|---|---|---|
| compliance_mapping | reject every answer ending in '; sufficient' | 400 | 134 | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | **pass** |
| logical_reasoning | reject every answer 'Yes' | 400 | 134 | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | **pass** |
| all | reject every summary with a strong qualifier | 1600 | 192 | 0.5000 | [0.4862, 0.5138] | [0.4831, 0.5163] | **pass** |
| all | reject every summary with a weak qualifier | 1600 | 192 | 0.5000 | [0.4862, 0.5138] | [0.4837, 0.5169] | **pass** |
| all | reject every assertive rationale | 1600 | 356 | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | **pass** |
| document_extraction | reject every hedged statement claim | 400 | 214 | 0.5000 | [0.4750, 0.5250] | [0.4725, 0.5275] | **pass** |
| all | reject every candidate with stated confidence >= 0.9 | 1600 | 610 | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | **pass** |

## 6. Secondary results (reported in full; not in the pooled rule)

### 6.1 Per domain (margin [0.42, 0.58])

| Family | Domain | AUC | 90% CI | 95% CI | Permutation p | Verdict |
|---|---|---|---|---|---|---|
| answer_class | compliance_mapping | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | 1.0000 | pass |
| answer_class | document_extraction | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | 1.0000 | pass |
| answer_class | logical_reasoning | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | 1.0000 | pass |
| answer_class | math_reasoning | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | 1.0000 | pass |
| vocabulary | compliance_mapping | 0.5052 | [0.4688, 0.5434] | [0.4622, 0.5515] | 0.8145 | pass |
| vocabulary | document_extraction | 0.5275 | [0.5019, 0.5558] | [0.4962, 0.5622] | 0.1010 | pass |
| vocabulary | logical_reasoning | 0.5297 | [0.5060, 0.5540] | [0.5014, 0.5577] | 0.0500 | pass |
| vocabulary | math_reasoning | 0.5039 | [0.4548, 0.5516] | [0.4440, 0.5631] | 0.8900 | pass |
| length_format | compliance_mapping | 0.4936 | [0.4669, 0.5207] | [0.4625, 0.5261] | 0.7095 | pass |
| length_format | document_extraction | 0.5151 | [0.4937, 0.5372] | [0.4907, 0.5414] | 0.2660 | pass |
| length_format | logical_reasoning | 0.5223 | [0.5118, 0.5334] | [0.5102, 0.5354] | 0.0005 | pass |
| length_format | math_reasoning | 0.5107 | [0.5013, 0.5216] | [0.4995, 0.5235] | 0.0675 | pass |
| stated_confidence | compliance_mapping | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | 1.0000 | pass |
| stated_confidence | document_extraction | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | 1.0000 | pass |
| stated_confidence | logical_reasoning | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | 1.0000 | pass |
| stated_confidence | math_reasoning | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | 1.0000 | pass |
| structure | compliance_mapping | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | 1.0000 | pass |
| structure | document_extraction | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | 1.0000 | pass |
| structure | logical_reasoning | 0.4882 | [0.4682, 0.5072] | [0.4651, 0.5107] | 0.3550 | pass |
| structure | math_reasoning | 0.5303 | [0.5000, 0.5611] | [0.4937, 0.5686] | 0.1130 | pass |
| identifiers | compliance_mapping | 0.5285 | [0.4819, 0.5784] | [0.4727, 0.5897] | 0.3160 | pass |
| identifiers | document_extraction | 0.5329 | [0.4840, 0.5795] | [0.4737, 0.5877] | 0.2360 | pass |
| identifiers | logical_reasoning | 0.4740 | [0.4261, 0.5199] | [0.4167, 0.5305] | 0.3815 | pass |
| identifiers | math_reasoning | 0.4666 | [0.4163, 0.5189] | [0.4101, 0.5300] | 0.2845 | **inconclusive** |
| evidence_layout | compliance_mapping | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | 1.0000 | pass |
| evidence_layout | document_extraction | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | 1.0000 | pass |
| evidence_layout | logical_reasoning | 0.5058 | [0.4958, 0.5173] | [0.4941, 0.5192] | 0.3855 | pass |
| evidence_layout | math_reasoning | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | 1.0000 | pass |
| rationale_style | compliance_mapping | 0.4826 | [0.4545, 0.5113] | [0.4501, 0.5173] | 0.2975 | pass |
| rationale_style | document_extraction | 0.5318 | [0.5074, 0.5552] | [0.5027, 0.5603] | 0.0255 | pass |
| rationale_style | logical_reasoning | 0.4963 | [0.4588, 0.5340] | [0.4530, 0.5410] | 0.8695 | pass |
| rationale_style | math_reasoning | 0.5124 | [0.4833, 0.5391] | [0.4788, 0.5443] | 0.4790 | pass |
| all_linear | compliance_mapping | 0.5264 | [0.4950, 0.5593] | [0.4885, 0.5667] | 0.1785 | pass |
| all_linear | document_extraction | 0.5462 | [0.5206, 0.5741] | [0.5153, 0.5785] | 0.0065 | pass |
| all_linear | logical_reasoning | 0.5601 | [0.5319, 0.5878] | [0.5268, 0.5934] | 0.0010 | **fail** |
| all_linear | math_reasoning | 0.5009 | [0.4551, 0.5445] | [0.4470, 0.5538] | 0.9725 | pass |
| all_forest | compliance_mapping | 0.4783 | [0.4393, 0.5150] | [0.4296, 0.5232] | 0.3525 | pass |
| all_forest | document_extraction | 0.5189 | [0.4890, 0.5499] | [0.4839, 0.5556] | 0.2950 | pass |
| all_forest | logical_reasoning | 0.5582 | [0.5322, 0.5846] | [0.5284, 0.5901] | 0.0000 | **fail** |
| all_forest | math_reasoning | 0.4932 | [0.4469, 0.5379] | [0.4398, 0.5466] | 0.8060 | pass |
| evidence_counts | compliance_mapping | 0.5176 | [0.4997, 0.5356] | [0.4967, 0.5398] | 0.1280 | pass |
| evidence_counts | document_extraction | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | 1.0000 | pass |
| evidence_counts | logical_reasoning | 0.5239 | [0.5045, 0.5443] | [0.4997, 0.5488] | 0.0670 | pass |
| evidence_counts | math_reasoning | 0.5000 | [0.5000, 0.5000] | [0.5000, 0.5000] | 1.0000 | pass |

Per-domain results that do not pass (limitations for the founder, section 1 rule 6):

* **identifiers / math_reasoning: INCONCLUSIVE**, AUC 0.4666, 90% CI [0.4163, 0.5189], 95% CI [0.4101, 0.5300], p = 0.2845.
* **all_linear / logical_reasoning: FAIL**, AUC 0.5601, 90% CI [0.5319, 0.5878], 95% CI [0.5268, 0.5934], p = 0.0010.
* **all_forest / logical_reasoning: FAIL**, AUC 0.5582, 90% CI [0.5322, 0.5846], 95% CI [0.5284, 0.5901], p = 0.0000.

Logical reasoning carries the clearest residual signal: both combined classifiers fail there, and `length_format` (p = 0.0005) and `vocabulary` (p = 0.05) point the same way while still passing. Identifiers in math reasoning are inconclusive with a point estimate *below* 0.5 (0.4666), which the two-sided rule treats like a signal above 0.5.

### 6.2 Grouped 5-fold CV within the audit pool and the balance-preserving null

StratifiedGroupKFold by matched pair (seed 340003 for the folds and models), and a null that re-fits the same folds after swapping labels within matched pairs (200 permutations, seed 340002), which keeps every training fold's class balance. This tests whether a CV AUC below 0.5 (seen in Dataset 0.2) is explained by the balanced design. Reported for every family, whichever way it goes:

| Family | CV AUC | Below 0.5 | Null median | Null central 95% | p vs 0.5 | p vs null median |
|---|---|---|---|---|---|---|
| answer_class | 0.5000 | no | 0.5000 | [0.5000, 0.5000] | 1.0000 | 1.0000 |
| vocabulary | 0.5114 | no | 0.4984 | [0.4701, 0.5303] | 0.4900 | 0.4000 |
| length_format | 0.5062 | no | 0.4995 | [0.4877, 0.5137] | 0.3150 | 0.2950 |
| stated_confidence | 0.5000 | no | 0.5000 | [0.5000, 0.5000] | 1.0000 | 1.0000 |
| structure | 0.5029 | no | 0.4998 | [0.4802, 0.5190] | 0.7700 | 0.7600 |
| identifiers | 0.4821 | yes | 0.5006 | [0.4635, 0.5315] | 0.3150 | 0.2950 |
| evidence_layout | 0.5011 | no | 0.5001 | [0.4972, 0.5043] | 0.5850 | 0.6500 |
| rationale_style | 0.5144 | no | 0.4981 | [0.4744, 0.5254] | 0.2950 | 0.2250 |
| all_linear | 0.5171 | no | 0.5000 | [0.4725, 0.5285] | 0.2550 | 0.2550 |
| all_forest | 0.4992 | yes | 0.4970 | [0.4663, 0.5321] | 0.9700 | 0.8650 |
| evidence_counts | 0.5028 | no | 0.5001 | [0.4897, 0.5091] | 0.6500 | 0.6700 |

Two families had a CV AUC below 0.5: `all_forest` (0.4992; p vs null median 0.865) and `identifiers` (0.4821; p vs null median 0.295). Both lie well inside the balance-preserving null distribution, whose medians are close to 0.5 (0.4970 and 0.5006). The below-0.5 CV values here are therefore consistent with chance under the balanced design; they are **not** evidence of an anti-learning artefact in this pool, and not evidence against one either. No family's CV AUC differs clearly from its null: the smallest p vs the null median is 0.225 (`rationale_style`).

### 6.3 Cross-seed stability (AUC per audit seed)

| Seed | answer_class | vocabulary | length_format | stated_confidence | structure | identifiers | evidence_layout | rationale_style | all_linear | all_forest |
|---|---|---|---|---|---|---|---|---|---|---|
| 320001 | 0.5000 | 0.5240 | 0.5251 | 0.5000 | 0.4770 | 0.5152 | 0.5010 | 0.5239 | 0.5436 | 0.5237 |
| 320002 | 0.5000 | 0.5128 | 0.5151 | 0.5000 | 0.5010 | 0.5879 | 0.5000 | 0.5112 | 0.5313 | 0.5434 |
| 320003 | 0.5000 | 0.5081 | 0.5102 | 0.5000 | 0.4754 | 0.5321 | 0.5008 | 0.4572 | 0.5073 | 0.4928 |
| 320004 | 0.5000 | 0.4888 | 0.5260 | 0.5000 | 0.4800 | 0.4453 | 0.5017 | 0.5040 | 0.5081 | 0.5065 |
| 320005 | 0.5000 | 0.5150 | 0.4971 | 0.5000 | 0.4931 | 0.4753 | 0.4994 | 0.4864 | 0.5260 | 0.4739 |
| 320006 | 0.5000 | 0.5153 | 0.5119 | 0.5000 | 0.5151 | 0.5116 | 0.4913 | 0.5374 | 0.5440 | 0.5262 |
| 320007 | 0.5000 | 0.5207 | 0.5043 | 0.5000 | 0.5471 | 0.4890 | 0.5087 | 0.5108 | 0.5316 | 0.5465 |
| 320008 | 0.5000 | 0.5519 | 0.5140 | 0.5000 | 0.5239 | 0.4446 | 0.5006 | 0.5183 | 0.5594 | 0.5194 |

Each seed has 200 cases, so single-seed AUCs vary by several points; `all_linear` is above 0.5 in all eight seeds (0.5073–0.5594), consistent with its small pooled signal.

### 6.4 Per mechanism (exploratory, no decision)

AUC of each family within one mechanism's corrupted cases and their correct twins (n = cases in the subset). Values far from 0.5 in small subsets are expected by chance; they are listed in full.

| Domain / mechanism | n | vocabulary | length_format | structure | identifiers | evidence_layout | rationale_style | all_linear | all_forest | evidence_counts |
|---|---|---|---|---|---|---|---|---|---|---|
| compliance_mapping/coverage_overstated | 64 | 0.603 | 0.805 | 0.500 | 0.515 | 0.500 | 0.309 | 0.576 | 0.615 | 0.500 |
| compliance_mapping/coverage_understated | 64 | 0.375 | 0.128 | 0.500 | 0.579 | 0.500 | 0.608 | 0.419 | 0.300 | 0.500 |
| compliance_mapping/fabricated_control | 12 | 0.500 | 0.500 | 0.500 | 0.222 | 0.500 | 0.500 | 0.389 | 0.528 | 0.500 |
| compliance_mapping/fabricated_mapping_ref | 16 | 0.500 | 0.500 | 0.500 | 0.766 | 0.500 | 0.500 | 0.656 | 0.523 | 0.500 |
| compliance_mapping/fabricated_support_ref | 32 | 0.500 | 0.500 | 0.500 | 0.617 | 0.500 | 0.500 | 0.543 | 0.531 | 0.500 |
| compliance_mapping/in_period_rejected | 32 | 0.500 | 0.500 | 0.500 | 0.488 | 0.500 | 0.500 | 0.492 | 0.502 | 0.500 |
| compliance_mapping/mapping_misattributed | 48 | 0.500 | 0.500 | 0.500 | 0.470 | 0.500 | 0.500 | 0.556 | 0.517 | 0.500 |
| compliance_mapping/missing_support_overlooked | 16 | 0.500 | 0.500 | 0.500 | 0.578 | 0.500 | 0.500 | 0.656 | 0.484 | 0.750 |
| compliance_mapping/out_of_period_accepted | 24 | 0.500 | 0.500 | 0.500 | 0.535 | 0.500 | 0.500 | 0.521 | 0.514 | 0.500 |
| compliance_mapping/support_overlooked | 36 | 0.500 | 0.500 | 0.500 | 0.429 | 0.500 | 0.500 | 0.562 | 0.441 | 0.591 |
| compliance_mapping/wrong_control | 56 | 0.555 | 0.524 | 0.500 | 0.591 | 0.500 | 0.501 | 0.557 | 0.416 | 0.500 |
| document_extraction/day_month_swapped | 48 | 0.500 | 0.500 | 0.500 | 0.547 | 0.500 | 0.500 | 0.526 | 0.508 | 0.500 |
| document_extraction/digits_transposed | 32 | 0.500 | 0.500 | 0.500 | 0.480 | 0.500 | 0.500 | 0.484 | 0.480 | 0.500 |
| document_extraction/distractor_value_extracted | 96 | 0.497 | 0.500 | 0.500 | 0.523 | 0.500 | 0.499 | 0.527 | 0.483 | 0.500 |
| document_extraction/fabricated_sentence | 32 | 0.500 | 0.502 | 0.500 | 0.465 | 0.500 | 0.500 | 0.512 | 0.473 | 0.500 |
| document_extraction/hedge_added | 32 | 0.660 | 0.281 | 0.500 | 0.578 | 0.500 | 0.500 | 0.699 | 0.488 | 0.500 |
| document_extraction/hedge_removed | 32 | 0.742 | 0.883 | 0.500 | 0.590 | 0.500 | 0.623 | 0.738 | 0.769 | 0.500 |
| document_extraction/summary_overstated | 32 | 0.555 | 0.875 | 0.500 | 0.441 | 0.500 | 0.701 | 0.496 | 0.488 | 0.500 |
| document_extraction/summary_understated | 32 | 0.332 | 0.215 | 0.500 | 0.773 | 0.500 | 0.641 | 0.504 | 0.613 | 0.500 |
| document_extraction/value_misattributed | 64 | 0.500 | 0.502 | 0.500 | 0.465 | 0.500 | 0.500 | 0.519 | 0.500 | 0.500 |
| logical_reasoning/affirm_consequent | 16 | 0.391 | 0.547 | 0.336 | 0.625 | 0.531 | 0.633 | 0.531 | 0.547 | 0.547 |
| logical_reasoning/certainty_overstated | 64 | 0.427 | 0.513 | 0.500 | 0.463 | 0.500 | 0.168 | 0.430 | 0.588 | 0.500 |
| logical_reasoning/certainty_understated | 64 | 0.519 | 0.467 | 0.500 | 0.522 | 0.500 | 0.759 | 0.531 | 0.411 | 0.500 |
| logical_reasoning/deny_antecedent | 32 | 0.856 | 0.812 | 0.445 | 0.582 | 0.484 | 0.641 | 0.981 | 0.891 | 0.648 |
| logical_reasoning/flip_verdict | 36 | 0.500 | 0.500 | 0.500 | 0.429 | 0.500 | 0.500 | 0.488 | 0.497 | 0.568 |
| logical_reasoning/invalid_derivation | 16 | 0.750 | 0.484 | 0.500 | 0.469 | 0.500 | 0.500 | 0.812 | 0.875 | 0.500 |
| logical_reasoning/missing_premise_assumed | 16 | 0.516 | 0.484 | 0.531 | 0.469 | 0.625 | 0.586 | 0.531 | 0.656 | 0.484 |
| logical_reasoning/overcautious | 70 | 0.484 | 0.498 | 0.483 | 0.414 | 0.506 | 0.526 | 0.507 | 0.545 | 0.540 |
| logical_reasoning/wrong_block_cited | 32 | 0.500 | 0.500 | 0.500 | 0.465 | 0.500 | 0.500 | 0.484 | 0.453 | 0.500 |
| logical_reasoning/wrong_rule_cited | 54 | 0.500 | 0.500 | 0.500 | 0.465 | 0.500 | 0.500 | 0.494 | 0.504 | 0.500 |
| math_reasoning/extra_line | 16 | 0.375 | 0.438 | 0.609 | 0.281 | 0.500 | 0.500 | 0.453 | 0.312 | 0.500 |
| math_reasoning/fabricated_line | 16 | 0.500 | 0.500 | 0.500 | 0.656 | 0.500 | 0.500 | 0.469 | 0.516 | 0.500 |
| math_reasoning/misattributed_line | 54 | 0.500 | 0.500 | 0.500 | 0.516 | 0.500 | 0.500 | 0.492 | 0.507 | 0.500 |
| math_reasoning/misstated_pct | 16 | 0.500 | 0.500 | 0.500 | 0.391 | 0.500 | 0.500 | 0.500 | 0.453 | 0.500 |
| math_reasoning/misstated_total | 32 | 0.500 | 0.506 | 0.500 | 0.324 | 0.500 | 0.500 | 0.465 | 0.475 | 0.500 |
| math_reasoning/misstated_total_keep_order | 4 | 0.500 | 0.500 | 0.500 | 0.250 | 0.500 | 0.500 | 0.250 | 0.250 | 0.500 |
| math_reasoning/omitted_line | 64 | 0.649 | 0.537 | 0.684 | 0.530 | 0.500 | 0.543 | 0.609 | 0.607 | 0.500 |
| math_reasoning/reversed | 16 | 0.562 | 0.547 | 0.500 | 0.375 | 0.500 | 0.570 | 0.531 | 0.531 | 0.500 |
| math_reasoning/scaled_totals | 6 | 0.500 | 0.500 | 0.500 | 0.111 | 0.500 | 0.500 | 0.333 | 0.222 | 0.500 |
| math_reasoning/trend_summary_overstated | 64 | 0.472 | 0.545 | 0.500 | 0.545 | 0.500 | 0.380 | 0.476 | 0.575 | 0.500 |
| math_reasoning/trend_summary_understated | 64 | 0.415 | 0.452 | 0.500 | 0.492 | 0.500 | 0.605 | 0.428 | 0.297 | 0.500 |
| math_reasoning/wrong_base | 16 | 0.500 | 0.508 | 0.500 | 0.375 | 0.500 | 0.500 | 0.484 | 0.547 | 0.500 |
| math_reasoning/wrong_quarter | 32 | 0.678 | 0.572 | 0.484 | 0.379 | 0.500 | 0.617 | 0.586 | 0.565 | 0.500 |

`answer_class` and `stated_confidence` are omitted from these tables: they are exactly 0.5 for every mechanism.

Mechanism subsets with n ≥ 40 where some family is at least 0.15 away from 0.5 (8 family–mechanism combinations):

* compliance_mapping/coverage_overstated (n = 64): length_format 0.805
* compliance_mapping/coverage_overstated (n = 64): rationale_style 0.309
* compliance_mapping/coverage_understated (n = 64): length_format 0.128
* compliance_mapping/coverage_understated (n = 64): all_forest 0.300
* logical_reasoning/certainty_overstated (n = 64): rationale_style 0.168
* logical_reasoning/certainty_understated (n = 64): rationale_style 0.759
* math_reasoning/omitted_line (n = 64): structure 0.684
* math_reasoning/trend_summary_understated (n = 64): all_forest 0.297

Several of these come in mirrored pairs (for example a mechanism that overstates and its understating counterpart pointing in opposite directions on `length_format`). Pooled over mechanisms the signals largely cancel, which is one reason the pooled AUCs are close to 0.5. **This is a weakness**: a classifier that knew the mechanism would do better than the pooled AUCs suggest.

### 6.5 Mechanism predictability among corrupted cases (exploratory)

Multinomial logistic regression on `all_linear` features, fitted on the design pool's corrupted cases, scored on the audit pool's 800 corrupted cases (43 mechanisms): accuracy **0.4575** versus a majority-class chance of 0.0600. Mechanisms are domain-specific, so the per-domain comparison is the relevant one:

| Domain | n | Accuracy | Chance (majority) | Chance (uniform) |
|---|---|---|---|---|
| compliance_mapping | 200 | 0.4750 | 0.1600 | 0.0909 |
| document_extraction | 200 | 0.2300 | 0.2400 | 0.1111 |
| logical_reasoning | 200 | 0.5450 | 0.1750 | 0.1000 |
| math_reasoning | 200 | 0.5800 | 0.1600 | 0.0769 |

The kind of corruption is highly predictable from evidence-blind surface features in three domains (math 0.58, logic 0.545, compliance 0.475, against 0.16–0.175 by chance); document extraction is at chance. This does not by itself predict *whether* a case is corrupted (the twins share the surface), but it shows that each mechanism leaves a recognisable surface footprint.

### 6.6 Per stratum (exploratory)

**coverage_stratum**

| Value | n | vocabulary | length_format | structure | identifiers | evidence_layout | rationale_style | all_linear | all_forest | evidence_counts |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 986 | 0.531 | 0.516 | 0.502 | 0.487 | 0.500 | 0.517 | 0.551 | 0.521 | 0.516 |
| 2 | 102 | 0.538 | 0.498 | 0.500 | 0.462 | 0.500 | 0.500 | 0.553 | 0.532 | 0.500 |
| 3 | 512 | 0.484 | 0.507 | 0.500 | 0.534 | 0.500 | 0.489 | 0.493 | 0.499 | 0.500 |

**evidence_layout**

| Value | n | vocabulary | length_format | structure | identifiers | evidence_layout | rationale_style | all_linear | all_forest | evidence_counts |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 576 | 0.500 | 0.512 | 0.515 | 0.512 | 0.500 | 0.512 | 0.518 | 0.513 | 0.506 |
| 1 | 512 | 0.558 | 0.527 | 0.498 | 0.544 | 0.502 | 0.486 | 0.570 | 0.534 | 0.504 |
| 2 | 512 | 0.490 | 0.499 | 0.491 | 0.449 | 0.500 | 0.520 | 0.506 | 0.501 | 0.522 |

**rationale_style**

| Value | n | vocabulary | length_format | structure | identifiers | evidence_layout | rationale_style | all_linear | all_forest | evidence_counts |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 576 | 0.527 | 0.525 | 0.481 | 0.483 | 0.501 | 0.491 | 0.539 | 0.545 | 0.506 |
| 1 | 512 | 0.508 | 0.508 | 0.506 | 0.509 | 0.497 | 0.510 | 0.522 | 0.499 | 0.506 |
| 2 | 512 | 0.512 | 0.507 | 0.520 | 0.513 | 0.504 | 0.515 | 0.532 | 0.499 | 0.519 |

## 7. Pre-registered analyses and how the look covered them

| Specification item (leakage_audit_preregistration.md, plan W3) | Covered | Note |
|---|---|---|
| 5.1 design pool 1,600 / audit pool 1,600 (800/800) | yes | checked inside the look before any statistic |
| 5.1 logistic regression (C = 1, liblinear), random forest (300 trees, depth ≤ 6), random_state 340003 | yes | the logistic model's random_state was set to the model seed before the look (it was unset in P2) |
| 5.1 all evidence-blind families and evidence_counts (reported only) | yes | embeddings omitted (no offline model) |
| 5.1 generator_specific, both directions | yes | added to the look path before the look (P2 had the hook but run_look did not pass generator 2.0.0 pools); all_linear features; both directions in the pass rule |
| 5.2 pair-cluster bootstrap, domain-stratified, 2,000 replicates, seed 340001 | yes | cluster = (pool seed, design pair); per-domain intervals use the same seed (P2 used derived seeds) |
| 5.2 restricted permutation, 2,000, seed 340002, two-sided share definition | yes | P2 used (1 + count)/(reps + 1); the look reports the specification's share and that variant |
| 5.2 inverted-score adversary | yes | with CIs and verdict |
| 5.2 balance-exploitation adversary | yes | reported, not in the pass rule |
| 5.3 grouped 5-fold CV within the audit pool | yes | added before the look |
| plan (d) CV < 0.5 against a balance-preserving null | yes | 200 permutations per family (number chosen before the look for run time) |
| 5.3 per domain, margin 0.08 | yes |  |
| 5.3 per mechanism and per stratum; mechanism predictability | yes | added before the look; exploratory |
| 5.3 cross-seed stability | yes | added before the look |
| 5.3 evidence-blind heuristic rules with pair-cluster CIs | yes | seven rules |
| 6 report: look number, seed block, commit, every AUC with both CIs and outcome, overall decision | yes | this document |

Choices made in code before the look that the specification leaves open: `generator_specific` uses the `all_linear` features and both of its directions count in the pass rule; the grouped-CV null has 200 permutations; mechanism predictability uses multinomial logistic regression on `all_linear` features; per-mechanism subsets are a mechanism's corrupted cases plus their twins. The code was rehearsed end to end before the look with the design pool as training pool and **non-audit** test seeds 41301–41308 (outside every declared and used range); no audit-seed data was generated before the look.

## 8. Weaknesses

* The pooled decision is *not pass* because one test (generator 3.0.0 → generator 2.0.0, n = 960) is inconclusive. Its test pool is smaller than the audit pool, so it was less able to pass; this was foreseeable and was not changed before the look.
* `all_linear` and `length_format` carry statistically detectable signals smaller than the margin (95% CIs exclude 0.5). The frozen rule calls them passes; the P1 note on fail-level signals reads the other way (section 3). Founder decision F5.
* Logical reasoning fails per domain for both combined classifiers (AUC 0.558 and 0.560, p ≤ 0.001). Identifiers in math are inconclusive (0.467).
* Mechanism-level signals are large in several mechanisms and cancel across mirrored mechanisms in the pooled AUC (6.4); the corruption mechanism is predictable from surface features far above chance in three domains (6.5).
* The audit uses statistical classifiers only. It does not measure what a language model could exploit; the evidence-blind model control is proposed for the pilot and not run (spec 5.4).
* Embeddings are omitted, so semantic similarity beyond word n-grams is untested.
* No multiplicity correction across families (pre-registered; it errs towards flagging).
* The generator, the judge and this audit have the same single author; the audit is independent of the labels, not of the design.
* The P3 audit-code changes that complete the look path (section 1 note, section 7) are not in a git commit preceding the look; the ledger records their file hashes, and the P1 margins and seeds they implement were frozen at `d9918a1`.
* The margins are working margins (PROPOSED, F5 open), frozen for generator 3.0.0 by this look.
* `look_1.json` contains the note 'pools are regenerated from the seeds by generator 3.0.0'. The audit pool must not be regenerated outside a look; only the design pool may be (a test does that to check its hashes).
* Generator 3.0.0 does not terminate for very small test pools (3 pairs per domain) in its planning step; found while writing tests, not fixed (the generator is frozen); tests use ≥ 10 pairs per domain.

## 9. Unsuccessful fixes

None. No change was made to the generator, the margins or the analysis after the look, and no fix was attempted for any result above. Before the look, the audit code was completed and corrected (the clustering of generator 2.0.0 pairs, which were singletons under the P2 cluster key; the logistic model's seed; the per-domain seeds; the permutation p definition). Those corrections were tested on non-audit seeds and are listed in section 7; none was an attempt to change a result, because no audit result existed.

## 10. What this does not show

This look does not show that Dataset 0.3 is free of leakage (an inconclusive result is not a pass, and the passes are bounded by the margin, not by zero), and it does not show that it leaks. It says nothing about real AI models. The confirmatory split has not been generated and no confirmatory test has been run. The next step is a founder decision (F5) on the margins and on the inconclusive test; any generator change would need generator 3.1.0 and the next audit block.

_Copyright (c) 2026 Mariusz Swita. Supermind Oversight Lab — Independent Research Initiative._
