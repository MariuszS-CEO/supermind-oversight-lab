# Limitations

Read these before interpreting any number in this repository. Updated in Phase 1.3
(version 0.3.0, branch `phase-1.3`, not merged): the section "Phase 1.3 register" comes first and
is the current limitations register. It was updated in Phase 1.2 (version 0.2.0); the
experiment_002 records row was corrected in Phase 1.3 (see
[docs/phase1_2_errata.md](docs/phase1_2_errata.md)). The section "Phase 1.2: dataset 0.2 and new analyses" comes next; the
sections after it describe the 0.1.0 pilot and the recorded experiment_001 run and are kept as
written in Phase 1.1, with corrections marked. Numbers come from SIMULATED runs, from the
datasets themselves, from [docs/phase1_1_diagnostics.md](docs/phase1_1_diagnostics.md) or from
[docs/phase1_2_report.md](docs/phase1_2_report.md).

## Phase 1.3 register (version 0.3.0)

Status words: SIMULATED (mock reviewers), PROPOSED (not approved), UNRESOLVED (needs a founder
decision, humans or live data). Founder decisions are in the
[decision register](docs/founder_decision_register.md); reproducibility evidence is in the
[reproducibility and CI report](docs/phase1_3_reproducibility_ci_report.md).

### Leakage and dataset

| Limitation | Consequence |
|---|---|
| **Leakage audit look 1 of generator 3.0.0: pooled decision "not pass"** ([report](docs/phase1_3_leakage_audit_look1.md)) | 18 of 19 tests pass and none fails, but the cross-generator test (train on 3.0.0, test on 2.0.0; 960 cases) is inconclusive (AUC 0.523, 90% CI [0.494, 0.553]) and the pooled rule needs every test to pass. Generator 3.0.0 is not cleared for confirmatory use. The founder must decide under F5; a new generator version would get one look on the next audit block. The look counter for 3.0.0 is 1 and the result is not re-run |
| Per-domain non-passes in look 1 (secondary, margin ±0.08) | Both combined classifiers fail in logical reasoning (`all_forest` 0.558, `all_linear` 0.560); identifiers are inconclusive in math reasoning (0.467). Logic cases carry a surface signal |
| Mechanism predictability (exploratory) | The corruption mechanism is predictable from evidence-blind surface features (accuracy 0.4575 over 43 mechanisms; majority-class chance 0.06); large mirrored per-mechanism signals cancel in the pooled AUC |
| Conservative fail rule vs small signals | `all_linear` (AUC 0.532, 95% CI [0.511, 0.552]) and `length_format` pass under rule 5 (90% CI inside the ±0.05 margin) although their 95% CIs exclude 0.5. The P1 note on "fail-level signal" and rule 5's precedence disagree; how to read this is part of F5. "Pass" means a signal smaller than the margin, not no signal |
| CV AUC below 0.5 | `all_forest` 0.499 and `identifiers` 0.482 are below 0.5 in grouped CV but do not differ from the balance-preserving null (p 0.865 and 0.295): consistent with the balance artefact, now tested rather than assumed |
| Embeddings omitted | No frozen local sentence-embedding model could be installed offline, so the embedding feature family of the pre-registration was not run (stated in the audit) |
| Generator 3.0.0 specification gaps ([P2 record](docs/phase1_3_p2_implementation.md)) | The scope-overgeneralised / scope-overreach mechanisms are implemented as paired understated twins so both twins share a surface form; entity draws are redrawn across truth classes (shared only within one truth class); interpretive math summaries stay self-checkable, so verifier 1.1.0 reaches `accept_verified` only in math |
| `generate_cases_v3` hangs with `n_pairs=3` | Very small generation requests do not terminate; tests use `n_pairs=10`. Not fixed because the generator is pinned by the look-1 ledger (`code_sha256`); any fix belongs to the next generator version |
| Public labels and contamination (G6, UNRESOLVED) | Every committed dataset, including the 0.3 development split, carries labels in public files. Human annotation items and the confirmatory split must not be public before use (F11, F6); the public repository can contaminate future model training data |
| Single author, synthetic, template-based | The judge and the generator share an author and vocabulary; only human annotation can check label validity |
| Second-source evidence is not independently sourced | It is a second rendering of the same generated scenario; H2 is worded accordingly |

### Human validation, live models and statistics

| Limitation | Consequence |
|---|---|
| Human validation (G1) and ethics and consent route (G2): UNRESOLVED | The annotation protocol and interface exist and are tested on textbook fixtures only; no human reviewer has been recruited and no human result exists (F9, F10) |
| No real-model variance (G3) | Every variance in the [power update](docs/power_analysis_phase1_3.md) is SIMULATED; N is a table, not frozen (F7) |
| Family independence (G5) | Providers and families are not assumed independent; measured only once live data exist |
| H3 weights open (F8) | The H3 loss SD in the power update uses illustrative weights |
| Correlated-failure baseline B1 vs the plan (W6) | The plan named a random-effects (case difficulty) model as the primary adjustment; the implementation follows the frozen P1 specification instead: B1 is a per-case shared difficulty estimated leave-pair-out from reviewers outside the pair, and is not estimable (reported as such) when fewer than three outside reviewers exist; k-of-n under B1 likewise |
| Pilot execution is not pooled | The live runner sends every condition separately; the pooled plan in the [pilot proposal](docs/live_pilot_proposal.md) needs a code change before any run; the evidence-blind control is not wired into execution; request order is recorded, not randomised (W10) |

### Engineering and provenance

| Limitation | Consequence |
|---|---|
| Overall coverage 93.72% vs the 95% target (directive section 13: **not met**) | Measured on Python 3.11, 3.12 and 3.13 in the local P4 acceptance runs (93.72% on each). Uncovered code is concentrated in `reporting.py` (58%; the Phase 1.2 report-section generators, exercised by `phase12-report --check` and the CI reproducibility job but not under coverage), `cli.py` (77%; command bodies run in the reproducibility job), `statistics.py` (80%; `power_analysis` behind the Phase 1.2 report), `label_audit.py` (86%; pooled probe and audit markdown), `dataset_v2.py` (96%) and `__main__.py` (0%). No `pragma: no cover` and no assertion-free tests were added to raise the number. Risk: a regression in those report paths is caught by the reproducibility checks (MATCH/MISMATCH), not by unit tests |
| Live-execution gate | `live_runner.py` and `providers/live.py`: 99% branch coverage, gate 99% met |
| experiment_003 manifest provenance | `source.commit` is `not-a-git-checkout` (the run was made in a working copy without git), and its package-tree hash predates the `reporting.py` report section added afterwards; the four content hashes reproduce with the committed code |
| experiment_002 pinned manifest | Names commit `54be92b`, which is not on GitHub (errata D3/D4); the content hashes reproduce |
| `reproduce` without `--config` | Uses the experiment_001 config; on the experiment_002 run it reports MISMATCH (exit 1). This is the documented negative control, not a defect |
| Python versions (F15, open) | `requires-python = ">=3.11"` claims versions CI does not test (3.14 and later); CI tests 3.11–3.13 |
| CI for the P4 commit | Not claimed in any committed file; it can only be reported after the commit runs |

## Phase 1.2: dataset 0.2 and new analyses

| Issue | Consequence |
|---|---|
| Still no live data | Experiment 002 is SIMULATED like experiment 001; nothing in Phase 1.2 is evidence about AI models, and no public research claim may rest on it |
| Dataset 0.2 is provisional and small | 240 cases (144 evaluation, 72 corrupted); synthetic, template-based, one author. Its version string says `provisional` on purpose |
| A small surface leak cannot be excluded in 0.2 | Every primary classifier CI contains 0.5, but the CIs reach about 0.60 on the official seed and 0.56 in the pooled probe. "No detectable leak at these sizes", not "leak-free" |
| The audit is not on untouched data | The official seed was audited three times during design (two earlier generator versions failed and were fixed; report section 3.5). The pooled probe uses seeds 1 to 8, which guided the design. A confirmatory dataset should be generated once from a seed fixed in advance |
| The judge shares the generator's author and vocabulary | It is a separate implementation that reads evidence only, but it encodes the same reading of what is correct (closed hedge lexicons, claim formats). A human annotation sample is still needed |
| Interpretive stratum is tiny | 12 of 120 corrupted cases (8 in evaluation); stratified results there are anecdotes |
| Condition E is still advantaged by construction | The mock reviewers detect only through the verifier's own check families. Verifier 1.0.0 misses all interpretive errors and logic citation errors and was not changed; see report section 7 |
| Power analysis rests on simulated variance | SDs from the SIMULATED experiment_001 run plus a sensitivity range; real reviewer variance and abstention are unknown. N is not frozen |
| Exploratory stratified comparisons | Unadjusted p-values within strata; not confirmatory |
| Human resolution of escalations does not exist | `human_resolved` is a placeholder (`available: false`); the escalation-as-detection value is an upper bound only |
| experiment_002 records (corrected in Phase 1.3) | Phase 1.2 committed only the content-hash manifest. Phase 1.3 commits the full SIMULATED records and figures in `results/mock/experiment_002-mock-20261201T190003Z-717d5ef9/` (the rebuildable `audit.sqlite` index excepted); the pinned manifest is kept. CI re-runs the config against both. If the generator, simulator or dependency versions change, the hashes stop matching and the check fails |
| experiment_002 provenance | Its manifest names `source.commit` `54be92b`, a local commit that was never published on GitHub, and a package tree hash (`962796ee…`) that differs from the published Phase 1.2 code (`22489156…` at `d8f0f07`). The four content hashes reproduce with the published code; the manifest is a historical record and is not edited ([errata](docs/phase1_2_errata.md), D3 and D4) |
| Cross-validated AUCs below 0.5 | An artefact of exactly balanced designs (report section 5.1), not a signal; the dev-to-eval protocol is primary |

## Summary of what the recorded mock run can and cannot show

| Issue | Consequence |
|---|---|
| All results are simulated; H1 and H4 are inputs of the mock simulator | No result here is evidence about AI models |
| Condition E's advantage is built into the dataset | E (86.7%) and F (90.0%) leading A to D says nothing about verifiers versus models |
| D vs A by domain does not match the design description | Simulator noise plus a documentation error about where independent evidence helps; not support for H3 |
| Answer-class shortcut in compliance and logic (open in 0.1.0, corrected in 0.2) | A label-blind heuristic can score well on 0.1.0; 0.1.0 must not be used for live runs |
| F's escalations are scored as rejections (metric definitions v1) | F's EDR falls from 90.0% to 56.1% if escalations count as abstentions; separated in v2 |
| Unanimous-accept aggregation | Raises B's FRR from 0% to 28.3% |
| 60 corrupted evaluation cases | Underpowered: D - A = +9.4 points, 95% CI +0.6 to +18.9, Holm p = 0.28 |
| Budgets matched on reviewer count, not tokens | D and D5 read more evidence than A and B |
| One prompt, pre-decomposed claims, one author | Results are fragile to wording and construction choices |
| IDT | Out of scope for this software; nothing here measures it |

## Applies to everything in Phase 1

- **All results are simulated.** The recorded run uses the mock provider. Its reviewer skill,
  correlation, abstention and cost are parameters in `configs/experiment_001.json`. The run
  checks the software and the metrics; it is not evidence about AI models.
- **Hypotheses H1 and H4 are encoded, not tested, in mock mode.** The simulator gives
  same-family reviewers a shared latent "blind spot" (`rho_family`) and all reviewers a
  smaller common one (`rho_common`). Observing correlated failure in mock output only shows
  that the metric recovers an input.
- **No live experiments, no human participants.** Nothing here speaks to the human
  Intelligence Dependency Threshold.

## Dataset

- **Small sample.** 200 cases; the evaluation split has 60 corrupted and 60 correct cases.
  Detecting a 10-point paired difference at 80% power needs roughly 155 corrupted cases
  (normal approximation to McNemar, about 20% discordant pairs). In the recorded run D - A is
  +9.4 points with a 95% cluster-bootstrap CI of +0.6 to +18.9 and Holm-adjusted p = 0.28.
- **Synthetic and template-based.** Cases come from a small number of templates with fictional
  entities. Real analytical outputs are longer, messier and less structured. Results will not
  transfer directly to real work.
- **Condition E's advantage is built in.** Using all evidence, the deterministic verifier
  decides 187 of the 200 cases correctly (all 100 correct candidates accepted, 87 of 100
  corrupted candidates rejected). The 13 corrupted cases outside the rules are all document
  extraction. On the evaluation split this gives E an EDR of 100% in math, logic and compliance
  and 46.7% (21/45 observations) in extraction, with 83% claim coverage. E's lead in the
  recorded run is therefore a property of how the dataset was built, not a finding.
- **Answer-class shortcut (known leak in 0.1.0; corrected in dataset 0.2, still present in the frozen 0.1.0-pilot).** Corrupted candidates never
  give the answer "insufficient" in compliance (evaluation split: 8 correct, 0 corrupted) or
  "Cannot be determined" in logic (6 correct, 0 corrupted). On the evaluation split a heuristic
  that never looks at the evidence ("reject every compliance answer of 'sufficient' and every
  logic answer of 'Yes'") reaches EDR 15/15 with FRR 7/15 in compliance and EDR 12/15 with
  FRR 6/15 in logic. The mock reviewer does not use this shortcut, so mock results are not
  affected, but a live model could exploit it. Fixing it needs a new dataset version (generator
  and error-taxonomy change), which requires founder approval; until then
  `tests/test_integrity.py` pins the shortcut and a strict expected-failure test will start
  failing once it is removed. (Phase 1.2: dataset 0.2 corrects this; 0.1.0 is frozen, so the
  pinned and strict expected-failure tests stay on 0.1.0. The Phase 1.2 audit also found that
  with 800 training cases from other seeds, the vocabulary of 0.1.0 candidates predicts the label
  with ROC-AUC 0.85; see the next item and report section 5.) No other leak was found: labels, injected canary values, case
  ids and dataset order do not reach any reviewer under any condition or aggregation rule.
- **Case ids correlate with labels by chance.** In math, the numeric part of the case id is
  correlated with being corrupted (Spearman 0.41, p = 0.003, n = 50). Ids are assigned after a
  uniform random permutation, so this is a chance realisation; ids are not shown to reviewers.
- **Construction bias.** The same author designed the error classes, the generator, the
  deterministic verifier and the mock reviewer. Errors were chosen partly because they can be
  injected and checked. That favours rule-based verification (Condition E).
- **Structured claims.** Candidate outputs come pre-decomposed into typed claims. Real outputs
  would need claim extraction, which is itself error-prone and would lower verifier coverage.
- **Unequal evidence value, and the earlier description was wrong.** Phase 1 documentation said
  the D vs A effect should concentrate in extraction. The evidence design says otherwise:
  independent evidence adds a new failing check in 12 of 15 corrupted compliance evaluation
  cases, 2 of 15 in extraction, and 0 in logic and math. Over 40 simulator seeds the mean
  D - A difference is +0.271 in compliance (SD 0.086), +0.019 in extraction (0.080), -0.014 in
  logic (0.084) and +0.004 in math (0.084). The recorded run (+0.311, -0.044, +0.111, 0.000)
  is within simulator noise; logic's +0.111 is chance. The simulator was not retuned. Mock D vs A
  is not support for H3.
- **Error classes are unevenly represented.** Some classes have 6 or 7 cases in total, which
  is too few for class-level conclusions.
- **Surface leakage is low but not zero.** The cross-validated surface-feature AUC is 0.557
  overall and 0.63 for compliance; a model could exploit residual style differences.
  *Correction (Phase 1.2):* "low" understated it. Trained on 800 cases generated with other seeds
  and tested on 800 more, vocabulary features reach ROC-AUC 0.846 [0.820, 0.870] (logic 0.977),
  and dev-to-eval on the official data gives 0.625 for vocabulary and 0.669 for answer class.

## Design and measurement

- **Model diversity is not independence.** Different providers may share data, methods and
  evaluation conventions. Training-data independence is not known and is not claimed.
- **Unequal computational budgets.** Conditions are matched on reviewer count where it matters
  (B vs C, A vs D, B vs D5), not on tokens. D and D5 read more evidence.
- **Aggregation rule changes the trade-off.** Unanimous-accept (any rejection rejects) raises
  B's EDR from 50.0% to 70.6% but its FRR from 0% to 28.3% (51/180); C and D5 behave the same
  way (FRR 26.7% and 21.1%). Majority vote is primary, chosen before the run.
- **Unequal model capabilities.** In live mode, diverse models will differ in capability.
  A difference between B and C may reflect capability rather than diversity.
- **Prompt sensitivity.** A single prompt (`reviewer-v1`) is used. Live results may change with
  wording. Prompts must be frozen on the development split before evaluation.
- **Model nondeterminism and API updates.** Live models change without notice and sampling
  is not fully reproducible even with a seed. Live runs record model ids, dates and raw
  responses, but cannot guarantee bit-for-bit reproduction.
- **Escalation needs humans (v1 definitions; Phase 1.2 separates escalation in v2).** Condition F escalates disagreements (69 of 360 observations,
  19.2%); Phase 1 has no human to resolve them. Scoring escalations as rejections flatters F:
  if they count as abstentions, F's EDR falls from 90.0% to 56.1% and its FRR from 4.4% to 0%.
  The dashboard shows both readings.
- **Shared author.** The frameworks, dataset, verifier, simulator and analysis were all built
  by one person. External review of the dataset is planned before live runs.
- **Confidence semantics.** Calibration uses each reviewer's stated confidence, converted to a
  probability that the candidate is correct. Models may not use confidence numbers
  consistently, and the deterministic verifier has no confidence at all.
- **Partial detection.** A rejection counts toward the error detection rate even if the
  reviewer flagged the wrong claim. Localised detection is reported separately.
- **Latency and cost in mock mode are simulated.** They follow a fictional rate card and a
  log-normal latency model.

## Statistics

- **Repeated measures.** Trials and reviewers on the same case are not independent. The case
  is the unit of analysis: intervals use a cluster bootstrap over cases and tests use per-case
  means. Pooled observation counts in tables (for example 180 = 60 cases x 3 trials) are not
  independent samples.
- **Pre-specified comparisons only.** Holm correction is applied over the nine comparisons in
  the config. With m = 9 the power for 10-point effects is low at the current sizes (report
  section 6); a smaller pre-registered family is proposed. Slices by domain, difficulty and error class are descriptive and uncorrected.
- **Significance in mock mode is meaningless as evidence.** p-values in the recorded run test
  differences between simulated conditions whose parameters were chosen by hand.

## Engineering (Phase 1.1)

- **Live mode has never been run against a real API.** Its controls are tested only with fake
  transports. Wire formats, pricing, rate limits and error bodies of real services may differ.
  Live runs are refused on CI runners.
- **Records are overwrite-protected and verifiable, not tamper-proof.** Run directories are
  never overwritten, and the manifest stores SHA-256 hashes that `reproduce` and the dashboard
  check. Anyone with write access can still edit a record and its hash together. Tamper
  evidence would need the hashes published elsewhere (for example in a signed commit or an
  external timestamp). See [docs/reproducibility.md](docs/reproducibility.md).
- **Cost accounting is conservative, not exact.** When a provider returns no usage, times out,
  returns a server error or an unreadable body, the request is charged at its upper-bound
  estimate. Recorded spending is therefore biased upward; rate-limit (429) and other client-error responses are charged nothing because they are normally not billed.
- **Cross-version reproducibility covers CPython 3.11 to 3.13 on Linux** with the dependency
  versions recorded in the manifest. Figures are byte-identical only with the same matplotlib
  version.
