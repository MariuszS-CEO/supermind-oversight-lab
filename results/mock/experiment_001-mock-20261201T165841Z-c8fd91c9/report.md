> **SIMULATED (mock mode): reviewer behaviour is produced by a parameterised simulator. These numbers are not evidence about any real AI model.**

# SIMULATED (mock run): experiment_001, run `experiment_001-mock-20261201T165841Z-c8fd91c9`

- Integrity: artifact SHA-256 hashes match the manifest (integrity check only; this repository does not provide tamper-proof storage)
- Dataset: `0.1.0-pilot`, split `evaluation` (120 cases), split sha256 `2e4b496e85584e53...`
- Config hash: `c8fd91c917b87135...`; seed 1729; trials 3; prompt `reviewer-v1`
- Source: commit `not-a-git-checkout`, package tree `df9b07d706856178...`
- Requests: 6480 (0 failed after retries, 125 invalid); cost (simulated) $5.2796

## Primary metrics (pooled over trials; observation = case x trial)

| Condition | Description | EDR | FAR | FRR | Abstain | False consensus | Disagreement | Coverage |
|---|---|---|---|---|---|---|---|---|
| A | Single AI reviewer | 46.7% (84/180) | 48.9% (88/180) | 6.1% (11/180) | 3.1% | n/a | n/a | n/a |
| B | Same-model independent reviewers (n=5) | 50.0% (90/180) | 48.3% (87/180) | 0.0% (0/180) | 1.1% | 29.4% (53/180) | 33.1% | n/a |
| C | Diverse simulated reviewers (n=5) | 44.4% (80/180) | 45.0% (81/180) | 0.6% (1/180) | 5.3% | 17.8% (32/180) | 48.9% | n/a |
| D | Single AI reviewer with independent evidence | 56.1% (101/180) | 40.6% (73/180) | 5.6% (10/180) | 2.8% | n/a | n/a | n/a |
| D5 | Same-model reviewers (n=5) with independent evidence | 56.1% (101/180) | 40.6% (73/180) | 0.0% (0/180) | 1.9% | 17.2% (31/180) | 33.1% | n/a |
| E | Deterministic verifier (non-LLM) | 86.7% (156/180) | 13.3% (24/180) | 0.0% (0/180) | 0.0% | n/a | n/a | 83% |
| F | Hybrid: verifier + AI reviewer + escalation | 90.0% (162/180) | 10.0% (18/180) | 4.4% (8/180) | 0.0% | n/a | n/a | 83% |

## Paired comparisons (unit = case; cluster bootstrap CI; Holm-adjusted)

| Comparison | EDR a - b | 95% CI | FRR a - b | p (sign-flip) | p (Holm) | Cohen's h |
|---|---|---|---|---|---|---|
| B vs A | +0.033 | [-0.039, +0.094] | -0.061 | 0.4279 | 0.8559 | +0.07 |
| C vs B | -0.056 | [-0.156, +0.039] | +0.006 | 0.3070 | 0.8559 | -0.11 |
| D vs A (Delta_ind candidate) | +0.094 | [+0.006, +0.189] | -0.006 | 0.0560 | 0.2799 | +0.19 |
| D5 vs B (Delta_ind candidate) | +0.061 | [-0.022, +0.156] | +0.000 | 0.2140 | 0.8559 | +0.12 |
| E vs B (Delta_ind candidate) | +0.367 | [+0.244, +0.494] | +0.000 | 0.0001 | 0.0009 | +0.82 |
| E vs D5 | +0.306 | [+0.189, +0.428] | +0.000 | 0.0001 | 0.0009 | +0.70 |
| F vs A (Delta_ind candidate) | +0.433 | [+0.322, +0.550] | -0.017 | 0.0001 | 0.0009 | +0.99 |
| F vs E | +0.033 | [+0.000, +0.078] | +0.044 | 0.2491 | 0.8559 | +0.10 |
| B[unanimous_accept] vs B | +0.206 | [+0.139, +0.272] | +0.283 | 0.0001 | 0.0009 | +0.42 |

## Correlated failure (descriptive)

| Condition | Pair joint miss (obs.) | Expected if indep. | Ratio | All miss (obs.) | Expected if indep. |
|---|---|---|---|---|---|
| B | 0.401 | 0.244 | 1.64 | 0.291 | 0.0336 |
| C | 0.325 | 0.267 | 1.23 | 0.189 | 0.0390 |
| D5 | 0.281 | 0.155 | 1.82 | 0.157 | 0.0069 |

## How to read this

- Every number above comes from the mock simulator. Reviewer skill, error correlation and cost are **inputs** set in the config, so these results verify the pipeline and the metrics; they say nothing about real AI models.
- Condition E's advantage is partly built in: the dataset was constructed so that most errors are checkable by rules. Its misses are the statement and summary claims no rule covers.
- Escalations in F are scored as rejections in the primary analysis. They stand for work handed to a human, which Phase 1 does not perform. See `statistics.json` -> `sensitivity`.

_Proposed Framework by Mariusz Swita. Supermind Oversight Lab — Independent Research Initiative._

_Copyright (c) 2026 Mariusz Swita. All original Project Supermind research frameworks, software, datasets, documentation and graphics in this repository are research and development by Mariusz Swita._
