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
