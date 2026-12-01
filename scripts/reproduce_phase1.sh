#!/usr/bin/env bash
# Phase 1 acceptance checks: lint, tests, dataset reproducibility, mock-run reproducibility.
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== ruff";              ruff check . && ruff format --check .
echo "== mypy";              mypy
echo "== pytest";            pytest -q
echo "== dataset (seed 20261201) regenerated twice";
oversight-lab generate-dataset --check
oversight-lab validate-dataset
echo "== committed mock run re-executed and compared";
oversight-lab reproduce --run "$(ls -d results/mock/*/ | head -n 1)"
echo "All Phase 1 checks passed. Mock results remain SIMULATED and are not evidence about real models."
