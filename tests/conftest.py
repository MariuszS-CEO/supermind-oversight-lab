from __future__ import annotations

from pathlib import Path

import pytest

from oversight_lab.dataset_generator import DEFAULT_SEED, generate_cases
from oversight_lab.schemas import Case

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def cases() -> list[Case]:
    return generate_cases(DEFAULT_SEED)


@pytest.fixture(scope="session")
def root() -> Path:
    return ROOT


@pytest.fixture(scope="session")
def cases_v2() -> list[Case]:
    from oversight_lab.dataset_v2 import DEFAULT_SEED_V2
    from oversight_lab.dataset_v2 import generate_cases as generate_v2

    return list(generate_v2(DEFAULT_SEED_V2))


@pytest.fixture(scope="session")
def v2_run(tmp_path_factory) -> Path:
    """A fresh SIMULATED run of experiment_002 (dataset 0.2, metric definitions v2)."""
    from oversight_lab.experiment import run_experiment

    return run_experiment(
        ROOT / "configs" / "experiment_002.json", tmp_path_factory.mktemp("runs_v2"), run_id="test-run-v2"
    )
