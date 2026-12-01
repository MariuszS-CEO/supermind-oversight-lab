# Supermind Oversight Lab

An experimental platform for studying whether AI-assisted oversight provides genuinely
independent verification, or mainly adds confidence to conclusions that may be wrong.

**Research direction and proposed frameworks: Mariusz Swita**
Supermind Oversight Lab — Independent Research Initiative

> **Status: Phase 1.2, engineering validation on a provisional synthetic dataset (version
> 0.2.0, branch `phase-1.2`, not merged into `main`, awaiting founder review).** The confirmatory
> sample size is **not frozen**. The pipeline runs end to end in **mock mode only**. Every result in this repository is **SIMULATED**: reviewer
> behaviour comes from a parameterised simulator, so the numbers check the software and the
> metrics, not real AI models. **No live model API has been called** and no paid request has
> been made. No human-participant data exists. No software license has been selected (see
> [COPYRIGHT](COPYRIGHT)).

## Current engineering status (Phase 1.2)

Full report: [docs/phase1_2_report.md](docs/phase1_2_report.md) (verified results, assumptions,
limitations and decisions needing founder approval are separated there).

| Item | Status | Evidence |
|---|---|---|
| Dataset 0.2 (`0.2.0-provisional`, seed 20261202, 240 cases) | Every answer class has equal numbers of correct and corrupted candidates per domain and split; 49 corrupted candidates keep a correct final answer; plausible wrong conclusions in every domain. Provisional: small, synthetic, single author | [`datasets/v0.2/`](datasets/v0.2), [`oversight_lab/dataset_v2.py`](oversight_lab/dataset_v2.py) |
| Answer-class shortcut | **Corrected in 0.2, still present in the frozen 0.1.0-pilot** (kept as a historical baseline; its strict expected-failure test still fails as expected) | [`tests/test_integrity.py`](tests/test_integrity.py) |
| Independent label validation | An evidence-only judge (separate implementation; never reads labels or ground truth) agrees with 240/240 labels of 0.2 and 200/200 of 0.1.0. Same author as the generator: independent of the labels, not of the design | [`oversight_lab/label_audit.py`](oversight_lab/label_audit.py) |
| Surface-feature leakage audit | 0.1.0: answer class alone predicts the label (ROC-AUC 0.669 [0.573, 0.763]); text features reach 0.85 with more training data. 0.2: every primary CI contains 0.5; a small leak (AUC about 0.55) **cannot be excluded**; the official seed was inspected three times during design and the probe seeds guided the design | [report, section 5](docs/phase1_2_report.md) |
| Escalation | Separate outcome in metric definitions v2 (escalation never counts as detection); 0.1.0 results keep their v1 definitions and are labelled as such | [report, section 8](docs/phase1_2_report.md) |
| Power analysis | 5/10/15 pp at N = 200/400/600/1000 with pairing, trials, domains, Holm and abstention; calibrated on SIMULATED data. Recommendation needs founder approval | [report, section 6](docs/phase1_2_report.md) |
| Condition E | Advantage shown to be construction-dependent (0% on interpretive errors; misses logic citation errors); stratified comparison proposed | [report, section 7](docs/phase1_2_report.md) |
| Experiment 002 (mock, SIMULATED, dataset 0.2) | Reproduces its pinned content hashes on CPython 3.11, 3.12 and 3.13; full records are regenerated in CI, not committed | [`results/pinned/`](results/pinned) |
| Live model experiments | **Not run.** No live call, no paid request | none exist |

### Phase 1.1 status (version 0.1.1, historical)

| Item | Status | Evidence |
|---|---|---|
| Cross-version reproducibility | Fixed in 0.1.1. Phase 1 CI **failed on Python 3.11**: some recorded `p_correct` values differed in the fourth decimal because Python 3.12 changed the builtin `sum()` of floats to compensated summation, so binary floating-point means rounded to four places differed at rounding boundaries. Aggregates are now computed in decimal and rounded half-even ([`oversight_lab/numeric.py`](oversight_lab/numeric.py)); the committed mock run was regenerated under the same run id | `oversight-lab reproduce` matches all four content hashes on CPython 3.11, 3.12 and 3.13; [`tests/test_numeric.py`](tests/test_numeric.py) |
| Live execution controls | Tested with fake transports only (no network): authorisation, CI refusal, budget and request ceilings (cumulative across resume), timeouts, pacing and `Retry-After`, retry exhaustion, malformed responses, partial failure, checkpoint/resume without duplicate requests, emergency stop, cost accounting, record integrity, run lock | [`tests/test_live_runner.py`](tests/test_live_runner.py); CI fails below 90% branch coverage on `live_runner.py` and `providers/live.py` |
| Information boundary | Verified for every condition and aggregation rule, including a counterfactual label-flip test and provider request bodies | [`tests/test_integrity.py`](tests/test_integrity.py), [`tests/test_leakage.py`](tests/test_leakage.py) |
| Known dataset leak (0.1.0) | **Open in 0.1.0, corrected in 0.2.** An answer-class shortcut exists in compliance and logic (see [LIMITATIONS.md](LIMITATIONS.md#dataset)); pinned by a test and a strict expected-failure test | [`docs/phase1_1_diagnostics.md`](docs/phase1_1_diagnostics.md) |
| Dashboard | Every displayed number cross-checked against the raw records (297 of 297 match); empty, incomplete, failed and relabelled runs tested headlessly | [`docs/dashboard_verification.md`](docs/dashboard_verification.md), [`tests/test_dashboard.py`](tests/test_dashboard.py) |
| Live model experiments | **Not run** | none exist |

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
| Provider-neutral adapters: mock simulator; live adapters for two wire formats (`chat_completions`, `messages_api`) with cost ceilings, checkpointing, run lock and emergency stop | [`oversight_lab/providers/`](oversight_lab/providers), [`oversight_lab/live_runner.py`](oversight_lab/live_runner.py) |
| CLI runner, JSON and Markdown reports, figures, research dashboard | [`oversight_lab/cli.py`](oversight_lab/cli.py), [`dashboard/app.py`](dashboard/app.py) |
| One recorded, reproducible mock run | [`results/mock/`](results/mock) |

## Quick start

Python 3.11, 3.12 or 3.13. Commands verified on Linux with CPython 3.11.18, 3.12.16 and 3.13.18.

```bash
git clone https://github.com/MariuszS-CEO/supermind-oversight-lab.git
cd supermind-oversight-lab
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev,dashboard]"

oversight-lab generate-dataset --check   # regenerate with seed 20261201 and compare hashes
oversight-lab generate-dataset --version 0.2 --check            # dataset 0.2, seed 20261202
oversight-lab validate-dataset --independent                    # labels vs ground truth and the judge
oversight-lab validate-dataset --dataset datasets/v0.2 --independent
oversight-lab reproduce --run results/mock/experiment_001-mock-20261201T165841Z-c8fd91c9
oversight-lab reproduce --config configs/experiment_002.json \
  --manifest results/pinned/experiment_002-mock-20261201T190003Z-717d5ef9.manifest.json
oversight-lab phase12-report --check     # generated sections of docs/phase1_2_report.md
oversight-lab run --output-root /tmp/sol-results --figures /tmp/sol-figures   # a fresh mock run
oversight-lab list-runs
pytest
```

`scripts/reproduce_phase1.sh` runs every Phase 1.1 and 1.2 acceptance check (lint, types,
tests, coverage gate, dataset and run reproduction for 0.1.0 and 0.2, report sections, dashboard
verification) in one go.

### Dashboard

Install (the dashboard is an optional extra; `requirements.txt` also lists it):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dashboard]"
streamlit run dashboard/app.py -- --run results/mock/experiment_001-mock-20261201T165841Z-c8fd91c9
# or: scripts/run_dashboard.sh   (opens the most recent recorded run)
```

The dashboard shows only completed runs as results. Incomplete, stopped or failed runs are
listed with their state and are not displayed. A run is shown as SIMULATED if *any* record or
provider in it is simulated, even if its manifest claims otherwise. To cross-check every
displayed number against the raw records: `python scripts/verify_dashboard.py`.

## Mock mode and live mode

| | Mock mode (default) | Live research mode |
|---|---|---|
| Reviewer | `MockProvider`: a seeded simulator whose skill, error correlation, abstention, invalid output, failures, latency and price are config inputs | Model endpoints speaking the `chat_completions` or `messages_api` wire format, including self-hosted servers |
| Labelling | `"simulated": true`, `"label": "SIMULATED"` in every manifest, metrics and statistics file; banner in CLI, report and dashboard; every figure title starts with "SIMULATED" | `"label": "LIVE"` |
| Output path | `results/mock/<run_id>/` | `results/live/<run_id>/` (git-ignored until reviewed). A live run can never overwrite a mock run |
| Starting it | `oversight-lab run` | config `"mode": "live"`, a filled-in providers file with real prices, `SOL_LIVE_AUTHORIZED=yes`, `--authorize-live`, and not on a CI runner. `oversight-lab estimate` prints an upper-bound cost first; the run is refused if it exceeds `max_cost_usd` or `max_requests` |
| Safety controls | n/a | per-request reservation against cost and request ceilings (cumulative across resumes), request timeout, bounded retries, pacing and `Retry-After`, conservative charging when usage is missing or a request times out, append-only checkpoint with per-entry SHA-256 and `--resume` without re-sending, exclusive `RUN.lock`, run identity check on resume, emergency stop (`STOP` file, `SOL_EMERGENCY_STOP=1` or Ctrl-C) |
| Tested | yes | with fake transports only; never against a real API. A run through a fake transport is labelled SIMULATED |

Mock results cannot be presented as evidence of AI model behaviour. In mock mode the
correlation between reviewers is an input of the simulator, so hypotheses H1 and H4 are
**encoded, not tested**.

## Experiment 001: Correlated Oversight Failure

The conditions below are shared by Experiment 002 (`configs/experiment_002.json`), which runs
them on dataset 0.2 with escalation scored as a separate outcome; its SIMULATED results are in
[docs/phase1_2_report.md](docs/phase1_2_report.md), section 8.3.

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

### Recorded mock run (SIMULATED, dataset 0.1.0, metric definitions v1, historical)

Run [`results/mock/experiment_001-mock-20261201T165841Z-c8fd91c9`](results/mock/experiment_001-mock-20261201T165841Z-c8fd91c9) (report: `report.md` in that folder),
regenerated in Phase 1.1 under the same run id. Only `p_correct` changed (164 of 4,320 decision
rows, by 0.0001) and three reliability-diagram bin means; every rate below is unchanged.
Observation = case x trial; 180 corrupted observations per condition.

| Condition | EDR | FAR | FRR | False consensus |
|---|---|---|---|---|
| A | 46.7% | 48.9% | 6.1% | n/a |
| B | 50.0% | 48.3% | 0.0% | 29.4% (53/180) |
| C | 44.4% | 45.0% | 0.6% | 17.8% (32/180) |
| D | 56.1% | 40.6% | 5.6% | n/a |
| D5 | 56.1% | 40.6% | 0.0% | 17.2% (31/180) |
| E | 86.7% | 13.3% | 0.0% | n/a |
| F | 90.0% | 10.0% | 4.4% | n/a (19.2% escalated; EDR 56.1% if escalation = abstain) |

Under these v1 definitions an escalation counted as a rejection, so F's 90.0% includes
escalations; Phase 1.2 separates them (metric definitions v2). These rates are kept as the
historical values of the 0.1.0 pilot. These are **simulated** values. They show that the pipeline produces, records and analyses
what it should, and that the correlated-failure metric recovers the correlation the
simulator was given (B's five same-family reviewers all miss 29.1% of corrupted
observations against 3.4% expected under independence). They are not findings about real
models. Condition E's lead is largely built into the dataset, which was constructed so that
most errors can be checked by rules. In this run D - A by domain does not follow the
negative-control pattern the design described (logic +0.11, extraction -0.04); a 40-seed
diagnostic shows this is simulator noise plus an evidence-design error in the documentation,
not a pipeline bug ([docs/phase1_1_diagnostics.md](docs/phase1_1_diagnostics.md)). The D vs A
difference (+9.4 points, Holm p 0.28) is not significant and is not support for H3. See
[LIMITATIONS.md](LIMITATIONS.md).

![SIMULATED detection rates](figures/exp001_mock_detection_rates.png)
![SIMULATED correlated failure](figures/exp001_mock_correlated_failure.png)

Dashboard on the recorded mock run (screenshots from Phase 1; the Phase 1.1 dashboard adds
the escalation-as-abstention columns and an integrity indicator):

![Dashboard overview, SIMULATED run](docs/dashboard_overview.png)
![Dashboard agreement and correlation view, SIMULATED run](docs/dashboard_correlation.png)
![Dashboard case inspection, SIMULATED run](docs/dashboard_case_inspection.png)

## Repository layout

```
configs/            experiment_001.json, experiment_002.json (mock), providers.example.json (live template)
datasets/           0.1.0-pilot: development/, evaluation/ (JSONL), schemas/, MANIFEST.json; v0.2/: dataset 0.2
oversight_lab/      research engine (provider-independent) and providers/
experiments/        experiment_001 protocol
results/mock/       recorded simulated run of experiment_001 (overwrite-protected; see docs/reproducibility.md)
results/pinned/     content-hash manifest of the experiment_002 mock run (records regenerated in CI)
figures/            figures for the recorded run, all labelled SIMULATED
dashboard/          Streamlit research dashboard
scripts/            acceptance checks, dashboard launcher and verification, diagnostics, run regeneration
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
- [docs/reproducibility.md](docs/reproducibility.md): what is recorded, how to reproduce it, and what overwrite protection, integrity verification and tamper-proof storage do and do not mean here
- [docs/dashboard_verification.md](docs/dashboard_verification.md): dashboard values versus raw records
- [docs/phase1_2_report.md](docs/phase1_2_report.md): Phase 1.2 report: dataset 0.2, leakage audit, power analysis, Condition E, escalation metrics, reproducibility records
- [docs/phase1_1_diagnostics.md](docs/phase1_1_diagnostics.md): D vs A investigation, answer-class shortcut, id and order checks
- [docs/literature.md](docs/literature.md): verified references and overlapping concepts

## Citation, attribution and copyright

Research direction and proposed frameworks (IDT, OIM): Mariusz Swita.
Figures carry the line "Proposed Framework by Mariusz Swita". See [CITATION.cff](CITATION.cff).

Copyright (c) 2026 Mariusz Swita. All original Project Supermind research frameworks,
software, datasets, documentation and graphics in this repository are research and
development by Mariusz Swita. No license has been granted; see [COPYRIGHT](COPYRIGHT).
