# Limitations

Read these before interpreting any number in this repository.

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
  Intervals are wide and the study is underpowered for differences of about 10 points.
- **Synthetic and template-based.** Cases come from a small number of templates with fictional
  entities. Real analytical outputs are longer, messier and less structured. Results will not
  transfer directly to real work.
- **Construction bias.** The same author designed the error classes, the generator, the
  deterministic verifier and the mock reviewer. Errors were chosen partly because they can be
  injected and checked. That favours rule-based verification (Condition E).
- **Structured claims.** Candidate outputs come pre-decomposed into typed claims. Real outputs
  would need claim extraction, which is itself error-prone and would lower verifier coverage.
- **Unequal evidence value.** Independent evidence adds information in compliance and
  extraction and only restates it in math and logic (a deliberate negative control).
- **Error classes are unevenly represented.** Some classes have 6 or 7 cases in total, which
  is too few for class-level conclusions.
- **Surface leakage is low but not zero.** The cross-validated surface-feature AUC is 0.557
  overall and 0.63 for compliance; a model could exploit residual style differences.

## Design and measurement

- **Model diversity is not independence.** Different providers may share data, methods and
  evaluation conventions. Training-data independence is not known and is not claimed.
- **Unequal computational budgets.** Conditions are matched on reviewer count where it matters
  (B vs C, A vs D, B vs D5), not on tokens. D and D5 read more evidence.
- **Unequal model capabilities.** In live mode, diverse models will differ in capability.
  A difference between B and C may reflect capability rather than diversity.
- **Prompt sensitivity.** A single prompt (`reviewer-v1`) is used. Live results may change with
  wording. Prompts must be frozen on the development split before evaluation.
- **Model nondeterminism and API updates.** Live models change without notice and sampling
  is not fully reproducible even with a seed. Live runs record model ids, dates and raw
  responses, but cannot guarantee bit-for-bit reproduction.
- **Escalation needs humans.** Condition F escalates disagreements; Phase 1 has no human to
  resolve them. Scoring escalations as rejections flatters F; the sensitivity analysis scores
  them as abstentions.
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
  the config. Slices by domain, difficulty and error class are descriptive and uncorrected.
- **Significance in mock mode is meaningless as evidence.** p-values in the recorded run test
  differences between simulated conditions whose parameters were chosen by hand.
