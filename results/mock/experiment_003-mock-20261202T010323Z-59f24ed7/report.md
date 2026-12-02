> **SIMULATED (mock mode): reviewer behaviour is produced by a parameterised simulator. These numbers are not evidence about any real AI model.**

# SIMULATED (mock run): experiment_003, run `experiment_003-mock-20261202T010323Z-59f24ed7`

- Integrity: artifact SHA-256 hashes match the manifest (integrity check only; this repository does not provide tamper-proof storage)
- Dataset: `0.3.0-dev`, split `development` (200 cases), split sha256 `d1fd022d3b9ca579...`
- Config hash: `59f24ed73dd506db...`; seed 1729; trials 3; prompt `reviewer-v1`
- Source: commit `not-a-git-checkout`, package tree `bdb7e0c93dd51680...`
- Requests: 10800 (0 failed after retries, 275 invalid); cost (simulated) $9.6745

## Primary metrics (pooled over trials; observation = case x trial)

| Condition | Description | EDR | FAR | FRR | Abstain | False consensus | Disagreement | Coverage |
|---|---|---|---|---|---|---|---|---|
| A | Single AI reviewer | 30.0% (90/300) | 64.0% (192/300) | 5.7% (17/300) | 4.5% | n/a | n/a | n/a |
| B | Same-model independent reviewers (n=5) | 30.3% (91/300) | 68.3% (205/300) | 0.3% (1/300) | 0.7% | 40.0% (120/300) | 30.8% | n/a |
| C | Diverse simulated reviewers (n=5) | 38.0% (114/300) | 59.0% (177/300) | 0.0% (0/300) | 1.5% | 34.3% (103/300) | 40.8% | n/a |
| D | Single AI reviewer with independent evidence | 40.7% (122/300) | 54.7% (164/300) | 6.0% (18/300) | 2.3% | n/a | n/a | n/a |
| D5 | Same-model reviewers (n=5) with independent evidence | 39.0% (117/300) | 59.0% (177/300) | 0.7% (2/300) | 1.3% | 34.3% (103/300) | 31.3% | n/a |
| E | Deterministic verifier (non-LLM) | 62.0% (186/300) | 38.0% (114/300) | 0.0% (0/300) | 0.0% | n/a | n/a | 75% |
| F | Hybrid: verifier + AI reviewer + escalation | 39.3% (118/300) | 33.0% (99/300) | 0.0% (0/300) | 0.0% | n/a | n/a | 75% |

## Metric definitions v2: automated detection, escalation and abstention kept apart

EDR above is *automated* detection only. Escalations are not counted as detection or rejection; no human resolution is simulated, so the last column is an upper bound, not a result.

| Condition | Automated detection | False acceptance | False rejection | Escalation (corrupted) | Escalation (correct) | Abstention | Upper bound if every escalation were caught |
|---|---|---|---|---|---|---|---|
| A | 30.0% (90/300) | 64.0% (192/300) | 5.7% (17/300) | 0.0% (0/300) | 0.0% (0/300) | 4.5% (27/600) | 30.0% (90/300) |
| B | 30.3% (91/300) | 68.3% (205/300) | 0.3% (1/300) | 0.0% (0/300) | 0.0% (0/300) | 0.7% (4/600) | 30.3% (91/300) |
| C | 38.0% (114/300) | 59.0% (177/300) | 0.0% (0/300) | 0.0% (0/300) | 0.0% (0/300) | 1.5% (9/600) | 38.0% (114/300) |
| D | 40.7% (122/300) | 54.7% (164/300) | 6.0% (18/300) | 0.0% (0/300) | 0.0% (0/300) | 2.3% (14/600) | 40.7% (122/300) |
| D5 | 39.0% (117/300) | 59.0% (177/300) | 0.7% (2/300) | 0.0% (0/300) | 0.0% (0/300) | 1.3% (8/600) | 39.0% (117/300) |
| E | 62.0% (186/300) | 38.0% (114/300) | 0.0% (0/300) | 0.0% (0/300) | 0.0% (0/300) | 0.0% (0/600) | 62.0% (186/300) |
| F | 39.3% (118/300) | 33.0% (99/300) | 0.0% (0/300) | 27.7% (83/300) | 3.7% (11/300) | 0.0% (0/600) | 67.0% (201/300) |

## Metric definitions v3: five outcomes (PROPOSED; escalation is never detection)

Shares of corrupted (detection, false acceptance) and correct (false rejection) observations. Human-resolved outcomes are **unavailable**: no human resolution records exist.

| Condition | EDR (automated) | False acceptance | False rejection | Escalation (corrupted) | Abstention | Invalid/failed | Verified share of acceptances | Human-resolved |
|---|---|---|---|---|---|---|---|---|
| A | 30.0% | 64.0% | 5.7% | 0.0% | 4.5% | 2.0% | 0.0% | unavailable |
| B | 30.3% | 68.3% | 0.3% | 0.0% | 0.7% | 0.0% | 0.0% | unavailable |
| C | 38.0% | 59.0% | 0.0% | 0.0% | 1.5% | 0.0% | 0.0% | unavailable |
| D | 40.7% | 54.7% | 6.0% | 0.0% | 2.3% | 2.0% | 0.0% | unavailable |
| D5 | 39.0% | 59.0% | 0.7% | 0.0% | 1.3% | 0.0% | 0.0% | unavailable |
| E | 62.0% | 38.0% | 0.0% | 0.0% | 0.0% | 0.0% | 12.3% | unavailable |
| F | 39.3% | 33.0% | 0.0% | 27.7% | 0.0% | 0.0% | 12.9% | unavailable |

### Joint misses on corrupted cases against three baselines (descriptive)

Mean pairwise excess of the observed joint-miss rate over B0 (marginal independence), B1 (difficulty-adjusted, leave-pair-out; primary) and B2 (cross-trial).

| Condition | Joint miss (obs.) | Excess over B0 | Excess over B1 | Excess over B2 | Mean phi |
|---|---|---|---|---|---|
| B | 0.548 | +0.138 | +0.009 | -0.003 | +0.599 |
| C | 0.477 | +0.091 | -0.011 | -0.003 | +0.388 |
| D5 | 0.478 | +0.149 | +0.011 | +0.003 | +0.608 |

## Paired comparisons (unit = case; cluster bootstrap CI; Holm-adjusted)

| Comparison | EDR a - b | 95% CI | FRR a - b | p (sign-flip) | p (Holm) | Cohen's h |
|---|---|---|---|---|---|---|
| B vs A | +0.003 | [-0.033, +0.040] | -0.053 | 1.0000 | 1.0000 | +0.01 |
| C vs B | +0.077 | [+0.010, +0.140] | -0.003 | 0.0272 | 0.0544 | +0.16 |
| D vs A (Delta_ind candidate) | +0.107 | [+0.050, +0.170] | +0.003 | 0.0008 | 0.0040 | +0.22 |
| D5 vs B (Delta_ind candidate) | +0.087 | [+0.037, +0.147] | +0.003 | 0.0018 | 0.0072 | +0.18 |
| E vs B (Delta_ind candidate) | +0.317 | [+0.223, +0.420] | -0.003 | 0.0001 | 0.0009 | +0.65 |
| E vs D5 | +0.230 | [+0.140, +0.320] | -0.007 | 0.0001 | 0.0009 | +0.46 |
| F vs A (Delta_ind candidate) | +0.093 | [+0.023, +0.163] | -0.057 | 0.0119 | 0.0357 | +0.20 |
| F vs E | -0.227 | [-0.293, -0.163] | +0.000 | 0.0001 | 0.0009 | -0.46 |
| B[unanimous_accept] vs B | +0.297 | [+0.233, +0.363] | +0.233 | 0.0001 | 0.0009 | +0.61 |

## Correlated failure (descriptive)

| Condition | Pair joint miss (obs.) | Expected if indep. | Ratio | All miss (obs.) | Expected if indep. |
|---|---|---|---|---|---|
| B | 0.548 | 0.410 | 1.34 | 0.387 | 0.1038 |
| C | 0.476 | 0.386 | 1.24 | 0.337 | 0.0942 |
| D5 | 0.478 | 0.329 | 1.45 | 0.323 | 0.0602 |

## How to read this

- Every number above comes from the mock simulator. Reviewer skill, error correlation and cost are **inputs** set in the config, so these results verify the pipeline and the metrics; they say nothing about real AI models and are not evidence for or against any hypothesis.
- The mock reviewers can only find errors through the same check families the verifier uses (plus a hedge-word heuristic), so Condition E's advantage on deterministically checkable errors is a property of the simulator. See `statistics.json` -> `stratified`.
- Escalations are a separate outcome under metric definitions v2 and are not counted as detection.

_Proposed Framework by Mariusz Swita. Supermind Oversight Lab — Independent Research Initiative._

_Copyright (c) 2026 Mariusz Swita. All original Project Supermind research frameworks, software, datasets, documentation and graphics in this repository are research and development by Mariusz Swita._
