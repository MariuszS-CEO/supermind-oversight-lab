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

## Reproducing Phase 1.2

```bash
oversight-lab generate-dataset --version 0.2 --check
oversight-lab validate-dataset --dataset datasets/v0.2 --independent
oversight-lab validate-dataset --independent          # 0.1.0-pilot, judge included
oversight-lab reproduce --config configs/experiment_002.json \
  --manifest results/pinned/experiment_002-mock-20261201T190003Z-717d5ef9.manifest.json
oversight-lab reproduce --config configs/experiment_002.json \
  --run results/mock/experiment_002-mock-20261201T190003Z-717d5ef9   # Phase 1.3
oversight-lab phase12-report --check
```

Expected dataset hashes (seed 20261202, dataset `0.2.0-provisional`):

| File | sha256 |
|---|---|
| combined dataset hash | `ae5cc102f006929dbcc72a509fd5d6496789ffea1ecb877e5fa1219d33d38d76` |
| `v0.2/development/development.jsonl` | `5ff6dccacffe2a52d518f722a68e6fecbe3d89e7bdaf75c7ed5241b1a5ef1d96` |
| `v0.2/evaluation/evaluation.jsonl` | `1160725011f109718e9cfcd4da08015e49dcb9090d455fbe1ee99d39906f2683` |

Pinned content hashes of `experiment_002-mock-20261201T190003Z-717d5ef9` (SIMULATED):

| Artifact | sha256 |
|---|---|
| `decisions.jsonl` | `442bf19f1ca4fda92627ab0e46e55d475844a9f8ae25ec550361ef182e8d9c50` |
| `metrics.json` | `3bfde73b569eddc7e9e0d53f58387cc6a3390d5f838cd6f564e4d5f3e2950c23` |
| `reviewer_records.jsonl` | `0448f0947339a2170a75229f20cf155a493dcb392128883662d5af200356dee0` |
| `statistics.json` | `2bb38c505540d96012dae8c64bcce0658aee8beeff1b5533c1d2f7c36a1e999e` |

**Pinned manifest and, from Phase 1.3, committed records.** In Phase 1.2 only the run manifest
was committed, in `results/pinned/` (which `find_runs` ignores), and the full records were not
stored. Phase 1.3 commits them in
`results/mock/experiment_002-mock-20261201T190003Z-717d5ef9/` (`decisions.jsonl`,
`reviewer_records.jsonl`, `metrics.json`, `statistics.json`, `report.md`, and a `manifest.json`
byte-identical to the pinned one) with the six `figures/exp002_mock_*.png`: 12 files, 12,794,032
bytes. The complete local record set was 13 files, 18,225,328 bytes. The difference is the
rebuildable `audit.sqlite` index, which is not committed for any run. The pinned manifest is kept.
Two checks run in CI and in `scripts/reproduce_phase1.sh`: `reproduce --manifest` re-runs the
config from scratch and compares the four content hashes, and `reproduce --config
configs/experiment_002.json --run results/mock/experiment_002-…` re-runs it and compares with the committed files. Any change to
the generator, simulator or numeric dependencies breaks the match (by design).

**Provenance of experiment_002.** The manifest's `source.commit` is
`54be92b893620f14900167b2297c4dd00e679f1a`, a commit of the local working repository that was
never published on GitHub. Its `source.package_tree_sha256` (`962796ee…`) differs from the
package tree published in the Phase 1.2 commit `d8f0f07` (`22489156eec14598467604d23082a7055fca34234ab4937c4840d56c38686f82`);
only `oversight_lab/reporting.py` and `oversight_lab/label_audit.py` differ. The four content hashes
reproduce with the published code. The manifest is a historical record and is not edited; see
[phase1_2_errata.md](phase1_2_errata.md), D3 to D5.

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
