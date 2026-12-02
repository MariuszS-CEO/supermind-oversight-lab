# Experiment 001 — Correlated Oversight Failure

Config: [`configs/experiment_001.json`](../../configs/experiment_001.json) ·
Protocol: [`docs/research_protocol.md`](../../docs/research_protocol.md) ·
Prompt: `reviewer-v1` in [`oversight_lab/reviewers.py`](../../oversight_lab/reviewers.py)

## Recorded runs

| Run | Mode | Dataset split | Trials | Status |
|---|---|---|---|---|
| [`experiment_001-mock-20261201T165841Z-c8fd91c9`](../../results/mock/experiment_001-mock-20261201T165841Z-c8fd91c9) | **SIMULATED** (mock) | evaluation (120 cases) | 3 | completed; regenerated in 0.1.1 under the same id; reproducible bit for bit on CPython 3.11 to 3.13 |
| none | live | | | not run; requires founder approval |

The recorded run uses dataset `0.1.0-pilot` and metric definitions v1 (escalation scored as
rejection). Its rates are kept as historical values. Experiment 002 repeats the design on
dataset 0.2 with escalation separated; see [docs/phase1_2_report.md](../../docs/phase1_2_report.md).

## What the mock run can and cannot tell us

| Hypothesis | Can mock mode test it? | Why |
|---|---|---|
| H1 same-model correlated failure | No | correlation is the simulator's `rho_family` input |
| H2 consensus is not correctness | No | consensus behaviour follows from simulator inputs |
| H3 independent evidence helps | No | the simulator can only use checks the evidence enables, so the effect is built in. The recorded D - A difference (+9.4 points, Holm p 0.28) and its per-domain pattern are within simulator noise ([diagnostics](../../docs/phase1_1_diagnostics.md)) |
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

For live mode (not yet authorised; no live API has been called), copy the config, set
`"mode": "live"`, prepare `configs/providers.json` from the example with real prices, run
`oversight-lab estimate`, and follow the protocol. A live run also needs
`SOL_LIVE_AUTHORIZED=yes` and `--authorize-live`, and is refused on CI runners.
