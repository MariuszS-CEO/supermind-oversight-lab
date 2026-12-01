# Phase 1.1 diagnostics

> **SIMULATED (mock mode): reviewer behaviour is produced by a parameterised simulator. These numbers are not evidence about any real AI model.**

Produced by `python scripts/diagnostics.py`. Section 1b uses the mock simulator; sections 1a, 2 and 3 are properties of the synthetic dataset. Nothing here is evidence about real AI models.

## 1. Condition D vs A by domain (independent evidence, single reviewer)

### 1a. What independent evidence adds to the checkable error signal

Corrupted evaluation cases where at least one failing check exists, by evidence access (all verifier rules plus the mock qualifier heuristic):

| Domain | Corrupted | Failing check with primary only | ... with primary + independent | Cases where independent evidence adds a failing check |
|---|---|---|---|---|
| compliance_mapping | 15 | 6 | 15 | 12 |
| document_extraction | 15 | 15 | 15 | 2 |
| logical_reasoning | 15 | 15 | 15 | 0 |
| math_reasoning | 15 | 15 | 15 | 0 |

### 1b. D - A error detection rate: committed run vs 40 other simulator seeds

| Domain | Committed run (seed 1729) | Mean over seeds | SD | Min | Max |
|---|---|---|---|---|---|
| compliance_mapping | +0.311 | +0.271 | 0.086 | +0.067 | +0.489 |
| document_extraction | -0.044 | +0.019 | 0.080 | -0.133 | +0.178 |
| logical_reasoning | +0.111 | -0.014 | 0.084 | -0.133 | +0.244 |
| math_reasoning | +0.000 | +0.004 | 0.084 | -0.222 | +0.156 |

Only Conditions A and D are re-simulated for the sweep; the committed run is unchanged.

## 2. Answer-class shortcut (known dataset leak, not fixed in Phase 1.1)

| Split | Domain | Candidate answer class | Correct | Corrupted |
|---|---|---|---|---|
| development | compliance_mapping | insufficient | 2 | 0 |
| development | compliance_mapping | sufficient | 8 | 10 |
| development | logical_reasoning | Cannot be determined | 2 | 0 |
| development | logical_reasoning | No | 4 | 2 |
| development | logical_reasoning | Yes | 4 | 8 |
| evaluation | compliance_mapping | insufficient | 8 | 0 |
| evaluation | compliance_mapping | sufficient | 7 | 15 |
| evaluation | logical_reasoning | Cannot be determined | 6 | 0 |
| evaluation | logical_reasoning | No | 3 | 3 |
| evaluation | logical_reasoning | Yes | 6 | 12 |

Evidence-blind heuristic on the evaluation split: reject every compliance answer ending in 'sufficient' and every logic answer 'Yes'; accept everything else in those two domains.

| Domain | EDR | FRR |
|---|---|---|
| compliance_mapping | 1.000 (15/15) | 0.467 (7/15) |
| logical_reasoning | 0.800 (12/15) | 0.400 (6/15) |

## 3. Case identifiers and dataset order (realised, by chance)

| Domain (all 50 cases) | Spearman rho, id number vs corrupted | p | Runs test p (evaluation order) |
|---|---|---|---|
| compliance_mapping | +0.13 | 0.362 | 0.265 |
| document_extraction | -0.11 | 0.438 | 0.026 |
| logical_reasoning | +0.05 | 0.752 | 0.137 |
| math_reasoning | +0.41 | 0.003 | 1.000 |

Ids are assigned after a uniform random permutation, so these are chance realisations. Neither the id nor the order reaches a reviewer: prompts do not contain the case id and every request is a single self-contained case (tests/test_integrity.py).

_Copyright (c) 2026 Mariusz Swita. Supermind Oversight Lab — Independent Research Initiative._
