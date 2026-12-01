# Changelog

All notable changes are recorded here. Versions follow semantic versioning while the
project is pre-1.0; the dataset has its own version (`0.1.0-pilot`).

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
- Mock provider; live OpenAI-compatible and Anthropic Messages adapters with cost and
  request ceilings, retries, pacing, checkpoint/resume and emergency stop (not exercised
  against real APIs).
- CLI (`oversight-lab`), Markdown report, figures, Streamlit dashboard.
- One recorded mock run of Experiment 001, reproducible bit for bit.
- Documentation: research programme, methodology, limitations, architecture and critical
  review, IDT, OIM, protocol, reproducibility, verified literature.

### Not done (by design)
- No live model runs, no human-participant data, no composite OIM score, no license.
