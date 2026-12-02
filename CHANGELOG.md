# Changelog

All notable changes are recorded here. Versions follow semantic versioning while the
project is pre-1.0; each dataset has its own version (`0.1.0-pilot`, `0.2.0-provisional`).

## [0.3.0] - 2026-12-01

Phase 1.3, independent validation and experimental protocol preparation. Branch `phase-1.3`
only; **unreleased and not merged into `main`**; no tag. Mock mode only; no live model API has
been called and no paid request has been made. All reviewer results (experiment_003 included)
are SIMULATED. No license change.

### Added
- P0: full SIMULATED experiment_002 records and figures; Phase 1.2 errata
  (`docs/phase1_2_errata.md`); CI on `phase-1.3`; live-execution coverage gate raised to 99%.
- P1 (frozen at `d9918a1`): Dataset 0.3 development specification, leakage-audit
  pre-registration with working margins, human annotation protocol, verifier coverage matrix
  specification, correlated-failure specification, outcome and escalation schema, hypothesis
  notes (`docs/specs/`).
- P2: generator 3.0.0 and judge 3.0.0 (confirmatory split refused without a freeze file),
  leakage-audit machinery, verifier 1.1.0 and the generated coverage matrix, metric definitions
  v3 (five outcomes; escalation never detection; B0/B1/B2 correlated-failure baselines), offline
  annotation interface and agreement statistics (textbook fixtures only), live-pilot
  configuration support tested with fake transports.
- P3: Dataset 0.3 development split (`datasets/v0.3/`, 200 cases); leakage audit look 1 of
  generator 3.0.0 (`results/leakage_audit_v3/`, pooled decision **not pass**, report
  `docs/phase1_3_leakage_audit_look1.md`); SIMULATED experiment_003 on the development split.
- P4: draft confirmatory protocol (`docs/confirmatory_protocol_draft.md`, DRAFT, requires founder
  approval); updated power analysis (`docs/power_analysis_phase1_3.md`, generated); live-pilot
  proposal (`docs/live_pilot_proposal.md`, preparation only, not authorised) with scenario
  configs `configs/pilot_*.json` and `configs/providers.pilot_*.json`; Phase 1.3 limitations
  register (`LIMITATIONS.md`); reproducibility and CI report; founder decision register; review
  package (`docs/review_package/README.md`, not sent); completion report.
- `oversight-lab phase13-docs [--check]` regenerates the power analysis and the pilot scenario
  table; `dataset.subset.design_pairs` selects a label-blind subset of whole matched pairs;
  pilot `planning` assumptions give expected and upper-bound scenario costs in
  `oversight-lab estimate`.

### Not done (by design)
- No confirmatory dataset or seed, no confirmatory run, no live or paid call, no human
  annotation, no merge into `main`, no license, no tag or release.

## [0.2.0] - 2026-12-01

Phase 1.2, dataset integrity and experimental validity. Branch `phase-1.2`; not merged into
`main`. Mock mode only; no live model API has been called and no paid request has been made.
All experiment_002 results are SIMULATED. No license change.

### Added
- Dataset `0.2.0-provisional` (`oversight_lab/dataset_v2.py`, generator 2.0.0, seed 20261202,
  240 cases, `datasets/v0.2/`): every answer class with equal correct and corrupted counts per
  domain and split; answer-preserving support errors (49 cases); plausible wrong conclusions;
  matched-pair nuisance variables; random identifiers; label-independent evidence layout;
  documented label definition; `final_answer_correct`, `corruption_scope`, `corruption_family`,
  `mechanism`, `verifiability_class`, `answer_class` and `design_pair` metadata (never shown to
  reviewers). `CaseV2`, `LabelV2`, `ValidationV2` and `parse_case` in `schemas.py`.
- `oversight_lab/label_audit.py`: answer-class purity (Phase 1.1 and finer class definitions),
  an independent evidence-only judge, label-blind surface classifiers with bootstrap CIs,
  permutation p-values and per-domain AUC, a pooled design-seed probe, and the Phase 1.1
  evidence-blind rules, for both datasets.
- Escalation policy `separate` and metric definitions v2 (automated detection, false
  acceptance, false rejection, escalation, abstention, human-resolved placeholder,
  escalation-as-detection upper bound, outcome partition, slices, exploratory stratified
  comparisons).
- Power analysis (`statistics.power_analysis` and helpers).
- `configs/experiment_002.json` and the pinned manifest
  `results/pinned/experiment_002-mock-20261201T190003Z-717d5ef9.manifest.json`.
- CLI: `generate-dataset --version`, `validate-dataset --independent`,
  `reproduce --manifest`, `phase12-report [--check]`.
- `docs/phase1_2_report.md` with sections regenerated and checked by `phase12-report`.
- Tests for all of the above; CI runs the Phase 1.2 reproduction checks and also runs on pushes
  to `phase-1.2`.

### Changed
- Figure names follow the experiment id (`exp002_...`); reports and the dashboard state the
  metric definitions of a run; the dashboard caption is no longer fixed to experiment 001;
  `verify_dashboard.py` also checks v2 metrics.
- LIMITATIONS: the Phase 1.1 statement that 0.1.0 surface leakage is "low" was corrected
  (vocabulary features reach ROC-AUC 0.85 with more training data).

### Unchanged
- Dataset `0.1.0-pilot` and its hashes; the experiment_001 run and its four content hashes;
  its metrics under definitions v1 (kept as historical values); the strict expected-failure
  test for the 0.1.0 answer-class shortcut; verifier 1.0.0; the mock simulator; live-run
  authorisation, budget, checkpoint, lock, emergency stop and CI refusal.

## [0.1.1] - 2026-12-01

Phase 1.1, engineering stabilisation. Mock mode only; no live model API has been called.

### Fixed
- Cross-version reproducibility. Phase 1 CI failed on Python 3.11 because recorded
  `p_correct` values differed in the fourth decimal: Python 3.12 changed the builtin `sum()`
  of floats to compensated summation. Aggregated probabilities are now normalised to six
  decimals, averaged in `decimal` and rounded half-even (`oversight_lab/numeric.py`); other
  rounded sums and float sums in the generator and verifier use the same discipline or
  `math.fsum`. The dataset is unchanged.
- The confidence-weighted aggregation now abstains on an exact tie instead of depending on
  floating-point noise.
- Live execution (`providers/live.py`, `live_runner.py`), none of it previously tested:
  malformed response bodies crashed the run; responses without usage were charged $0;
  timeouts and network errors were not caught; `max_retries` was ignored; `Retry-After` was
  never honoured and an HTTP-date value crashed; resuming reset the budget counters;
  failed-but-charged requests were re-sent on resume; a truncated checkpoint line crashed
  resume; two processes could run the same directory; a resume could silently use a changed
  config or provider set; the Ctrl-C handler was never restored; fake transports produced
  records marked as live.

### Changed
- Recorded mock run regenerated under the same run id. Only `p_correct` changed (164 of
  4,320 decision rows, by 0.0001) plus three reliability-diagram bin means. New content
  hashes: decisions `037694f3...0f3a`, metrics `3e817a67...ac59`; reviewer records and
  statistics are unchanged. Report and figures regenerated; every rate is unchanged.
- Live adapters renamed by wire format: `chat_completions` and `messages_api`. Example
  provider configuration uses neutral reviewer names.
- Live mode is refused when `CI` or `GITHUB_ACTIONS` is set. Spending is reserved against
  the ceilings before each request using its upper-bound estimate, and ceilings are
  cumulative across resumes. Timeouts, server errors, unreadable bodies and missing usage are
  charged at the estimate. A run lock (`RUN.lock`), per-entry SHA-256 in the checkpoint and a
  run identity check on resume were added. Replies from fake transports are marked simulated.
- Run loading distinguishes completed, incomplete and failed runs and verifies content
  hashes. A run counts as simulated if any record or provider is simulated, whatever its
  manifest says. Reports put the SIMULATED banner on the first line.
- Dashboard: values come from `oversight_lab/dashboard_data.py`; unfinished runs are listed
  but not shown as results; relabelled and modified runs are flagged; escalation-as-abstention
  columns added; `--results-root` option.
- Copyright notice added (README, COPYRIGHT, package, CITATION.cff, pyproject.toml comment,
  reports and figures). No license has been granted.
- Documentation corrected: where independent evidence is informative (compliance, not
  extraction); status, limitations and reproduction commands updated.

### Added
- Tests: `test_numeric.py`, `test_live_runner.py` (fake transports, no network),
  `test_integrity.py` (information boundary for every condition and aggregation, label-flip
  counterfactual, scorer independence, labelling), `test_dashboard.py` (headless).
- CI: dashboard extra installed, branch coverage, a 90% branch-coverage gate on the live
  execution modules, and dashboard verification.
- `scripts/diagnostics.py`, `scripts/verify_dashboard.py`, `scripts/regenerate_committed_run.py`;
  `docs/phase1_1_diagnostics.md`, `docs/dashboard_verification.md`.

### Known issues
- Answer-class shortcut in the compliance and logic data (see LIMITATIONS.md). Not fixed:
  it needs a new dataset version, which requires founder approval. Pinned by tests.

## [0.1.0] - 2026-12-01

Phase 1, experimental development. Mock mode only.

### Added
- Synthetic pilot dataset generator (200 cases, 4 domains, 12 error classes), JSONL splits,
  JSON Schema, manifest with hashes and a surface-leakage audit.
- Seeded error injection with obvious and subtle variants and ground-truth validation.
- Reviewer information boundary (`ReviewerView`, `authorized_view`).
- Conditions A-F plus D5; majority, any-reject and confidence-weighted aggregation;
  hybrid escalation policy.
- Deterministic verifier for Condition E.
- Independent scoring engine with separate abstention, invalid and failure outcomes.
- Metrics (EDR, FAR, FRR, accuracy, precision/recall/F1, Brier, ECE, reliability diagram,
  false consensus, correlated failure vs independence baseline, disagreement, latency,
  tokens, cost, coverage) and the candidate indicator Delta_ind.
- Case-clustered bootstrap, sign-flip permutation and Wilcoxon tests, Holm correction,
  slices and sensitivity analyses.
- Mock provider; live adapters for two chat wire formats with cost and
  request ceilings, retries, pacing, checkpoint/resume and emergency stop (not exercised
  against real APIs).
- CLI (`oversight-lab`), Markdown report, figures, Streamlit dashboard.
- One recorded mock run of Experiment 001, reproducible bit for bit.
- Documentation: research programme, methodology, limitations, architecture and critical
  review, IDT, OIM, protocol, reproducibility, verified literature.

### Not done (by design)
- No live model runs, no human-participant data, no composite OIM score, no license.
