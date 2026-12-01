#!/usr/bin/env bash
# Phase 1.1 acceptance checks: lint, types, tests with the live-module coverage gate,
# dataset and mock-run reproducibility, dashboard verification.
# Needs: pip install -e ".[dev,dashboard]"
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== ruff";              ruff check . && ruff format --check .
echo "== mypy";              mypy
echo "== pytest (branch coverage)"; pytest -q --cov --cov-branch --cov-report=
echo "== live execution modules: branch coverage >= 90%";
coverage report --include="oversight_lab/live_runner.py,oversight_lab/providers/live.py" --fail-under=90
echo "== dataset (seed 20261201) regenerated twice";
oversight-lab generate-dataset --check
oversight-lab validate-dataset
echo "== committed mock run re-executed and compared";
oversight-lab reproduce --run "$(ls -d results/mock/*/ | head -n 1)"
echo "== dashboard values against raw records";
python scripts/verify_dashboard.py
echo "All Phase 1.1 checks passed. Mock results remain SIMULATED and are not evidence about real models."
