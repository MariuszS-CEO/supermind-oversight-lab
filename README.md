# Supermind Oversight Lab

An experimental platform for studying whether AI-assisted oversight provides genuinely
independent verification, or mainly adds confidence to conclusions that may be wrong.

**Research direction and proposed frameworks: Mariusz Swita**
Supermind Oversight Lab — Independent Research Initiative

> **Status: Phase 1, experimental development.** The pipeline runs end to end in
> **mock mode only**. Every result in this repository is **SIMULATED**: reviewer behaviour
> comes from a parameterised simulator, so the numbers check the software and the metrics,
> not real AI models. No live model experiments have been run. No human-participant data
> exists. No software license has been selected yet (see [RESEARCH.md](RESEARCH.md#decisions-requiring-founder-approval)).

## Research question

When one AI system checks another, do more reviewers, different models, extra evidence or
rule-based checks find more errors? Or can shared dependencies make several reviewers miss
the same error and agree, so that agreement looks like confirmation?

The two frameworks under investigation, the **Intelligence Dependency Threshold (IDT)** and
the **Oversight Independence Margin (OIM)**, were proposed by Mariusz Swita in
[*Who Decides What AI Learns?*](https://medium.com/@switamariusz/who-decides-what-ai-learns-0b20b0cfe9dd).
They are **proposed research constructs, not established or validated theories**. This lab
exists to find out whether they can be measured and whether they are useful. They overlap
with existing work on scalable oversight, automation bias, LLM-as-a-judge reliability and
common-mode failure; see [docs/literature.md](docs/literature.md).

## What Phase 1 delivers

| Deliverable | Where |
|---|---|
| 200-case synthetic pilot dataset (4 domains x 50, 25 correct / 25 corrupted each), seed-reproducible, development and held-out evaluation splits | [`datasets/`](datasets), [`oversight_lab/dataset_generator.py`](oversight_lab/dataset_generator.py) |
| Controlled error injection, 12 error classes, obvious and subtle variants, each corruption validated against ground truth | [`oversight_lab/error_injection.py`](oversight_lab/error_injection.py) |
| Conditions A-F (plus D5, a 5-reviewer evidence control) with a strict reviewer information boundary | [`oversight_lab/experiment.py`](oversight_lab/experiment.py), [`oversight_lab/schemas.py`](oversight_lab/schemas.py) |
| Deterministic non-LLM verifier (Condition E) that works only from authorised evidence | [`oversight_lab/independent_verifier.py`](oversight_lab/independent_verifier.py) |
| Independent scoring engine (ground truth, never a model, decides correctness) | [`oversight_lab/scoring.py`](oversight_lab/scoring.py) |
| Metrics, calibration, correlated-failure analysis, case-clustered statistics | [`oversight_lab/metrics.py`](oversight_lab/metrics.py), [`oversight_lab/statistics.py`](oversight_lab/statistics.py) |
| Provider-neutral adapters: mock simulator; live OpenAI-compatible and Anthropic Messages adapters with cost ceilings, checkpointing and emergency stop | [`oversight_lab/providers/`](oversight_lab/providers) |
| CLI runner, JSON and Markdown reports, figures, research dashboard | [`oversight_lab/cli.py`](oversight_lab/cli.py), [`dashboard/app.py`](dashboard/app.py) |
| One recorded, reproducible mock run | [`results/mock/`](results/mock) |

## Quick start

Python 3.11 or newer.

```bash
git clone https://github.com/MariuszS-CEO/supermind-oversight-lab.git
cd supermind-oversight-lab
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev,dashboard]"

oversight-lab generate-dataset --check   # regenerate with seed 20261201 and compare hashes
oversight-lab validate-dataset           # every corruption really changes correctness
oversight-lab run --figures figures      # mock experiment_001 -> results/mock/<run_id>/
oversight-lab reproduce --run results/mock/<run_id>   # re-run, compare content hashes
oversight-lab list-runs
pytest
```

Dashboard on the recorded run:

```bash
streamlit run dashboard/app.py --theme.base dark -- --run results/mock/<run_id>
# or: scripts/run_dashboard.sh
```

`scripts/reproduce_phase1.sh` runs every Phase 1 acceptance check in one go.

## Mock mode and live mode

| | Mock mode (default) | Live research mode |
|---|---|---|
| Reviewer | `MockProvider`: a seeded simulator whose skill, error correlation, abstention, invalid output, failures, latency and price are config inputs | Real model APIs through `openai_compatible` (OpenAI, Google Gemini compatibility endpoint, xAI, local open-weight servers) or `anthropic_messages` |
| Labelling | `"simulated": true`, `"label": "SIMULATED"` in every manifest, metrics and statistics file; banner in CLI, report and dashboard; every figure title starts with "SIMULATED" | `"label": "LIVE"` |
| Output path | `results/mock/<run_id>/` | `results/live/<run_id>/` (git-ignored until reviewed). A live run can never overwrite a mock run |
| Starting it | `oversight-lab run` | config `"mode": "live"`, a filled-in providers file with real prices, `SOL_LIVE_AUTHORIZED=yes`, and `--authorize-live`. `oversight-lab estimate` prints an upper-bound cost first; the run is refused if it exceeds `max_cost_usd` or `max_requests` |
| Safety controls | n/a | cost and request ceilings, timeout, bounded retries with back-off, 429 handling, pacing, checkpoint and `--resume`, emergency stop (`STOP` file, `SOL_EMERGENCY_STOP=1` or Ctrl-C) |

Mock results cannot be presented as evidence of AI model behaviour. In mock mode the
correlation between reviewers is an input of the simulator, so hypotheses H1 and H4 are
**encoded, not tested**.

## Experiment 001: Correlated Oversight Failure

Evaluated on the 120-case held-out evaluation split, 3 trials, seed 1729.

| Condition | Reviewers | Evidence | Decision |
|---|---|---|---|
| A | 1 x model alpha | primary | single verdict |
| B | 5 x model alpha, independent calls | primary | majority (also any-reject and confidence-weighted) |
| C | 5 different models (alpha ... epsilon) | primary | majority (same alternatives) |
| D | 1 x model alpha | primary + independent | single verdict |
| D5 | 5 x model alpha | primary + independent | majority; separates the evidence effect from reviewer count |
| E | deterministic verifier, no model | primary + independent | executable rules |
| F | verifier + 1 x model alpha | primary + independent | escalate on disagreement |

### Recorded mock run (SIMULATED)

Run [`results/mock/experiment_001-mock-20261201T165841Z-c8fd91c9`](results/mock/experiment_001-mock-20261201T165841Z-c8fd91c9) (report: `report.md` in that folder).
Observation = case x trial; 180 corrupted observations per condition.

| Condition | EDR | FAR | FRR | False consensus |
|---|---|---|---|---|
| A | 46.7% | 48.9% | 6.1% | n/a |
| B | 50.0% | 48.3% | 0.0% | 29.4% (53/180) |
| C | 44.4% | 45.0% | 0.6% | 17.8% (32/180) |
| D | 56.1% | 40.6% | 5.6% | n/a |
| D5 | 56.1% | 40.6% | 0.0% | 17.2% (31/180) |
| E | 86.7% | 13.3% | 0.0% | n/a |
| F | 90.0% | 10.0% | 4.4% | n/a (19.2% escalated) |

These are **simulated** values. They show that the pipeline produces, records and analyses
what it should, and that the correlated-failure metric recovers the correlation the
simulator was given (B's five same-family reviewers all miss 29.1% of corrupted
observations against 3.4% expected under independence). They are not findings about real
models. Condition E's lead is largely built into the dataset, which was constructed so that
most errors can be checked by rules; see [LIMITATIONS.md](LIMITATIONS.md).

![SIMULATED detection rates](figures/exp001_mock_detection_rates.png)
![SIMULATED correlated failure](figures/exp001_mock_correlated_failure.png)

Dashboard on the recorded mock run:

![Dashboard overview, SIMULATED run](docs/dashboard_overview.png)
![Dashboard agreement and correlation view, SIMULATED run](docs/dashboard_correlation.png)
![Dashboard case inspection, SIMULATED run](docs/dashboard_case_inspection.png)

## Repository layout

```
configs/            experiment_001.json (mock), providers.example.json (live template)
datasets/           development/, evaluation/ (JSONL), schemas/, MANIFEST.json (hashes, leakage audit)
oversight_lab/      research engine (provider-independent) and providers/
experiments/        experiment_001 protocol
results/mock/       recorded simulated run (immutable)
figures/            figures for the recorded run, all labelled SIMULATED
dashboard/          Streamlit research dashboard
scripts/            acceptance checks, dashboard launcher
tests/              unit and integration tests
docs/               IDT, OIM, architecture and critical review, protocol, reproducibility, literature
```

## Documentation

- [RESEARCH.md](RESEARCH.md): research programme, hypotheses, portfolio review, phased plan, acceptance criteria, decisions needing founder approval
- [METHODOLOGY.md](METHODOLOGY.md): dataset, error injection, conditions, scoring, metrics, statistics
- [LIMITATIONS.md](LIMITATIONS.md): what this work cannot show
- [docs/architecture.md](docs/architecture.md): design and a critical review of weaknesses, confounds and leakage risks
- [docs/IDT.md](docs/IDT.md), [docs/OIM.md](docs/OIM.md): the proposed frameworks and how they might be operationalised
- [docs/research_protocol.md](docs/research_protocol.md): Experiment 001 protocol and the outline for human-participant work
- [docs/reproducibility.md](docs/reproducibility.md): what is recorded and how to reproduce it
- [docs/literature.md](docs/literature.md): verified references and overlapping concepts

## Citation and attribution

Research direction and proposed frameworks (IDT, OIM): Mariusz Swita.
Figures carry the line "Proposed Framework by Mariusz Swita". See [CITATION.cff](CITATION.cff).
