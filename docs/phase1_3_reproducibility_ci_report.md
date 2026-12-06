# Phase 1.3 reproducibility and CI verification report

Research direction and proposed frameworks: Mariusz Swita.
Copyright (c) 2026 Mariusz Swita. All rights reserved. No license has been granted.

All runs referred to here are mock (SIMULATED) or offline checks. No live model was called.
**This report does not claim a CI result for the P4 commit itself**; that result can only be
reported after the commit has run.

## 1. Commits and GitHub CI runs

Repository `MariuszS-CEO/supermind-oversight-lab`, workflow "CI" (lint and type-check; tests on
Python 3.11, 3.12 and 3.13; dataset and mock-run reproduction).

| Phase / step | Branch | Commit | CI run | Result |
|---|---|---|---|---|
| Phase 1.1 | `main` | `0c92aed` | 46710918954 | success, 5 of 5 jobs |
| Phase 1.2 (0.2.0) | `phase-1.2` | `d8f0f07` | 46728546226 | success, 5 of 5 jobs |
| Phase 1.3 P0 | `phase-1.3` | `69316cb`, then `a05bcdd` | 46766543863 | success |
| Phase 1.3 P1 | `phase-1.3` | `d9918a1` | 46770687517 | success, 5 of 5 jobs |
| Phase 1.3 P2 | `phase-1.3` | `f919ee9` | 46779735080 | success, 5 of 5 jobs |
| Phase 1.3 P3 | `phase-1.3` | `8f2a51f` | 46790434782 | success, 5 of 5 jobs (7:50:45–7:55:23 PM CT, 1 Dec 2026) |
| Phase 1.3 P4 | `phase-1.3` | not committed when this was written | — | not claimed |

`main` is still Phase 1.1 at `0c92aed` and `phase-1.2` is still at `d8f0f07`; no pull request
exists. Corrections to earlier CI statements are in the [Phase 1.2 errata](phase1_2_errata.md).

## 2. Local verification of the P4 tree

Run offline with `/workspace`-local virtual environments on CPython 3.11, 3.12 and 3.13 using the
acceptance script described in section 4 (a fresh copy of the tree for each version).

| Check | Python 3.11.18 | Python 3.12.16 | Python 3.13.18 |
|---|---|---|---|
| `ruff check`, `ruff format --check`, `mypy` (36 source files) | pass | pass | pass |
| `generate-dataset --check` for 0.1, 0.2 and 0.3 development | MATCH | MATCH | MATCH |
| `validate-dataset --independent` (0.1 and 0.2) | pass | pass | pass |
| `reproduce` experiment_001 (own config), experiment_002 (manifest and run), experiment_003 | MATCH on all four content hashes | MATCH | MATCH |
| Negative control: experiment_002 against the experiment_001 config | MISMATCH, exit 1 (expected) | same | same |
| `phase12-report --check`, `coverage-matrix --check`, `phase13-docs --check` | MATCH | MATCH | MATCH |
| `scripts/verify_dashboard.py --all` | pass | pass | pass |
| Refusals: confirmatory split without freeze; Dataset 0.3 written under `datasets/` | exit 2, exit 2 | same | same |
| `estimate` smoke / economical / recommended / expanded | exit 0 / 2 / 2 / 2 (expected: pooled execution not wired) | same | same |
| `pytest --cov --cov-branch` | 357 passed, 1 xfailed (pre-existing strict), 0 skipped | same | same |
| Live-execution coverage (`live_runner.py` + `providers/live.py`, gate 99%) | 99.14% | 99.14% | 99.14% |
| Overall package coverage (target 95%) | 93.72% (**not met**) | 93.72% | 93.72% |
| Look counter of generator 3.0.0; `look_1.json` sha256; pinned `code_sha256` of the six modules | 1; matches; match | same | same |
| Byte identity with the P3 tree (datasets, results, figures, COPYRIGHT, CI workflow, specs, errata, Phase 1.2 report, look-1 report, independent verifier, six pinned modules, experiment configs 001–003, pyproject) | identical | identical | identical |
| No `LICENSE`, no `license` field, no confirmatory split or freeze file, no `audit.sqlite` or `.coverage` in the tree | confirmed | confirmed | confirmed |

The estimate numbers are the same on every version: smoke 40 requests, $0.22 expected,
$0.61 upper bound; economical 2,340 / $1.71 / $4.83; recommended 9,000 / $51.46 / $142.11;
expanded 18,600 / $91.98 / $253.35 (see the [live-pilot proposal](live_pilot_proposal.md)).

## 3. Pinned hashes

| Artefact | Hash |
|---|---|
| Dataset 0.1.0-pilot `dataset_hash` | `fe2a2fc9f53b2a8a76f28560785b1d5c83c956a96afb9ec410ff9436c80f5ad8` |
| Dataset 0.2.0-provisional `dataset_hash` | `ae5cc102f006929dbcc72a509fd5d6496789ffea1ecb877e5fa1219d33d38d76` |
| Dataset 0.3 development split JSONL (sha256) | `d1fd022d3b9ca579acd081a0e49f9d977f6366e66ea59a69ef6824b64f9ad39c` |
| Dataset 0.3 development `dataset_hash` | `b47fe8f5ed631c2786f2d3bc85d10bff1438be4dcb64410e1a9ed18d45149fc1` |
| experiment_001 content hashes (first 16 hex) | decisions `037694f3bf77c0b2`, metrics `3e817a67bc479635`, reviewer records `a8c301c5e916a398`, statistics `4157e990d04cbbc9` |
| experiment_002 content hashes (first 16 hex) | decisions `442bf19f1ca4fda9`, metrics `3bfde73b569eddc7`, reviewer records `0448f0947339a217`, statistics `2bb38c505540d960` |
| experiment_003 decisions.jsonl | `da0cb9752d9530400ada33285bd0a3cd32cd861567fd25e196d5a139be56d97c` |
| experiment_003 metrics.json | `6722ab9147eba5ddf8c4400ecfc658a125648b7ea721815f69504115bfa3e202` |
| experiment_003 reviewer_records.jsonl | `4422c8a0ea76e68213dbadeb94eb814dd279e506c79cdab6321603fea1314121` |
| experiment_003 statistics.json | `6cff551fb0b07ead4a9caa9a7d9c368a3321a9ce78ff907f621ed6b43f5ec16d` |
| Leakage audit look 1 result (`results/leakage_audit_v3/look_1.json`) | `6ab8709904b2fcfa1892d01ccaa1812ea8922b61f783d925fc88425ec250de26` |

The look ledger (`results/leakage_audit_v3/looks.json`) records one completed look of
generator 3.0.0, pooled decision "not pass", and the sha256 of the six modules it depends on
(`dataset_v2.py`, `dataset_v3.py`, `label_audit.py`, `leakage_audit_v3.py`, `schemas.py`,
`spec_p13.py`). Those modules are unchanged in P4, and a test checks the hashes.

## 4. How to reproduce

```bash
pip install -e ".[dev,dashboard]"
bash scripts/reproduce_phase1.sh          # every check below plus lint, types and tests
oversight-lab generate-dataset --check
oversight-lab generate-dataset --version 0.2 --check
oversight-lab generate-dataset --version 0.3 --check
oversight-lab validate-dataset --independent
oversight-lab validate-dataset --dataset datasets/v0.2 --independent
oversight-lab reproduce --run results/mock/experiment_001-mock-20261201T165841Z-c8fd91c9
oversight-lab reproduce --config configs/experiment_002.json \
  --manifest results/pinned/experiment_002-mock-20261201T190003Z-717d5ef9.manifest.json
oversight-lab reproduce --config configs/experiment_002.json \
  --run results/mock/experiment_002-mock-20261201T190003Z-717d5ef9
oversight-lab reproduce --config configs/experiment_003.json \
  --run results/mock/experiment_003-mock-20261202T010323Z-59f24ed7
oversight-lab phase12-report --check
oversight-lab coverage-matrix --check
oversight-lab phase13-docs --check
python scripts/verify_dashboard.py --all
pytest --cov --cov-branch
coverage report --include="oversight_lab/live_runner.py,oversight_lab/providers/live.py" --fail-under=99
```

Negative control: `oversight-lab reproduce --run results/mock/experiment_002-…` without
`--config` uses the experiment_001 config and must report MISMATCH (exit 1).
Refusals: `generate-dataset --version 0.3 --split confirmatory` exits 2 (no
`CONFIRMATORY_FREEZE.json`); writing Dataset 0.3 anywhere under `datasets/` except the committed
development split exits 2.

## 5. Known provenance caveats

* experiment_003's manifest records source commit `not-a-git-checkout` and a package-tree hash
  from before the `reporting.py` v3 report section; its content hashes reproduce.
* experiment_002's pinned manifest names `54be92b`, a commit not on GitHub (errata D3/D4).
* The package version moved to 0.3.0 in P4. Run manifests record the version that produced them;
  no committed record was regenerated, and content hashes do not include the version.
