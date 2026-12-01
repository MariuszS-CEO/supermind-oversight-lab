# Experiment 001 — Correlated Oversight Failure

Config: [`configs/experiment_001.json`](../../configs/experiment_001.json) ·
Protocol: [`docs/research_protocol.md`](../../docs/research_protocol.md) ·
Prompt: `reviewer-v1` in [`oversight_lab/reviewers.py`](../../oversight_lab/reviewers.py)

## Recorded runs

| Run | Mode | Dataset split | Trials | Status |
|---|---|---|---|---|
| see [`results/mock/`](../../results/mock) | **SIMULATED** (mock) | evaluation (120 cases) | 3 | completed, reproducible bit for bit |
| none | live | | | not run; requires founder approval |

## What the mock run can and cannot tell us

| Hypothesis | Can mock mode test it? | Why |
|---|---|---|
| H1 same-model correlated failure | No | correlation is the simulator's `rho_family` input |
| H2 consensus is not correctness | No | consensus behaviour follows from simulator inputs |
| H3 independent evidence helps | No | the simulator can only use checks the evidence enables, so the effect is built in |
| H4 diversity reduces but does not remove correlation | No | `rho_common` and per-family latents are inputs |
| H5 deterministic validation is stronger for testable claims | No | rule coverage is a property of the synthetic dataset |
| H6 more reviewers add cost without proportional gains | No | cost and latency are simulated |

What mock mode **does** show: the pipeline executes every condition; the scoring engine
handles every outcome type, including abstentions, invalid outputs and failures; metrics
recover the correlation structure the simulator was given (pairwise miss ratio 1.64 for five
same-family reviewers vs 1.23 for five different families); every artifact is recorded and
reproducible; and simulated output is labelled as such everywhere.

## Running it

```bash
oversight-lab run --config configs/experiment_001.json --figures figures
```

For live mode, copy the config, set `"mode": "live"`, prepare `configs/providers.json` from
the example, run `oversight-lab estimate`, and follow the protocol.
