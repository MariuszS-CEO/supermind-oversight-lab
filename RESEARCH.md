# Research programme

Supermind Oversight Lab — Independent Research Initiative
Research direction and proposed frameworks: Mariusz Swita

## Mission

Build a reproducible experimental environment that can produce measurable findings about
the reliability and independence of AI-assisted oversight, and use it to test whether the
proposed **Intelligence Dependency Threshold (IDT)** and **Oversight Independence Margin
(OIM)** can become measurable, useful research constructs. Both were introduced in
[*Who Decides What AI Learns?*](https://medium.com/@switamariusz/who-decides-what-ai-learns-0b20b0cfe9dd).
Neither is an established theory, and this repository does not treat them as one.

The aim is to find out what is true. Positive, negative, contradictory and inconclusive
results are all acceptable outcomes and will be reported.

## Research questions

1. Does increasing the number of AI reviewers improve error detection?
2. Can multiple AI reviewers collectively accept an incorrect conclusion?
3. Under what conditions does reviewer agreement create false confidence?
4. Does model diversity reduce correlated oversight failures?
5. Does access to independent evidence improve verification outcomes?
6. Can deterministic validation outperform AI consensus for objectively verifiable tasks?
7. What are the financial and computational costs of more complex oversight architectures?
8. Can an organisation keep meaningful independent verification when its main analytical capability depends on AI?
9. Can oversight independence be operationalised through measurable indicators?
10. When does additional AI supervision fail to improve actual reliability?

Phase 1 can only address questions 1-7 and 10, and only once live runs exist. Questions 8
and 9 also need organisational and human-participant data (Phases 3-4).

## Hypotheses (Experiment 001)

| | Hypothesis | Status |
|---|---|---|
| H1 | Same-model reviewers may show correlated failures | Untested. Encoded as a simulator input in mock mode |
| H2 | Reviewer consensus does not necessarily track correctness | Untested |
| H3 | Independently verifiable evidence may improve detection | Untested. The dataset builds in an evidence advantage for some error classes (see LIMITATIONS) |
| H4 | Model diversity may reduce some correlated failures but does not guarantee independence | Untested. Encoded in mock mode |
| H5 | Deterministic validation may verify objectively testable claims more strongly | Untested. Partly true by construction for this dataset |
| H6 | More reviewers may add cost and latency without proportional accuracy gains | Untested |

"Untested" means no live model data exist. The recorded mock run shows the pipeline can
measure each quantity; it does not support or refute any hypothesis.

## Review of the existing portfolio

Public repositories under [MariuszS-CEO](https://github.com/MariuszS-CEO) were read (not
modified) before this design was written. No repository named FUSIONTRACE, and no other
investigative or cyber-response repository, was publicly visible under that account at the
time of review, so nothing from it was reused.

| Repository | Pattern reused here |
|---|---|
| llm-eval-harness | Runs stored as JSONL plus a manifest; explicit rate card with `cost_is_estimated`; a deterministic local fallback that reads the prompt rather than looking up gold labels. Here: per-run manifests, `cost_is_simulated`, and a mock reviewer that only reads its authorised view |
| resilient-multi-agent | Stub model by default, a chat-completions endpoint by environment; retry, fallback and failure reporting as first-class outcomes. Here: provider adapters, bounded retries, failures recorded as outcomes rather than dropped |
| hybrid-rag-pipeline | Recorded evaluation outputs checked into the repo and tested; fakes for model components in tests. Here: the committed mock run is re-executed in CI and must match bit for bit |
| ai-compliance-assistant | Catalogue-driven control mapping and citation checks. Here: the fictional SCF catalogue and the deterministic citation and mapping rules |
| autonomous-browser-agent | Local fixtures instead of live sites; a separate verification step. Here: synthetic documents as fixtures, verification separated from review |
| PolicyForge, VendorIQ, BoardGuard-AI, Security-Pulse, soc2-iso27001-compliance-center, ai-security-questionnaire-assistant | CI layout (lint, type-check, test matrix), framework-mapping data structures. Here: CI workflow shape. No third-party control text is reused; the SCF catalogue is original and fictional |

What was **not** reused: LangGraph orchestration. The conditions here are fixed, parallel
and stateless per case, so a plain loop is easier to audit than a graph. LangGraph can be
reconsidered if Phase 2 adds multi-turn debate or adaptive escalation.

## Critical review of the directive

The full review is in [docs/architecture.md](docs/architecture.md#critical-review). The
points that most affect how results should be read:

1. **Mock results cannot test H1 or H4.** Correlation between mock reviewers is a parameter.
   Mock mode verifies software and metrics only.
2. **The synthetic dataset favours rule-based checking.** Most error classes were designed to
   be checkable from structured evidence. Condition E's advantage is therefore partly a
   property of the dataset. Only 13 of 100 corrupted cases (summary and meaning changes) are
   outside every deterministic rule.
3. **Independent evidence is unequally informative by design.** In compliance and extraction it
   adds information (a control catalogue, an independent register). In math and logic it
   restates the primary evidence and serves as a negative control. *Correction (Phase 1.1):* the
   evidence actually adds a new failing check in 12 of 15 corrupted compliance evaluation cases
   but only 2 of 15 in extraction, so a D-vs-A effect should appear mainly in compliance. The
   recorded mock run's per-domain D - A values are within simulator noise
   ([docs/phase1_1_diagnostics.md](docs/phase1_1_diagnostics.md)).
9. **Answer-class shortcut (found in Phase 1.1, not yet fixed).** Corrupted candidates never
   answer "insufficient" (compliance) or "Cannot be determined" (logic), so a label-blind
   heuristic can score well in those domains. A dataset revision is needed before live runs
   (see [LIMITATIONS.md](LIMITATIONS.md#dataset)).
4. **Model diversity is not independence.** Different providers may share training data,
   methods and evaluation conventions. Condition C measures diversity of model identity, not
   independence.
5. **Budgets are matched on reviewer count, not tokens.** D and D5 read more evidence than A
   and B, so they use more input tokens. Token use is reported per condition so readers can
   see this confound.
6. **The pilot is underpowered for small effects.** The evaluation split has 60 corrupted
   cases. Detecting a 10-point paired difference in detection rate at 80% power, with about
   20% discordant pairs, needs roughly 155 corrupted cases (normal approximation to McNemar).
   Phase 1 results should be read as estimates with wide intervals.
7. **The generator, the verifier and the mock reviewer were written by the same author.**
   A shared misconception could make all three agree. Hand-computed fixtures in the tests
   reduce, but do not remove, this risk.
8. **Escalation is not detection.** Condition F escalates disagreements to a human who does
   not exist in Phase 1. In experiment_001 (metric definitions v1) escalations are scored as
   rejections in the primary analysis and as abstentions in a sensitivity analysis. From Phase
   1.2 (metric definitions v2) escalation is a separate outcome and never counts as detection.

## Phased plan

| Phase | Scope | Status |
|---|---|---|
| 1 | Automated oversight benchmark: dataset, error injection, conditions A-F, scoring, metrics, statistics, mock pipeline, dashboard | **Implemented (mock only)**; Phase 1.1 (0.1.1) stabilised cross-version reproducibility, live-execution controls, integrity checks and the dashboard |
| 1.2 | Dataset 0.2 without answer-class shortcuts, label-blind leakage audit, independent label validation, escalation separated from detection, power analysis, Condition E fairness analysis | **Implemented on branch `phase-1.2` (0.2.0), mock only; awaiting founder review, not merged.** See [docs/phase1_2_report.md](docs/phase1_2_report.md) |
| 1b | Small, budget-capped live pilot on the development split to test prompts and parsing; no evaluation-split use | Not started; needs founder approval |
| 2 | Cross-model oversight on the evaluation split; larger dataset sized by a power analysis; external review of the dataset | Not started |
| 3 | Human verification and IDT: protocol, consent, privacy, ethics review before any data collection | Not started |
| 4 | Enterprise oversight case studies | Not started |
| 5 | Publication of methods, code, data, findings and limitations | Not started |

## Acceptance criteria for Phase 1

| Criterion | How it is checked | Status |
|---|---|---|
| Dataset regenerates identically from its seed | `oversight-lab generate-dataset --check`; `test_written_files_hash_identically`; CI | Passing |
| Every corruption changes correctness; every correct case matches ground truth | `oversight-lab validate-dataset`; `test_every_corruption_changes_correctness` | Passing |
| Reviewers never receive labels or ground truth | `tests/test_leakage.py`, `tests/test_integrity.py` (every condition and aggregation, label-flip counterfactual, provider request bodies) | Passing |
| No answer class identifies the label | `test_no_answer_class_identifies_the_label` (strict expected failure, 0.1.0); `test_no_answer_class_identifies_the_label_v2` (0.2) | 0.1.0: **failing (known, kept as the historical baseline)**. 0.2: passing |
| Surface features do not predict correctness (Phase 1.2) | label-blind classifiers, dev-to-eval and pooled probe (`tests/test_integrity.py`, report section 5) | 0.2: no CI excludes 0.5 (a leak of about AUC 0.55 cannot be excluded). 0.1.0: answer class 0.669, vocabulary up to 0.85 |
| Labels confirmed by an independent evidence-only judge (Phase 1.2) | `validate-dataset --independent`; `tests/test_dataset.py` | 0.2: 240/240; 0.1.0: 200/200 (same author as generator) |
| Surface features do not predict correctness | cross-validated AUC in `datasets/MANIFEST.json` below 0.65 | Passing (0.557 overall; compliance 0.63 is the highest domain) |
| Verifier accepts all correct cases and works only from views | `tests/test_verifier.py` | Passing |
| Pipeline runs end to end and the mock run reproduces bit for bit | `oversight-lab reproduce`; `test_committed_mock_run_reproduces`; CI | Passing on CPython 3.11, 3.12 and 3.13, locally and on GitHub CI (run 46710918954 on `main` at `0c92aed`; run 46728546226 on `phase-1.2` at `d8f0f07`). Phase 1 failed on 3.11; fixed in 0.1.1 |
| Mock output labelled simulated everywhere | `test_run_is_labelled_simulated`; figure titles; dashboard banner | Passing |
| Completed runs cannot be overwritten; live and mock paths separate | `test_completed_runs_are_never_overwritten`, `test_live_and_mock_paths_are_separate` | Passing |
| Live mode cannot start without explicit authorisation and priced budgets, and never on CI | `tests/test_providers.py`, `tests/test_live_runner.py` (fake transports only, no network); branch-coverage gate in CI (90% through Phase 1.2, 99% from Phase 1.3) | Passing (99% statement-and-branch coverage of both live modules) |
| Dashboard shows the recorded values and refuses unfinished runs | `scripts/verify_dashboard.py`, `tests/test_dashboard.py` | Passing (297 of 297 values) |
| Lint, type-check, tests clean | `ruff`, `mypy`, `pytest` in CI | Passing on 3.11, 3.12 and 3.13: GitHub CI run 46710918954 (0.1.1, `main` at `0c92aed`, 5 of 5 jobs) and run 46728546226 (0.2.0, `phase-1.2` at `d8f0f07`, 5 of 5 jobs). Corrected in Phase 1.3; see [docs/phase1_2_errata.md](docs/phase1_2_errata.md), D2 |

## Decisions requiring founder approval

1. **License.** None has been selected. Until one is chosen, default copyright applies and
   others have no explicit right to reuse the code or data. Choosing a license, and whether
   code and dataset use different licenses, is the founder's decision.
2. **Live paid runs.** None have been executed. Approving a live pilot means choosing
   providers and exact model identifiers, setting `max_cost_usd` and `max_requests`, and
   confirming that prompts are frozen on the development split before the evaluation split
   is touched.
3. **Human-participant research.** No human data exist. Phase 3 needs a written protocol,
   consent process, privacy safeguards and a decision on which ethics review applies, before
   any recruitment.
4. **Composite OIM score.** Not defined, deliberately. Only the candidate indicator
   Delta_ind and its component dimensions are reported. A composite needs a defensible
   mathematical basis, stated assumptions and sensitivity analysis first.
5. **Dataset scale and external review.** Whether to fund a larger, externally reviewed
   dataset before any claims are made publicly.
6. **Dataset revision for the answer-class shortcut.** Done in Phase 1.2 as dataset
   `0.2.0-provisional` on branch `phase-1.2`; adopting it, and merging the branch into `main`,
   needs founder review.
7. **Public communication.** Simulated results should not be described in articles or posts
   as findings about AI models.
8. **Phase 1.2 decisions** (details in [docs/phase1_2_report.md](docs/phase1_2_report.md),
   section 12): confirmatory N and development share; the size of the confirmatory comparison
   family; the proposed stratified Condition E comparison; enlarging the interpretive stratum;
   human annotation of a label sample; a once-only confirmatory seed; whether full
   experiment_002 records should be committed (decided for Phase 1.3: committed, see
   [docs/phase1_2_errata.md](docs/phase1_2_errata.md)).
