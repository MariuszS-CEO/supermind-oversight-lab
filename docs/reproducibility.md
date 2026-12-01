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

## Overwrite protection, integrity verification, tamper-proof storage

These are three different guarantees; only the first two are provided.

1. **Overwrite protection (provided).** Run directories are created with exclusive creation
   and files are opened in exclusive mode. Re-running never overwrites a completed run, and a
   directory holding partial artifacts without a manifest is refused. Mock runs go to
   `results/mock/`, live runs to `results/live/`. Live runs also hold an exclusive `RUN.lock`.
2. **Integrity verification (provided).** The manifest records SHA-256 hashes of the four
   deterministic artifacts. `oversight-lab reproduce` re-executes a mock run and compares;
   loading a run (CLI, report, dashboard) recomputes the hashes and flags any mismatch. Live
   checkpoint entries each carry their own SHA-256.
3. **Tamper-proof storage (not provided).** Anyone with write access can change a record and
   its hash together. Tamper evidence would need the hashes held somewhere the editor cannot
   change (a signed commit, a release attestation or an external timestamp).

A run is labelled SIMULATED if its manifest says so *or* any provider or reviewer record in it
is simulated, so a mock run whose manifest was edited to claim "live" is still shown as
SIMULATED. Incomplete or failed runs are listed but never presented as results.

## Numeric discipline (Phase 1.1)

Phase 1 CI failed on Python 3.11: some `p_correct` values differed in the fourth decimal,
because Python 3.12 changed the builtin `sum()` of floats to compensated summation and the
results were rounded from binary floating point. Since 0.1.1 every recorded aggregate goes
through `oversight_lab/numeric.py`: inputs are converted to `Decimal` via their shortest
`repr`, probabilities are normalised to six decimals, and results are rounded half-even.
Float sums elsewhere use `math.fsum`, which is exactly rounded on every version.

Verified on Linux with CPython 3.11.18, 3.12.16 and 3.13.18, each with the latest dependency
versions that pip resolved on 2026-12-01 (numpy 2.4 on 3.11 and 2.5 on 3.12 and 3.13; scipy
1.17 and 1.18): `generate-dataset --check` matches and `reproduce` matches all four content
hashes on every version.

The committed run's `source.commit` reads `not-a-git-checkout` because it was produced (and in 0.1.1 regenerated)
outside a git checkout; `source.package_tree_sha256` identifies the exact code.

## Reproducing Phase 1

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-lock.txt && pip install --no-deps -e .
pip install pytest pytest-cov ruff mypy   # only needed to run the tests
oversight-lab generate-dataset --check        # dataset hash must match datasets/MANIFEST.json
oversight-lab validate-dataset
oversight-lab reproduce --run results/mock/experiment_001-mock-20261201T165841Z-c8fd91c9
                                              # all four content hashes must MATCH
```

Expected dataset hashes (seed 20261201, dataset `0.1.0-pilot`):

| File | sha256 |
|---|---|
| combined dataset hash | `fe2a2fc9f53b2a8a76f28560785b1d5c83c956a96afb9ec410ff9436c80f5ad8` |
| `development/development.jsonl` | `261da015a87e157b7afd0dfb2a02c5da1eceae33c1b8c0dbdbfe9a1784960081` |
| `evaluation/evaluation.jsonl` | `2e4b496e85584e5363a7556fc73663ef90050c061a49a7145848c9f6fd455117` |

Expected content hashes of the recorded run (regenerated in 0.1.1 under the same run id):

| Artifact | sha256 |
|---|---|
| `decisions.jsonl` | `037694f3bf77c0b28ebf40e6228928e390043b2fc70ad3165012944bba5f0d3a` |
| `metrics.json` | `3e817a67bc479635b237755ba5eb583c63737966e7b9276a02e2e4b8c582ac59` |
| `reviewer_records.jsonl` | `a8c301c5e916a3985e3a926a67d88c5d2b7111c2597247a88ed303ed0211c759` |
| `statistics.json` | `4157e990d04cbbc95f7d51138e20eec1ca9f5c1482349b475411b59e86eaa86e` |

Phase 1 (0.1.0) recorded `decisions.jsonl` as `d504b35e...` and `metrics.json` as
`c127879f...`; only `p_correct` values (by 0.0001) and three reliability-diagram bin means
differ. Figures are byte-identical when regenerated with the matplotlib version in the
manifest (`tests/test_experiment.py`).

## Scope of determinism

- **Dataset**: fully determined by the seed and generator version. NumPy's `SeedSequence`
  and PCG64 streams are stable across platforms.
- **Mock runs**: fully determined by the config (including the run seed) and the dataset.
  Every simulated draw is derived from a SHA-256 of its call context, so results do not
  depend on execution order. Floating-point statistics (bootstrap, Wilcoxon) are rounded and
  were verified with the versions in `requirements-lock.txt` and with the newer versions listed
  above; other library versions may still differ in the last digits, which is why CI pins
  them for the reproduction job.
- **Live runs**: not bit-for-bit reproducible. Providers change models, sampling is not fully
  deterministic, and seeds are honoured only by some APIs. Raw responses are preserved so
  the analysis is reproducible even when the responses are not.
