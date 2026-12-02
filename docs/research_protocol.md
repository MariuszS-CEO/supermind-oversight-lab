# Research protocol

## Experiment 001 — Correlated Oversight Failure

**Primary question.** Does adding AI reviewers improve error detection, or can shared
dependencies produce misleading confidence?

**Pre-specified before any live data:**

| Item | Specification |
|---|---|
| Dataset | `0.1.0-pilot`, evaluation split, sha256 pinned in `configs/experiment_001.json` |
| Conditions | A, B, C, D, D5, E, F (README table) |
| Primary outcome | Error detection rate (EDR) per condition, case-level |
| Secondary outcomes | FAR, FRR, localised EDR, false consensus, correlated failure, disagreement, calibration, latency, tokens, cost, coverage, escalation |
| Comparisons | The nine in `configs/experiment_001.json`, Holm-corrected; four are Delta_ind candidates |
| Primary test | two-sided paired sign-flip permutation test on per-case EDR differences |
| Intervals | cluster bootstrap over cases, 95% |
| Trials | 3 per condition; seed recorded; temperature 0.7 |
| Escalation scoring | rejection (primary), abstention (sensitivity) |
| Exclusions | none; invalid responses and failures are outcomes, not exclusions |

**Order of work for live mode.**

1. Run on the development split only, with a small budget, to check parsing and prompt
   behaviour. Changes to the prompt bump `PROMPT_VERSION`.
2. Freeze the prompt, model identifiers and config; record the config hash.
3. Run `oversight-lab estimate`; obtain founder approval for the projected cost.
4. Run once on the evaluation split. Do not re-run selectively. Report every completed run,
   including failed or inconclusive ones.
5. If a run is stopped (budget, emergency stop), resume it with `--resume`; do not start a
   fresh run to replace an unfavourable partial one.

**Reporting rules.** Report all pre-specified comparisons whatever their direction. Label
exploratory slices as exploratory. Do not describe consensus as ground truth or model
diversity as independence. Mock results are never reported as findings.

## Experiment 002 — Experiment 001 on dataset 0.2 (Phase 1.2, mock only)

Config [`configs/experiment_002.json`](../configs/experiment_002.json): the conditions,
reviewers, mock profiles, seed and nine Holm-corrected comparisons of experiment 001, on the
144-case evaluation split of dataset `0.2.0-provisional`, three trials. Escalation is a
separate outcome (metric definitions v2) and never counts as detection. Exploratory paired
comparisons (unadjusted) are reported within verifiability class, corruption scope and domain.
Its purpose is to check the pipeline on the new dataset; its results are SIMULATED and test no
hypothesis. A confirmatory protocol (sample size, comparison family, Condition E strata,
once-only dataset seed) is proposed in [phase1_2_report.md](phase1_2_report.md), sections 6, 7
and 12, and needs founder approval before any live run.

## Phase 3 — Human verification and IDT (outline only; not started)

No human-participant data may be collected until all of the following exist and are approved:

1. **Protocol** with research questions, design (for example within-subject manipulation of
   task complexity, time budget, evidence access and AI assistance), sample-size
   justification, primary outcomes (detection accuracy, confidence, time) and analysis plan.
2. **Ethics review.** Determine which review applies (an institutional review board,
   independent ethics committee, or equivalent for the jurisdiction) and obtain it. The lab
   currently has no institutional affiliation, so an external review route must be arranged.
3. **Informed consent** describing purpose, tasks, deliberate errors in AI outputs (with
   debriefing afterwards), time, compensation, right to withdraw and data handling.
4. **Privacy safeguards**: minimal personal data, pseudonymous ids, separate storage of any
   identifying data, retention limits, no sensitive categories, compliance with applicable
   data-protection law.
5. **Participant welfare**: no deception beyond the disclosed possibility of erroneous AI
   outputs; debrief explaining which outputs were wrong.
6. **Data management**: how data will be published (aggregate only, or de-identified
   records), who can access raw data.
