# Architecture and critical review

## Data flow

```
                 seed
                  |
   dataset_generator ──(scenario)──> error_injection ──> Case (ground truth + labels)
                                                            |
                                         authorized_view(case, evidence_access)
                                                            |
                                                      ReviewerView  (no labels)
                    ┌───────────────────────┬───────────────┴──────────────┐
                 reviewers.review       independent_verifier.verify      (both)
                 └─ providers: mock │ live                                 |
                    ┌───────────────┘                                      |
                consensus.aggregate                         consensus.hybrid_decision
                    └───────────────────────┬──────────────────────────────┘
                                         Decision
                                            |
                               scoring.score(case, decision)   <── ground truth enters here only
                                            |
                         metrics ── statistics ── reporting ── dashboard
                                            |
                           records: results/{mock|live}/<run_id>/  (overwrite-protected)
```

## Modules

| Module | Responsibility |
|---|---|
| `schemas.py` | Pydantic models; the `Case` / `ReviewerView` boundary |
| `dataset_generator.py` | Fictional scenarios, quotas, splits, I/O, manifest, leakage audit |
| `error_injection.py` | Shared renderers, 12 corruption operators, ground-truth validation |
| `dataset_v2.py` | Dataset 0.2 generator (Phase 1.2): balanced answer classes, three corruption families, matched pairs |
| `label_audit.py` | Answer-class purity, independent evidence-only judge, label-blind surface classifiers, pooled probe |
| `independent_verifier.py` | Condition E rules; operates on `ReviewerView` only; does not import the generator |
| `reviewers.py` | Prompt (`reviewer-v1`), response contract and parser, bounded retries |
| `providers/base.py` | Provider protocol; the core depends only on this |
| `providers/mock.py` | Simulated reviewers (Gaussian-copula correlation model) |
| `providers/live.py` | `chat_completions` and `messages_api` adapters; `LiveGuard` (reservation against ceilings, pacing, `Retry-After`, emergency stop); CI refusal |
| `live_runner.py` | live run orchestration: run lock, append-only checkpoint with per-entry hashes, resume without re-sending |
| `numeric.py` | decimal arithmetic and half-even rounding for recorded values (identical on CPython 3.11 to 3.13) |
| `dashboard_data.py` | every number the dashboard shows, testable without Streamlit |
| `live_runner.py` | Cost estimate, authorisation, checkpoint and resume |
| `consensus.py` | Aggregation rules and the Condition F policy |
| `scoring.py` | Ground-truth scoring with separate abstention, invalid, failure outcomes |
| `metrics.py`, `statistics.py` | Section 6 and 7 of METHODOLOGY |
| `experiment.py` | Orchestration of trials x conditions x cases; manifest |
| `records.py` | Overwrite-protected run directories, hashing, run state, integrity verification, simulation evidence, SQLite audit index, loading |
| `reporting.py` | Markdown report, figures, PNG metadata stripping |
| `cli.py` | `oversight-lab` commands |

Design choices:

- **No orchestration framework.** Conditions are fixed and stateless per case; a loop is
  easier to audit. LangGraph or similar can be added if Phase 2 introduces debate or adaptive
  escalation.
- **JSONL as the record of truth, SQLite as an index.** JSONL diffs and hashes cleanly;
  `audit.sqlite` is rebuilt per run for ad-hoc SQL and is not committed.
- **Determinism.** Every simulated draw is keyed by a hash of (run seed, trial, condition,
  reviewer, case, attempt). No wall-clock value enters the hashed artifacts.
- **Live adapters use the standard library** (`urllib`), so the core has no provider SDK
  dependency.

## Critical review

### Methodological weaknesses

1. **Simulation cannot test the core hypotheses.** H1 and H4 concern how real models fail
   together. The mock reviewer's correlation structure is chosen by hand. Mock mode is a
   pipeline test and a check that metrics recover known structure, nothing more.
2. **The benchmark is shaped by what can be injected and checked.** Most error classes are
   local, structured and rule-checkable. Real oversight failures are often about framing,
   omitted context or wrong problem definition. The dataset under-represents those, which
   inflates the apparent value of deterministic verification.
3. **Pre-decomposed claims.** Candidates arrive as typed claims. A real verifier would have
   to extract claims from prose first, which lowers coverage and adds its own errors.
4. **Single prompt.** Results in live mode would be conditional on `reviewer-v1`.
5. **Escalation without a human.** F's benefit depends on who resolves escalations and at what
   cost. Phase 1 cannot measure that.

### Experimental confounds

| Comparison | Confound | Mitigation in Phase 1 |
|---|---|---|
| D vs A, D5 vs B | More evidence also means more input tokens | Tokens reported per condition; math and logic act as negative controls (independent evidence adds no information there) |
| C vs B | Diverse models differ in capability as well as identity | Matched reviewer count; per-model marginal miss rates reported. Live mode should add a capability baseline per model (Condition A per model) before attributing differences to diversity |
| E vs B | E gets the independent evidence that B does not | Compare E with D5 as well; both see the same evidence |
| F vs A | F combines evidence, rules, escalation and scoring policy | F vs E isolates the AI reviewer plus escalation; sensitivity analysis for escalation scoring |
| B rules | Aggregation rule changes EDR and FRR together | Unanimous-accept (any rejection rejects), majority and confidence-weighted reported on identical responses |

### Data leakage risks

- **Label leakage to reviewers.** Prevented structurally (`ReviewerView`) and tested.
- **Style leakage.** Corrupted outputs might differ in length or tone. Audited with a
  surface-feature classifier (AUC 0.557 overall); assertive decoys added to correct cases.
  Residual risk remains, highest in compliance (0.63).
- **Evidence leakage.** Independent evidence must not contain the answer. The math and logic
  independent items contain the same inputs, not the computed result; the extraction register
  contains values that a reviewer could match, which is the intended evidence effect.
- **Answer-class leakage (found in Phase 1.1, open).** Corrupted candidates never give the
  "insufficient" (compliance) or "Cannot be determined" (logic) answer, so the answer class
  alone predicts some labels. Needs a dataset revision; pinned by `tests/test_integrity.py`.
- **Identifier and order leakage.** Case ids and dataset order never reach a reviewer: each
  request holds one case and no id (tested). Ids correlate with labels by chance in math.
- **Generator/verifier common mode.** Same author, same assumptions. Hand-computed fixtures in
  tests; the verifier does not import generator code. An external reviewer of the dataset is
  recommended before Phase 2.
- **Development/evaluation leakage.** Prompts must be frozen on the development split. Live
  runs should log which split was used; the config pins the evaluation split hash.
- **Case ids.** Ids are assigned after shuffling and carry no correctness information.

### Statistical limitations

- 60 corrupted evaluation cases: 95% intervals on EDR are roughly +/- 0.1. A 10-point paired
  difference needs about 155 corrupted cases for 80% power (normal approximation to McNemar,
  20% discordance).
- Trials on the same case are strongly dependent, especially when a shared blind spot exists.
  Per-case averaging and cluster bootstrap handle this; pooled counts in tables do not.
- Nine Holm-corrected comparisons; slices are exploratory.
- Calibration estimates from a few hundred probabilities are noisy, and confidence numbers
  may not be comparable across models.

### Security

- API keys are read from environment variables only; `.env` and `configs/providers.json`
  are git-ignored; tests assert the example providers file contains no key material.
- Live mode needs three independent opt-ins and refuses to run without non-zero prices.
- Base URLs come from local config; do not point them at untrusted endpoints, since
  prompts include the full evidence.
- The dashboard is for local use and has no authentication. Do not expose it on a network
  with live, unpublished results.

### What Phase 1 does not claim

- Nothing about how any real AI model behaves.
- No support for or against H1-H6.
- No measurement of a human Intelligence Dependency Threshold.
- No definition of OIM. Delta_ind is a candidate indicator only.
- No novelty claim for IDT or OIM relative to prior work (see literature).
- No production-scale or real-world performance claim.
