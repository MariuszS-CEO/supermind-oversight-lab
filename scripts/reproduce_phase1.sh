#!/usr/bin/env bash
# Phase 1.1, 1.2 and 1.3 acceptance checks: lint, types, tests with the live-module coverage gate,
# dataset and mock-run reproducibility (0.1.0, 0.2 and the 0.3 development split), dashboard
# verification, report sections, verifier coverage matrix, generated P4 documents.
# Needs: pip install -e ".[dev,dashboard]"
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== ruff";              ruff check . && ruff format --check .
echo "== mypy";              mypy
echo "== pytest (branch coverage)"; pytest -q --cov --cov-branch --cov-report=
echo "== live execution modules: branch coverage >= 99%";
coverage report --include="oversight_lab/live_runner.py,oversight_lab/providers/live.py" --fail-under=99
echo "== dataset 0.1.0-pilot (seed 20261201) and 0.2.0-provisional (seed 20261202) regenerated";
oversight-lab generate-dataset --check
oversight-lab generate-dataset --version 0.2 --check
oversight-lab validate-dataset --independent
oversight-lab validate-dataset --dataset datasets/v0.2 --independent
echo "== dataset 0.3 development split (generator 3.0.0, Phase 1.3) regenerated";
oversight-lab generate-dataset --version 0.3 --check
echo "== committed experiment_001 mock run re-executed and compared";
oversight-lab reproduce --run "$(ls -d results/mock/experiment_001-*/ | head -n 1)"
echo "== experiment_002 mock run re-executed and compared with the pinned manifest";
oversight-lab reproduce --config configs/experiment_002.json \
  --manifest "$(ls results/pinned/experiment_002-*.manifest.json | head -n 1)"
echo "== committed experiment_002 mock records re-executed and compared (Phase 1.3)";
oversight-lab reproduce --config configs/experiment_002.json \
  --run results/mock/experiment_002-mock-20261201T190003Z-717d5ef9
echo "== committed experiment_003 mock records (dataset 0.3 development split) re-executed and compared";
oversight-lab reproduce --config configs/experiment_003.json \
  --run "$(ls -d results/mock/experiment_003-*/ | head -n 1)"
echo "== verifier 1.1.0 coverage matrix is current";
oversight-lab coverage-matrix --check
echo "== generated Phase 1.3 P4 power analysis and live-pilot scenario table (planning only; no request)";
oversight-lab phase13-docs --check
echo "== generated sections of docs/phase1_2_report.md";
oversight-lab phase12-report --check
echo "== dashboard values against raw records";
python scripts/verify_dashboard.py
python scripts/verify_dashboard.py --all
echo "All Phase 1.1, 1.2 and 1.3 checks passed. Mock results remain SIMULATED and are not evidence about real models."
