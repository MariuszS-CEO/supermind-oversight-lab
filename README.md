# Supermind Oversight Lab

An experimental platform for studying whether AI-assisted oversight provides genuinely
independent verification, or mainly adds confidence to conclusions that may be wrong.

**Research direction and proposed frameworks: Mariusz Swita**
Supermind Oversight Lab — Independent Research Initiative

> **Status: Phase 1.3 engineering complete, pending founder review, on branch `phase-1.3`
> (version 0.3.0, not merged into `main`, not released).** Phase 1.2 (version 0.2.0) is on branch
> `phase-1.2` at commit `d8f0f07` and is **not merged into `main`**; `main` is Phase 1.1 at
> `0c92aed`. On `phase-1.3`: P0 (Experiment 002 records and Phase 1.2 errata), P1
> (specifications, freeze commit `d9918a1`, GitHub CI run 46770687517: success), P2 (code,
> `f919ee9`, CI run 46779735080: success) and P3 (Dataset 0.3 development split, leakage-audit
> look 1 and SIMULATED experiment_003, `8f2a51f`, CI run 46790434782: success). P4 adds the
> documents: a [draft confirmatory protocol](docs/confirmatory_protocol_draft.md) (DRAFT, requires
> founder approval), an [updated power analysis](docs/power_analysis_phase1_3.md), a
> [live-pilot proposal](docs/live_pilot_proposal.md) (preparation only, NOT AUTHORIZED), the
> [limitations register](LIMITATIONS.md), a [reproducibility and CI report](docs/phase1_3_reproducibility_ci_report.md),
> the [founder decision register](docs/founder_decision_register.md), a
> [review package](docs/review_package/README.md) (not sent) and the
> [completion report](docs/phase1_3_completion_report.md); this text does not claim a CI result
> for the P4 commit. **Leakage audit look 1 of generator 3.0.0: pooled decision "not pass"** — 18
> of 19 tests pass, none fails, one cross-generator test is inconclusive; per-domain logic fails
> and the corruption mechanism is predictable far above chance ([audit report](docs/phase1_3_leakage_audit_look1.md)).
> The confirmatory study therefore cannot run on generator 3.0.0 as it is; the working margins
> are PROPOSED (founder decision F5 open). **The confirmatory split is not generated** and N is
> **not frozen**. The pipeline runs end to end in **mock mode only**. Every result in this
> repository is **SIMULATED**: reviewer behaviour comes from a parameterised simulator, so the
> numbers check the software and the metrics, not real AI models. **No live model API has been
> called** and no paid request has been made. No human-participant data exists and no human
> reviewer has been recruited. No software license has been selected (see [COPYRIGHT](COPYRIGHT)).

## Phase 1.3 status (engineering complete, pending founder review; branch `phase-1.3`, version 0.3.0)

Phase 1.3 prepares the lab for independent validation and a possible live-model pilot. The
plan was approved by the founder. All five steps are done: preserving and correcting the
Phase 1.2 records (P0), writing the Phase 1.3 specifications before any new data existed (P1),
code for those specifications (P2), the development split, leakage-audit look 1 and a SIMULATED
experiment on the development split (P3), and the protocol, power, pilot, register and report
documents (P4). The work stops here for founder review. The confirmatory split is not generated,
and nothing from Phase 1.3 is merged into `main`:

| Item | Status | Evidence |
|---|---|---|
| Experiment 002 full records | **Committed.** The complete SIMULATED records of `experiment_002-mock-20261201T190003Z-717d5ef9` (decisions, reviewer records with raw and parsed responses, metrics, statistics, report, manifest) and its six figures. The pinned manifest is kept unchanged; the run directory's `manifest.json` is byte-identical to it. The rebuildable `audit.sqlite` index is not committed | [`results/mock/experiment_002-mock-20261201T190003Z-717d5ef9/`](results/mock/experiment_002-mock-20261201T190003Z-717d5ef9), `figures/exp002_mock_*.png`, [`results/pinned/`](results/pinned) |
| Phase 1.2 errata | Stale CI statements, a reference to a commit (`54be92b`) that is not on GitHub, and an imprecise record size are corrected. No data, hash or generated report section was changed | [docs/phase1_2_errata.md](docs/phase1_2_errata.md) |
| GitHub CI, already verified | Run 46728546226 on `phase-1.2` at `d8f0f07`: success, 5 of 5 jobs (lint and type-check; tests on Python 3.11, 3.12 and 3.13; dataset and mock-run reproduction). Run 46710918954 on `main` at `0c92aed`: success, 5 of 5 jobs | GitHub Actions, workflow "CI" |
| CI for this branch | The workflow now also runs on pushes to `phase-1.3`, re-runs the committed experiment_002 records against their content hashes, and fails below **99%** branch coverage of the live-execution modules (raised from 90%) | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) |
| GitHub CI for P0 and P1 | P0 and P1 are on `phase-1.3`; the P1 freeze commit is `d9918a1`. Run 46770687517 on `phase-1.3` at `d9918a1`: success, 5 of 5 jobs | GitHub Actions, workflow "CI" |
| Phase 1.3 specifications (P1) | **Frozen at `d9918a1`; PROPOSED.** Dataset 0.3 development specification (200-case development split, 600-case confirmatory split specified but **not generated**); leakage audit pre-registration with working equivalence margins (founder decision F5 still open), a declared never-used development seed and design/audit seed ranges; human annotation protocol and instructions (no reviewer recruited; G1 and G2 unresolved); verifier coverage matrix specification; correlated-failure measurement specification; outcome and escalation schema; proposed H1–H3 notes (not a protocol). P2 implements these files without editing them | [`docs/specs/`](docs/specs), [`tests/test_phase13_specs.py`](tests/test_phase13_specs.py) |
| GitHub CI for P2 | P2 is on `phase-1.3` at `f919ee9`. Run 46779735080 on `phase-1.3` at `f919ee9`: success, 5 of 5 jobs | GitHub Actions, workflow "CI" |
| Phase 1.3 code (P2) | Generator 3.0.0 and judge 3.0.0 (generating the confirmatory split is refused without `CONFIRMATORY_FREEZE.json`, which does not exist); leakage-audit machinery (pair-cluster bootstrap, within-pair permutation, TOST pass/fail/inconclusive, adversaries; embeddings omitted); verifier 1.1.0 as a separate module (1.0.0 unchanged) with a generated [coverage matrix](docs/verifier_coverage_matrix.md); metric definitions v3 (five outcomes, escalation never detection, human-resolved columns marked unavailable, correlated-failure baselines B0/B1/B2); an offline annotation interface and agreement statistics tested on textbook fixtures only (**no simulated human annotators**); live-pilot configuration support tested with fake transports only (the example block is labelled NOT AUTHORIZED); integrity canary tests. Specification gaps are recorded | [docs/phase1_3_p2_implementation.md](docs/phase1_3_p2_implementation.md), `tests/test_phase13_*.py` |
| Dataset 0.3 development split (P3) | **Committed; PROPOSED; provisional.** 200 cases (100 correct / 100 corrupted, 50 per domain), generator 3.0.0 with the development seed declared in P1; JSONL sha256 `d1fd022d…ad39c` as pinned in P2; every composition rule C1–C11 holds; the independent judge agrees with 200/200 labels. `oversight-lab generate-dataset --version 0.3 --check` regenerates it bit for bit. Synthetic, single author. **The confirmatory split is not generated** | [`datasets/v0.3/`](datasets/v0.3), [`tests/test_phase13_p3.py`](tests/test_phase13_p3.py) |
| Leakage audit, look 1 (P3) | **Run once; pooled decision NOT PASS.** Design pool 1,600 cases (design seeds) against an untouched audit pool of 1,600 cases (audit block 1); every evidence-blind family passes the pre-registered pooled rule, as do all seven heuristic rules and the generator 2.0.0 → 3.0.0 test; the generator 3.0.0 → 2.0.0 test (960 cases) is **inconclusive** (AUC 0.523, 90% CI [0.494, 0.553]), so the audit does not pass. Also reported: `all_linear` (AUC 0.532) and `length_format` pass but their 95% CIs exclude 0.5 (signals smaller than the margin); per domain, both combined classifiers **fail** in logical reasoning and identifiers are inconclusive in math; the corruption mechanism is predictable from surface features well above chance. Margins PROPOSED (F5 open); look counter 1 (ledger); generator and margins not changed after the look; pools not committed (hashes recorded). Not evidence about real models | [docs/phase1_3_leakage_audit_look1.md](docs/phase1_3_leakage_audit_look1.md), [`results/leakage_audit_v3/`](results/leakage_audit_v3) |
| Experiment 003 (P3, mock, SIMULATED) | One mock run on the Dataset 0.3 development split only, metric definitions v3 (escalation separate and never detection; human-resolved outcomes unavailable), verifier 1.1.0 verdicts, correlated-failure baselines. Reproduces its content hashes with `oversight-lab reproduce --config configs/experiment_003.json --run …`; dashboard values match the raw records. Not a confirmatory test and not evidence about real models | [`results/mock/experiment_003-mock-20261202T010323Z-59f24ed7/`](results/mock/experiment_003-mock-20261202T010323Z-59f24ed7), `figures/exp003_mock_*.png`, [`configs/experiment_003.json`](configs/experiment_003.json) |
| GitHub CI for P3 | P3 is on `phase-1.3` at `8f2a51f`. Run 46790434782 on `phase-1.3` at `8f2a51f`: success, 5 of 5 jobs | GitHub Actions, workflow "CI" |
| Draft confirmatory protocol (P4) | **DRAFT — requires founder approval before execution; PROPOSED.** Three primaries H1–H3 with every item of directive section 8, Holm over three, 10 pp minimum meaningful effect (PROPOSED); states that it cannot run on generator 3.0.0 as it is (look 1 not pass). H3 weights (F8) and the hypotheses (F12) open | [docs/confirmatory_protocol_draft.md](docs/confirmatory_protocol_draft.md) |
| Updated power analysis (P4) | Generated from code (`oversight-lab phase13-docs --check`); power and MDE by N for H1–H3 from SIMULATED experiment_003 variance plus a sensitivity range; N not frozen (F7); no real-model variance | [docs/power_analysis_phase1_3.md](docs/power_analysis_phase1_3.md) |
| Live-pilot proposal (P4) | **PREPARATION ONLY, NOT AUTHORIZED.** Smoke, economical, recommended and expanded scenarios; requests and costs computed by `oversight-lab estimate` on `configs/pilot_*.json` (prices as read on 1 Dec 2026, refused by the code after 7 days); recommends the recommended scenario after a 40-request smoke test; execution of the response pool and the evidence-blind control are not yet wired into the live runner. Any live run needs separate written founder authorisation with a spending cap (F16) | [docs/live_pilot_proposal.md](docs/live_pilot_proposal.md) |
| Registers and reports (P4) | Limitations register (coverage 95% target **not met**, look 1, generator gaps, provenance); reproducibility and CI report (all commits and runs above); founder decision register F1–F17; review package (not sent, F13); completion report mapping all 14 directive deliverables | [LIMITATIONS.md](LIMITATIONS.md), [CI report](docs/phase1_3_reproducibility_ci_report.md), [decisions](docs/founder_decision_register.md), [review package](docs/review_package/README.md), [completion report](docs/phase1_3_completion_report.md) |
| Version 0.3.0 | `oversight_lab.__version__`, `CITATION.cff` and `CHANGELOG.md`; branch only, not tagged or released | [CHANGELOG.md](CHANGELOG.md) |
| Not done (needs the founder) | Founder review of Phase 1.3; F5 decision on the audit and margins; any new generator version and its single audit look; confirmatory seed, generation and execution; live pilot; human annotation; merge into `main`; license. No live or paid API call, confirmatory dataset or human-subject research is authorised | [decision register](docs/founder_decision_register.md) |

## Phase 1.2 status (version 0.2.0, branch `phase-1.2`)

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
| Experiment 002 (mock, SIMULATED, dataset 0.2) | Reproduces its pinned content hashes on CPython 3.11, 3.12 and 3.13. In Phase 1.2 only the manifest was committed; the full records were added in Phase 1.3 | [`results/mock/experiment_002-…`](results/mock/experiment_002-mock-20261201T190003Z-717d5ef9), [`results/pinned/`](results/pinned) |
| Live model experiments | **Not run.** No live call, no paid request | none exist |

### Phase 1.1 status (version 0.1.1, historical)

| Item | Status | Evidence |
|---|---|---|
| Cross-version reproducibility | Fixed in 0.1.1. Phase 1 CI **failed on Python 3.11**: some recorded `p_correct` values differed in the fourth decimal because Python 3.12 changed the builtin `sum()` of floats to compensated summation, so binary floating-point means rounded to four places differed at rounding boundaries. Aggregates are now computed in decimal and rounded half-even ([`oversight_lab/numeric.py`](oversight_lab/numeric.py)); the committed mock run was regenerated under the same run id | `oversight-lab reproduce` matches all four content hashes on CPython 3.11, 3.12 and 3.13; [`tests/test_numeric.py`](tests/test_numeric.py) |
| Live execution controls | Tested with fake transports only (no network): authorisation, CI refusal, budget and request ceilings (cumulative across resume), timeouts, pacing and `Retry-After`, retry exhaustion, malformed responses, partial failure, checkpoint/resume without duplicate requests, emergency stop, cost accounting, record integrity, run lock | [`tests/test_live_runner.py`](tests/test_live_runner.py); CI failed below 90% branch coverage on `live_runner.py` and `providers/live.py` (raised to 99% in Phase 1.3) |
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
oversight-lab reproduce --config configs/experiment_002.json \
  --run results/mock/experiment_002-mock-20261201T190003Z-717d5ef9
oversight-lab phase12-report --check     # generated sections of docs/phase1_2_report.md
oversight-lab coverage-matrix --check    # docs/verifier_coverage_matrix.md is current (verifier 1.1.0)
oversight-lab generate-dataset --version 0.3 --check            # Dataset 0.3 development split
oversight-lab phase13-docs --check       # generated power analysis and pilot scenario table
oversight-lab estimate --config configs/pilot_recommended.json \
  --providers configs/providers.pilot_recommended.json   # planning only, no request sent; exits 2 (execution not pooled yet)
oversight-lab reproduce --config configs/experiment_003.json \
  --run results/mock/experiment_003-mock-20261202T010323Z-59f24ed7
oversight-lab run --output-root /tmp/sol-results --figures /tmp/sol-figures   # a fresh mock run
oversight-lab list-runs
pytest
```

`scripts/reproduce_phase1.sh` runs every Phase 1.1, 1.2 and 1.3 acceptance check (lint, types,
tests, the 99% live-module coverage gate, dataset and run reproduction for 0.1.0, 0.2 and the 0.3
development split, including the committed experiment_002 and experiment_003 records, report
sections, the verifier coverage matrix, dashboard verification of every committed run) in one go.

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
[docs/phase1_2_report.md](docs/phase1_2_report.md), section 8.3, and its full records, report and
figures (`figures/exp002_mock_*.png`) are in
[`results/mock/experiment_002-mock-20261201T190003Z-717d5ef9`](results/mock/experiment_002-mock-20261201T190003Z-717d5ef9).
Like experiment_001 they are SIMULATED and are not evidence about any real AI model.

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
configs/            experiment_001.json, experiment_002.json, experiment_003.json (mock), pilot_*.json and providers.pilot_*.json (live-pilot scenarios, NOT AUTHORIZED, planning only), providers.example.json (live template), verifier_1_1_0.json
datasets/           0.1.0-pilot: development/, evaluation/ (JSONL), schemas/, MANIFEST.json; v0.2/: dataset 0.2; v0.3/: Dataset 0.3 development split only
oversight_lab/      research engine (provider-independent) and providers/
experiments/        experiment_001 protocol
results/mock/       recorded simulated runs of experiment_001, experiment_002 and experiment_003 (overwrite-protected; see docs/reproducibility.md)
results/leakage_audit_v3/  look ledger and look-1 result of the generator 3.0.0 leakage audit
results/pinned/     content-hash manifest of the experiment_002 mock run (kept; CI also re-runs the config against it)
figures/            figures for the recorded runs (exp001_*, exp002_*, exp003_*), all labelled SIMULATED
dashboard/          Streamlit research dashboard
annotation/         offline annotation interface (static HTML; Phase 1.3 P2, no reviewer recruited)
scripts/            acceptance checks, dashboard launcher and verification, diagnostics, run regeneration
tests/              unit and integration tests
docs/               IDT, OIM, architecture and critical review, protocol, reproducibility, literature
```

## Documentation

- [RESEARCH.md](RESEARCH.md): research programme, hypotheses, portfolio review, phased plan, acceptance criteria, decisions needing founder approval
- [METHODOLOGY.md](METHODOLOGY.md): dataset, error injection, conditions, scoring, metrics, statistics
- [LIMITATIONS.md](LIMITATIONS.md): what this work cannot show (Phase 1.3 register first)
- [docs/architecture.md](docs/architecture.md): design and a critical review of weaknesses, confounds and leakage risks
- [docs/IDT.md](docs/IDT.md), [docs/OIM.md](docs/OIM.md): the proposed frameworks and how they might be operationalised
- [docs/research_protocol.md](docs/research_protocol.md): Experiment 001 protocol and the outline for human-participant work
- [docs/reproducibility.md](docs/reproducibility.md): what is recorded, how to reproduce it, and what overwrite protection, integrity verification and tamper-proof storage do and do not mean here
- [docs/dashboard_verification.md](docs/dashboard_verification.md): dashboard values versus raw records
- [docs/phase1_2_report.md](docs/phase1_2_report.md): Phase 1.2 report: dataset 0.2, leakage audit, power analysis, Condition E, escalation metrics, reproducibility records
- [docs/specs/](docs/specs/README.md): Phase 1.3 specifications (PROPOSED, written before any Phase 1.3 data): Dataset 0.3, leakage audit pre-registration, human annotation protocol, verifier coverage, correlated failure, outcomes and escalation
- [docs/phase1_3_completion_report.md](docs/phase1_3_completion_report.md): Phase 1.3 engineering completion report (all 14 deliverables; completed, verified, simulated, proposed and unresolved work)
- [docs/confirmatory_protocol_draft.md](docs/confirmatory_protocol_draft.md): draft confirmatory protocol H1–H3 (DRAFT; requires founder approval before execution)
- [docs/power_analysis_phase1_3.md](docs/power_analysis_phase1_3.md): updated power analysis (generated; SIMULATED calibration; N not frozen)
- [docs/live_pilot_proposal.md](docs/live_pilot_proposal.md): live-model development pilot proposal with budget scenarios (preparation only; NOT AUTHORIZED)
- [docs/phase1_3_reproducibility_ci_report.md](docs/phase1_3_reproducibility_ci_report.md): commits, CI runs and local reproduction for every phase
- [docs/founder_decision_register.md](docs/founder_decision_register.md): outstanding founder decisions F1–F17
- [docs/review_package/README.md](docs/review_package/README.md): independent methodological review package (prepared; not sent)
- [docs/phase1_3_leakage_audit_look1.md](docs/phase1_3_leakage_audit_look1.md): leakage audit of generator 3.0.0, look 1 (pooled decision not pass; every result, weaknesses)
- [docs/phase1_3_p2_implementation.md](docs/phase1_3_p2_implementation.md): Phase 1.3 P2 code against the specifications, recorded gaps, test seeds (code only; no data generated)
- [docs/verifier_coverage_matrix.md](docs/verifier_coverage_matrix.md): generated verifier 1.1.0 coverage matrix
- [docs/phase1_2_errata.md](docs/phase1_2_errata.md): corrections to the Phase 1.2 documentation (CI status, run provenance, record size), recorded in Phase 1.3
- [docs/phase1_1_diagnostics.md](docs/phase1_1_diagnostics.md): D vs A investigation, answer-class shortcut, id and order checks
- [docs/literature.md](docs/literature.md): verified references and overlapping concepts

## Citation, attribution and copyright

Research direction and proposed frameworks (IDT, OIM): Mariusz Swita.
Figures carry the line "Proposed Framework by Mariusz Swita". See [CITATION.cff](CITATION.cff).

Copyright (c) 2026 Mariusz Swita. All original Project Supermind research frameworks,
software, datasets, documentation and graphics in this repository are research and
development by Mariusz Swita. No license has been granted; see [COPYRIGHT](COPYRIGHT).
