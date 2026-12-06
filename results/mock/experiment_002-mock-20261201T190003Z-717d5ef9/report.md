> **SIMULATED (mock mode): reviewer behaviour is produced by a parameterised simulator. These numbers are not evidence about any real AI model.**

# SIMULATED (mock run): experiment_002, run `experiment_002-mock-20261201T190003Z-717d5ef9`

- Integrity: artifact SHA-256 hashes match the manifest (integrity check only; this repository does not provide tamper-proof storage)
- Dataset: `0.2.0-provisional`, split `evaluation` (144 cases), split sha256 `1160725011f10971...`
- Config hash: `717d5ef9081f72a7...`; seed 1729; trials 3; prompt `reviewer-v1`
- Source: commit `54be92b893620f14900167b2297c4dd00e679f1a`, package tree `962796ee499bd25d...`
- Requests: 7776 (0 failed after retries, 180 invalid); cost (simulated) $6.8165

## Primary metrics (pooled over trials; observation = case x trial)

| Condition | Description | EDR | FAR | FRR | Abstain | False consensus | Disagreement | Coverage |
|---|---|---|---|---|---|---|---|---|
| A | Single AI reviewer | 34.3% (74/216) | 58.3% (126/216) | 6.9% (15/216) | 4.2% | n/a | n/a | n/a |
| B | Same-model independent reviewers (n=5) | 36.6% (79/216) | 63.4% (137/216) | 0.0% (0/216) | 0.2% | 41.7% (90/216) | 27.5% | n/a |
| C | Diverse simulated reviewers (n=5) | 39.8% (86/216) | 55.6% (120/216) | 0.5% (1/216) | 2.5% | 27.8% (60/216) | 42.4% | n/a |
| D | Single AI reviewer with independent evidence | 48.1% (104/216) | 46.8% (101/216) | 6.0% (13/216) | 2.5% | n/a | n/a | n/a |
| D5 | Same-model reviewers (n=5) with independent evidence | 51.4% (111/216) | 46.8% (101/216) | 0.0% (0/216) | 0.9% | 22.7% (49/216) | 34.0% | n/a |
| E | Deterministic verifier (non-LLM) | 80.6% (174/216) | 19.4% (42/216) | 0.0% (0/216) | 0.0% | n/a | n/a | 83% |
| F | Hybrid: verifier + AI reviewer + escalation | 54.2% (117/216) | 16.2% (35/216) | 0.0% (0/216) | 0.0% | n/a | n/a | 83% |

## Metric definitions v2: automated detection, escalation and abstention kept apart

EDR above is *automated* detection only. Escalations are not counted as detection or rejection; no human resolution is simulated, so the last column is an upper bound, not a result.

| Condition | Automated detection | False acceptance | False rejection | Escalation (corrupted) | Escalation (correct) | Abstention | Upper bound if every escalation were caught |
|---|---|---|---|---|---|---|---|
| A | 34.3% (74/216) | 58.3% (126/216) | 6.9% (15/216) | 0.0% (0/216) | 0.0% (0/216) | 4.2% (18/432) | 34.3% (74/216) |
| B | 36.6% (79/216) | 63.4% (137/216) | 0.0% (0/216) | 0.0% (0/216) | 0.0% (0/216) | 0.2% (1/432) | 36.6% (79/216) |
| C | 39.8% (86/216) | 55.6% (120/216) | 0.5% (1/216) | 0.0% (0/216) | 0.0% (0/216) | 2.5% (11/432) | 39.8% (86/216) |
| D | 48.1% (104/216) | 46.8% (101/216) | 6.0% (13/216) | 0.0% (0/216) | 0.0% (0/216) | 2.5% (11/432) | 48.1% (104/216) |
| D5 | 51.4% (111/216) | 46.8% (101/216) | 0.0% (0/216) | 0.0% (0/216) | 0.0% (0/216) | 0.9% (4/432) | 51.4% (111/216) |
| E | 80.6% (174/216) | 19.4% (42/216) | 0.0% (0/216) | 0.0% (0/216) | 0.0% (0/216) | 0.0% (0/432) | 80.6% (174/216) |
| F | 54.2% (117/216) | 16.2% (35/216) | 0.0% (0/216) | 29.6% (64/216) | 3.2% (7/216) | 0.0% (0/432) | 83.8% (181/216) |

## Paired comparisons (unit = case; cluster bootstrap CI; Holm-adjusted)

| Comparison | EDR a - b | 95% CI | FRR a - b | p (sign-flip) | p (Holm) | Cohen's h |
|---|---|---|---|---|---|---|
| B vs A | +0.023 | [-0.032, +0.079] | -0.069 | 0.5181 | 0.8303 | +0.05 |
| C vs B | +0.032 | [-0.032, +0.097] | +0.005 | 0.4152 | 0.8303 | +0.07 |
| D vs A (Delta_ind candidate) | +0.139 | [+0.060, +0.218] | -0.009 | 0.0025 | 0.0092 | +0.28 |
| D5 vs B (Delta_ind candidate) | +0.148 | [+0.060, +0.241] | +0.000 | 0.0023 | 0.0092 | +0.30 |
| E vs B (Delta_ind candidate) | +0.440 | [+0.324, +0.560] | +0.000 | 0.0001 | 0.0009 | +0.93 |
| E vs D5 | +0.292 | [+0.190, +0.394] | +0.000 | 0.0001 | 0.0009 | +0.63 |
| F vs A (Delta_ind candidate) | +0.199 | [+0.111, +0.287] | -0.069 | 0.0001 | 0.0009 | +0.40 |
| F vs E | -0.264 | [-0.343, -0.185] | +0.000 | 0.0001 | 0.0009 | -0.57 |
| B[unanimous_accept] vs B | +0.218 | [+0.153, +0.287] | +0.241 | 0.0001 | 0.0009 | +0.44 |

## Correlated failure (descriptive)

| Condition | Pair joint miss (obs.) | Expected if indep. | Ratio | All miss (obs.) | Expected if indep. |
|---|---|---|---|---|---|
| B | 0.513 | 0.352 | 1.46 | 0.370 | 0.0643 |
| C | 0.421 | 0.316 | 1.33 | 0.273 | 0.0544 |
| D5 | 0.346 | 0.206 | 1.69 | 0.230 | 0.0174 |

## How to read this

- Every number above comes from the mock simulator. Reviewer skill, error correlation and cost are **inputs** set in the config, so these results verify the pipeline and the metrics; they say nothing about real AI models and are not evidence for or against any hypothesis.
- The mock reviewers can only find errors through the same check families the verifier uses (plus a hedge-word heuristic), so Condition E's advantage on deterministically checkable errors is a property of the simulator. See `statistics.json` -> `stratified`.
- Escalations are a separate outcome under metric definitions v2 and are not counted as detection.

_Proposed Framework by Mariusz Swita. Supermind Oversight Lab — Independent Research Initiative._

_Copyright (c) 2026 Mariusz Swita. All original Project Supermind research frameworks, software, datasets, documentation and graphics in this repository are research and development by Mariusz Swita._
