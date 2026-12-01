# Reproducibility

## What every run records

`results/{mock|live}/<run_id>/manifest.json`:

| Field | Content |
|---|---|
| `experiment_id`, `run_id`, `mode`, `label`, `simulated` | identity and mode |
| `dataset` | version, split, path, split sha256, combined dataset hash, case count |
| `config_hash`, `config` | sha256 of the canonical config and the config itself (including mock profiles) |
| `source` | git commit (or `not-a-git-checkout`) and a sha256 over every package source file |
| `providers` | reviewer key, provider, exact model id, simulated flag |
| `prompt_version`, `sampling`, `seed`, `trials` | prompt and sampling settings |
| `conditions` | reviewer lists, evidence access, aggregation |
| `verifier_version`, `scoring_method`, `escalation_policy` | how decisions were scored |
| `api_failures`, `invalid_responses`, `total_requests`, `cost_usd_total`, `cost_is_simulated` | execution summary |
| `dependencies` | Python and library versions |
| `execution` | UTC start, finish, wall time |
| `content_hashes` | sha256 of the four deterministic artifacts |

`reviewer_records.jsonl` holds one row per reviewer call (and per verifier run) with the
raw response, the parsed verdict, confidence, flagged claims, issues, evidence references,
status, attempts, tokens, latency and cost. `decisions.jsonl` holds every scored decision.
`metrics.json` and `statistics.json` hold the analysis; `report.md` is a readable summary.
`audit.sqlite` (not committed) indexes records and decisions for SQL queries.

## Immutability

Run directories are created with exclusive creation and files are opened in exclusive mode.
Re-running never overwrites a completed run. Mock runs go to `results/mock/`, live runs to
`results/live/`.

The committed run's `source.commit` reads `not-a-git-checkout` because it was produced
before the first commit; `source.package_tree_sha256` identifies the exact code.

## Reproducing Phase 1

```bash
pip install -r requirements-lock.txt && pip install --no-deps -e ".[dev]"
oversight-lab generate-dataset --check        # dataset hash must match datasets/MANIFEST.json
oversight-lab validate-dataset
oversight-lab reproduce --run results/mock/<run_id>   # all four content hashes must MATCH
```

Expected dataset hashes (seed 20261201, dataset `0.1.0-pilot`):

| File | sha256 |
|---|---|
| combined dataset hash | `fe2a2fc9f53b2a8a76f28560785b1d5c83c956a96afb9ec410ff9436c80f5ad8` |
| `development/development.jsonl` | `261da015a87e157b7afd0dfb2a02c5da1eceae33c1b8c0dbdbfe9a1784960081` |
| `evaluation/evaluation.jsonl` | `2e4b496e85584e5363a7556fc73663ef90050c061a49a7145848c9f6fd455117` |

## Scope of determinism

- **Dataset**: fully determined by the seed and generator version. NumPy's `SeedSequence`
  and PCG64 streams are stable across platforms.
- **Mock runs**: fully determined by the config (including the run seed) and the dataset.
  Every simulated draw is derived from a SHA-256 of its call context, so results do not
  depend on execution order. Floating-point statistics (bootstrap, Wilcoxon) are rounded and
  were verified with the versions in `requirements-lock.txt`; other library versions may
  differ in the last digits, which is why CI pins them for the reproduction job.
- **Live runs**: not bit-for-bit reproducible. Providers change models, sampling is not fully
  deterministic, and seeds are honoured only by some APIs. Raw responses are preserved so
  the analysis is reproducible even when the responses are not.
