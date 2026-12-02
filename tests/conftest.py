from __future__ import annotations

import json
import socket
from pathlib import Path
from typing import Any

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


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test may open a network connection (Phase 1.3 W9/W10). Any attempt fails the test."""

    def refuse(*_a: Any, **_k: Any) -> None:
        raise AssertionError("a test attempted to open a network connection")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def _make_live_lab(tmp_path: Path, root: Path, mutate_line: Any = None) -> dict[str, Any]:
    """A tiny live-mode lab in a temp dir: 4 development cases (dataset 0.1.0), 2 fake models."""
    ds = tmp_path / "datasets"
    (ds / "development").mkdir(parents=True)
    (ds / "MANIFEST.json").write_text((root / "datasets" / "MANIFEST.json").read_text())
    lines = (root / "datasets" / "development" / "development.jsonl").read_text().splitlines()
    correct = [ln for ln in lines if '"candidate_is_correct":true' in ln][:2]
    wrong = [ln for ln in lines if '"candidate_is_correct":false' in ln][:2]
    chosen = [mutate_line(ln) if mutate_line else ln for ln in correct + wrong]
    (ds / "development" / "development.jsonl").write_text("\n".join(chosen) + "\n")
    cfg = json.loads((root / "configs" / "experiment_001.json").read_text())
    cfg.update({"experiment_id": "phase13_live_test", "mode": "live", "trials": 1})
    cfg["dataset"] = {"path": "datasets", "split": "development"}
    cfg["reviewers"] = {
        "alpha": {"provider": "live", "model_id": "fake-a"},
        "beta": {"provider": "live", "model_id": "fake-b"},
    }
    cfg["conditions"] = [
        {
            "id": "A",
            "label": "one",
            "type": "ai",
            "reviewers": ["alpha"],
            "evidence": "primary",
            "aggregation": "single",
        },
        {
            "id": "C",
            "label": "two",
            "type": "ai",
            "reviewers": ["alpha", "beta"],
            "evidence": "primary",
            "aggregation": "majority",
        },
    ]
    cfg["comparisons"] = [{"id": "C_vs_A", "a": "C", "b": "A", "label": "x"}]
    (tmp_path / "configs").mkdir()
    cpath = tmp_path / "configs" / "live.json"
    cpath.write_text(json.dumps(cfg))
    model = {"base_url": "https://fake.invalid/v1", "usd_per_mtok_input": 1.0, "usd_per_mtok_output": 4.0}
    providers = {
        "limits": {
            "max_cost_usd": 1.0,
            "max_requests": 100,
            "request_timeout_s": 7.5,
            "max_retries": 2,
            "min_interval_s": 0.0,
        },
        "models": {
            "fa": {**model, "adapter": "chat_completions", "model_id": "fake-a", "api_key_env": "FAKE_KEY_A"},
            "fb": {**model, "adapter": "messages_api", "model_id": "fake-b", "api_key_env": "FAKE_KEY_B"},
        },
        "reviewer_map": {"alpha": "fa", "beta": "fb"},
    }
    ppath = tmp_path / "configs" / "providers.json"
    ppath.write_text(json.dumps(providers))
    return {"config": cpath, "providers": ppath, "out": tmp_path / "results", "cfg": cfg}


@pytest.fixture()
def make_live_lab(root: Path) -> Any:
    """Factory for a tiny live-mode lab with fake models (Phase 1.3 tests; no network)."""
    return lambda tmp_path, mutate_line=None: _make_live_lab(tmp_path, root, mutate_line)
