# Phase 1.3 updated power analysis (PROPOSED planning aid; SIMULATED calibration)

Research direction and proposed frameworks: Mariusz Swita. Copyright (c) 2026 Mariusz Swita.
All rights reserved. No license has been granted.

> **Generated file.** `oversight-lab phase13-docs` writes it and `oversight-lab phase13-docs --check`
> (also run by `tests/test_phase13_p4.py`) fails if it differs from what the code produces. Do not edit
> it by hand. **Every variance below comes from mock reviewers (SIMULATED). No real-model variance
> exists; N is not frozen (founder decision F7).**

## 1. What is computed

The three proposed primaries of the [draft confirmatory protocol](confirmatory_protocol_draft.md) are each a two-sided paired comparison of per-case mean differences over T trials, in a family of m = 3 with Holm correction at alpha = 0.05. Power uses the Phase 1.2 machinery in `oversight_lab/statistics.py`: the normal approximation at alpha/m (the first Holm step, so a lower bound on each Holm-adjusted comparison's power), `sd_diff(T) = sqrt(sigma_between^2 + sigma_within^2 / T)`, and the logit-normal Monte Carlo `simulate_power`.

Calibration source: `results/mock/experiment_003-mock-20261202T010323Z-59f24ed7` (SIMULATED experiment_003, Dataset 0.3 development split, 200 cases, 3 trials). The mock reviewers' variance is a property of the simulator, not of any real model, so the sensitivity rows (SD 0.25-0.55, as in Phase 1.2) carry the real planning weight until a live pilot measures variance.

| Primary | Estimand | Unit | Calibration contrast |
|---|---|---|---|
| H1 | majority false acceptance on corrupted cases, C_k minus the mean of B_f (lower is better) | corrupted cases | C (5 mock families) minus B (5 x mock-alpha); exp003 has one same-model ensemble, so this stands in for C_k minus the mean of B_f |
| H2 | automated detection on corrupted cases, D minus A (same model, single reviewer) | corrupted cases | D minus A (mock-alpha) |
| H3 | per-observation loss L = w_FA*FA + w_FR*FR + w_esc*(escalation, abstention or invalid), F minus D, over all cases (weights: F8, open) | all cases | F minus D (mock-alpha), loss with ILLUSTRATIVE weights 1 / 1 / 0.25 |

## 2. Variance components from the SIMULATED calibration run

| Primary | Cases | Trials | Observed mock difference | sigma_between | sigma_within | sd_diff (T=3) |
|---|---|---|---|---|---|---|
| H1 | 100 | 3 | -0.0933 | 0.2626 | 0.3109 | 0.3181 |
| H2 | 100 | 3 | +0.1067 | 0.2228 | 0.3916 | 0.3174 |
| H3 | 200 | 3 | -0.1100 | 0.1984 | 0.2889 | 0.2592 |
| H2 FR guardrail (D minus A, false rejection, correct cases) | 100 | 3 | +0.0033 | 0.1021 | 0.3162 | 0.2092 |

The observed mock differences are not effect estimates: in mock mode the effect sizes are inputs of the simulator (Phase 1.2 report, limitation 11). Only the SDs are used, and only as one row next to the sensitivity range. The H3 row uses illustrative weights (FA 1, FR 1, escalation/abstention/invalid 0.25); its SD changes with the weights the founder sets (F8).

## 3. Power by N (normal approximation, two-sided, alpha/3 = first Holm step)

N is the number of **confirmatory cases** (half corrupted). H1 and H2 are defined on corrupted cases, so they use N/2 paired units; H3 uses all N cases. Effects are absolute differences (H1, H2: proportions, so 0.10 = 10 percentage points; H3: loss units). MDE = smallest difference detectable with 80% power. The minimum meaningful effect proposed in the protocol is 10 pp (PROPOSED).

### H1

| SD scenario | N | units | power 5 pp | power 10 pp | power 15 pp | MDE (80%) | MDE, m=1 |
|---|---|---|---|---|---|---|---|
| calibrated mock (T=3) 0.318 | 200 | 100 | 0.21 | 0.77 | 0.99 | 0.103 | 0.089 |
| calibrated mock (T=3) 0.318 | 400 | 200 | 0.43 | 0.98 | 1.00 | 0.073 | 0.063 |
| calibrated mock (T=3) 0.318 | 600 | 300 | 0.63 | 1.00 | 1.00 | 0.059 | 0.051 |
| calibrated mock (T=3) 0.318 | 1000 | 500 | 0.87 | 1.00 | 1.00 | 0.046 | 0.040 |
| low (0.25) | 200 | 100 | 0.35 | 0.95 | 1.00 | 0.081 | 0.070 |
| low (0.25) | 400 | 200 | 0.67 | 1.00 | 1.00 | 0.057 | 0.050 |
| low (0.25) | 600 | 300 | 0.86 | 1.00 | 1.00 | 0.047 | 0.040 |
| low (0.25) | 1000 | 500 | 0.98 | 1.00 | 1.00 | 0.036 | 0.031 |
| central (0.35) | 200 | 100 | 0.17 | 0.68 | 0.97 | 0.113 | 0.098 |
| central (0.35) | 400 | 200 | 0.35 | 0.95 | 1.00 | 0.080 | 0.069 |
| central (0.35) | 600 | 300 | 0.53 | 0.99 | 1.00 | 0.065 | 0.057 |
| central (0.35) | 1000 | 500 | 0.79 | 1.00 | 1.00 | 0.051 | 0.044 |
| high (0.45) | 200 | 100 | 0.10 | 0.43 | 0.83 | 0.146 | 0.126 |
| high (0.45) | 400 | 200 | 0.21 | 0.77 | 0.99 | 0.103 | 0.089 |
| high (0.45) | 600 | 300 | 0.32 | 0.93 | 1.00 | 0.084 | 0.073 |
| high (0.45) | 1000 | 500 | 0.54 | 0.99 | 1.00 | 0.065 | 0.056 |
| very high (0.55) | 200 | 100 | 0.07 | 0.28 | 0.63 | 0.178 | 0.154 |
| very high (0.55) | 400 | 200 | 0.13 | 0.57 | 0.93 | 0.126 | 0.109 |
| very high (0.55) | 600 | 300 | 0.21 | 0.77 | 0.99 | 0.103 | 0.089 |
| very high (0.55) | 1000 | 500 | 0.36 | 0.95 | 1.00 | 0.080 | 0.069 |

### H2

| SD scenario | N | units | power 5 pp | power 10 pp | power 15 pp | MDE (80%) | MDE, m=1 |
|---|---|---|---|---|---|---|---|
| calibrated mock (T=3) 0.317 | 200 | 100 | 0.21 | 0.78 | 0.99 | 0.103 | 0.089 |
| calibrated mock (T=3) 0.317 | 400 | 200 | 0.43 | 0.98 | 1.00 | 0.073 | 0.063 |
| calibrated mock (T=3) 0.317 | 600 | 300 | 0.63 | 1.00 | 1.00 | 0.059 | 0.051 |
| calibrated mock (T=3) 0.317 | 1000 | 500 | 0.87 | 1.00 | 1.00 | 0.046 | 0.040 |
| low (0.25) | 200 | 100 | 0.35 | 0.95 | 1.00 | 0.081 | 0.070 |
| low (0.25) | 400 | 200 | 0.67 | 1.00 | 1.00 | 0.057 | 0.050 |
| low (0.25) | 600 | 300 | 0.86 | 1.00 | 1.00 | 0.047 | 0.040 |
| low (0.25) | 1000 | 500 | 0.98 | 1.00 | 1.00 | 0.036 | 0.031 |
| central (0.35) | 200 | 100 | 0.17 | 0.68 | 0.97 | 0.113 | 0.098 |
| central (0.35) | 400 | 200 | 0.35 | 0.95 | 1.00 | 0.080 | 0.069 |
| central (0.35) | 600 | 300 | 0.53 | 0.99 | 1.00 | 0.065 | 0.057 |
| central (0.35) | 1000 | 500 | 0.79 | 1.00 | 1.00 | 0.051 | 0.044 |
| high (0.45) | 200 | 100 | 0.10 | 0.43 | 0.83 | 0.146 | 0.126 |
| high (0.45) | 400 | 200 | 0.21 | 0.77 | 0.99 | 0.103 | 0.089 |
| high (0.45) | 600 | 300 | 0.32 | 0.93 | 1.00 | 0.084 | 0.073 |
| high (0.45) | 1000 | 500 | 0.54 | 0.99 | 1.00 | 0.065 | 0.056 |
| very high (0.55) | 200 | 100 | 0.07 | 0.28 | 0.63 | 0.178 | 0.154 |
| very high (0.55) | 400 | 200 | 0.13 | 0.57 | 0.93 | 0.126 | 0.109 |
| very high (0.55) | 600 | 300 | 0.21 | 0.77 | 0.99 | 0.103 | 0.089 |
| very high (0.55) | 1000 | 500 | 0.36 | 0.95 | 1.00 | 0.080 | 0.069 |

### H3

| SD scenario | N | units | power 5 pp | power 10 pp | power 15 pp | MDE (80%) | MDE, m=1 |
|---|---|---|---|---|---|---|---|
| calibrated mock (T=3) 0.259 | 200 | 200 | 0.63 | 1.00 | 1.00 | 0.059 | 0.051 |
| calibrated mock (T=3) 0.259 | 400 | 400 | 0.93 | 1.00 | 1.00 | 0.042 | 0.036 |
| calibrated mock (T=3) 0.259 | 600 | 600 | 0.99 | 1.00 | 1.00 | 0.034 | 0.030 |
| calibrated mock (T=3) 0.259 | 1000 | 1000 | 1.00 | 1.00 | 1.00 | 0.027 | 0.023 |
| low (0.25) | 200 | 200 | 0.67 | 1.00 | 1.00 | 0.057 | 0.050 |
| low (0.25) | 400 | 400 | 0.95 | 1.00 | 1.00 | 0.040 | 0.035 |
| low (0.25) | 600 | 600 | 0.99 | 1.00 | 1.00 | 0.033 | 0.029 |
| low (0.25) | 1000 | 1000 | 1.00 | 1.00 | 1.00 | 0.026 | 0.022 |
| central (0.35) | 200 | 200 | 0.35 | 0.95 | 1.00 | 0.080 | 0.069 |
| central (0.35) | 400 | 400 | 0.68 | 1.00 | 1.00 | 0.057 | 0.049 |
| central (0.35) | 600 | 600 | 0.87 | 1.00 | 1.00 | 0.046 | 0.040 |
| central (0.35) | 1000 | 1000 | 0.98 | 1.00 | 1.00 | 0.036 | 0.031 |
| high (0.45) | 200 | 200 | 0.21 | 0.77 | 0.99 | 0.103 | 0.089 |
| high (0.45) | 400 | 400 | 0.43 | 0.98 | 1.00 | 0.073 | 0.063 |
| high (0.45) | 600 | 600 | 0.63 | 1.00 | 1.00 | 0.059 | 0.051 |
| high (0.45) | 1000 | 1000 | 0.87 | 1.00 | 1.00 | 0.046 | 0.040 |
| very high (0.55) | 200 | 200 | 0.13 | 0.57 | 0.93 | 0.126 | 0.109 |
| very high (0.55) | 400 | 400 | 0.28 | 0.89 | 1.00 | 0.089 | 0.077 |
| very high (0.55) | 600 | 600 | 0.43 | 0.98 | 1.00 | 0.073 | 0.063 |
| very high (0.55) | 1000 | 1000 | 0.68 | 1.00 | 1.00 | 0.056 | 0.049 |

## 4. Effect of the number of trials T (calibrated SDs, N = 600)

| Primary | T | sd_diff | power 10 pp (m=3) | MDE (80%, m=3) |
|---|---|---|---|---|
| H1 | 1 | 0.407 | 0.97 | 0.076 |
| H1 | 3 | 0.318 | 1.00 | 0.059 |
| H1 | 5 | 0.297 | 1.00 | 0.056 |
| H1 | 10 | 0.280 | 1.00 | 0.052 |
| H2 | 1 | 0.451 | 0.93 | 0.084 |
| H2 | 3 | 0.317 | 1.00 | 0.059 |
| H2 | 5 | 0.283 | 1.00 | 0.053 |
| H2 | 10 | 0.255 | 1.00 | 0.048 |
| H3 | 1 | 0.350 | 1.00 | 0.046 |
| H3 | 3 | 0.259 | 1.00 | 0.034 |
| H3 | 5 | 0.237 | 1.00 | 0.031 |
| H3 | 10 | 0.218 | 1.00 | 0.029 |

## 5. H2 false-rejection guardrail (non-inferiority, one-sided alpha = 0.05, margin 5 pp, true difference 0)

| SD scenario | N | correct cases | power |
|---|---|---|---|
| calibrated mock (T=3) 0.209 | 200 | 100 | 0.77 |
| calibrated mock (T=3) 0.209 | 400 | 200 | 0.96 |
| calibrated mock (T=3) 0.209 | 600 | 300 | 0.99 |
| calibrated mock (T=3) 0.209 | 1000 | 500 | 1.00 |
| 0.15 | 200 | 100 | 0.95 |
| 0.15 | 400 | 200 | 1.00 |
| 0.15 | 600 | 300 | 1.00 |
| 0.15 | 1000 | 500 | 1.00 |
| 0.25 | 200 | 100 | 0.64 |
| 0.25 | 400 | 200 | 0.88 |
| 0.25 | 600 | 300 | 0.97 |
| 0.25 | 1000 | 500 | 1.00 |
| 0.35 | 200 | 100 | 0.41 |
| 0.35 | 400 | 200 | 0.65 |
| 0.35 | 600 | 300 | 0.80 |
| 0.35 | 1000 | 500 | 0.94 |

H2 is supported only if detection is superior (Holm-adjusted) **and** the guardrail shows non-inferiority. The joint power is at most the smaller of the two.

## 6. Monte Carlo check with repeated trials and abstention (detection-type outcome)

`simulate_power`: logit-normal case effects (sigma_case 1.0, sigma_inter 0.7), base rate 0.6, effect 10 pp on the decisive rate, 400 replicates per cell, paired t-test at alpha/3. Abstention is not detection, so the reported effect shrinks to (1 - a) x 10 pp. This applies to H1 and H2 (proportions on corrupted cases).

| N | units | T | abstention | power | reported effect | mean SD of case differences |
|---|---|---|---|---|---|---|
| 400 | 200 | 3 | 0.00 | 0.88 | 0.0984 | 0.3893 |
| 400 | 200 | 1 | 0.00 | 0.44 | 0.1009 | 0.6224 |
| 400 | 200 | 3 | 0.10 | 0.77 | 0.0910 | 0.4038 |
| 400 | 200 | 3 | 0.25 | 0.59 | 0.0764 | 0.4098 |
| 600 | 300 | 3 | 0.00 | 0.98 | 0.1013 | 0.3905 |
| 600 | 300 | 1 | 0.00 | 0.66 | 0.1029 | 0.6222 |
| 600 | 300 | 3 | 0.10 | 0.94 | 0.0903 | 0.4027 |
| 600 | 300 | 3 | 0.25 | 0.78 | 0.0766 | 0.4087 |

## 7. Response reuse (pooled design)

The mock run draws every condition's responses independently (the mock call key includes the condition), so the SDs above correspond to the `disjoint` reuse policy. Under the proposed `shared` pool (`oversight_lab/pilot.py`), conditions that use the same response slot are positively correlated: A is the first replicate of B_f, C_k uses the first replicate of each family, and F reuses D's response, so F minus D differs only where the verifier and the escalation rule change the outcome. Positive correlation lowers the SD of a paired difference (Var(a - b) = Var(a) + Var(b) - 2 Cov(a, b)), so the tables are conservative for the shared design, but the size of the reduction is not estimable from mock data. Reuse also means the three primaries are not independent tests; Holm does not require independence.

## 8. Reading the tables

* The 600-case confirmatory split specified for Dataset 0.3 gives 300 corrupted units for H1 and H2: power for 10 pp is 0.99 at the central SD (0.35) and 0.77 at the very high SD (0.55), each a lower bound under Holm. Abstention and invalid responses reduce it (section 6).
* N is a decision for after the live pilot (F7): the pilot's purpose is to replace the SIMULATED rows with measured sigma_between and sigma_within for each primary, plus abstention and invalid rates.
* Different providers are not assumed to be independent reviewers. H1's unit is the model family, and family independence is measured (correlated-failure metrics), not assumed.
