"""End-to-end integration: mock run, immutability, reproducibility, report, dashboard data."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from oversight_lab import SIMULATED_BANNER
from oversight_lab.cli import main
from oversight_lab.experiment import run_experiment
from oversight_lab.records import create_run_dir, find_runs, load_run
from oversight_lab.reporting import make_figures, markdown_report, png_chunk_types


@pytest.fixture(scope="module")
def run_dir(tmp_path_factory, root: Path) -> Path:
    return run_experiment(root / "configs" / "experiment_001.json", tmp_path_factory.mktemp("runs"), run_id="test-run")


def test_run_is_labelled_simulated(run_dir):
    run = load_run(run_dir)
    assert run["simulated"] and run["manifest"]["label"] == "SIMULATED"
    assert run["metrics"]["simulated"] and run["statistics"]["notice"] == SIMULATED_BANNER
    assert all(r["simulated"] for r in run["records"] if r["reviewer_index"] >= 0)
    assert "SIMULATED" in markdown_report(run)


def test_manifest_has_reproducibility_fields(run_dir):
    man = load_run(run_dir)["manifest"]
    for k in (
        "experiment_id",
        "run_id",
        "dataset",
        "config_hash",
        "source",
        "providers",
        "prompt_version",
        "sampling",
        "seed",
        "conditions",
        "scoring_method",
        "api_failures",
        "dependencies",
        "execution",
        "content_hashes",
        "cost_usd_total",
    ):
        assert k in man
    assert len(man["dataset"]["split_sha256"]) == 64


def test_all_conditions_and_outcomes_present(run_dir):
    run = load_run(run_dir)
    conds = set(run["metrics"]["metrics"]["conditions"])
    assert {"A", "B", "C", "D", "D5", "E", "F", "B[unanimous_accept]"} <= conds
    rec = run["records"][0]
    for k in ("raw_response", "verdict", "confidence", "input_tokens", "latency_ms", "cost_usd", "model_id"):
        assert k in rec


def test_rerun_with_same_seed_is_identical(run_dir, tmp_path, root):
    again = run_experiment(root / "configs" / "experiment_001.json", tmp_path, run_id="test-run")
    assert load_run(again)["manifest"]["content_hashes"] == load_run(run_dir)["manifest"]["content_hashes"]


def test_completed_runs_are_never_overwritten(run_dir, root):
    with pytest.raises(FileExistsError):
        create_run_dir(run_dir.parent.parent, "mock", run_dir.name)
    with pytest.raises(FileExistsError):
        run_experiment(root / "configs" / "experiment_001.json", run_dir.parent.parent, run_dir=run_dir)


def test_live_and_mock_paths_are_separate(tmp_path):
    assert create_run_dir(tmp_path, "live", "x").parent.name == "live"
    with pytest.raises(ValueError):
        create_run_dir(tmp_path, "other", "x")


def test_mock_config_cannot_run_live_without_cli(tmp_path, root):
    cfg = json.loads((root / "configs" / "experiment_001.json").read_text())
    cfg["mode"] = "live"
    p = tmp_path / "configs" / "live.json"
    p.parent.mkdir()
    p.write_text(json.dumps(cfg))
    shutil.copytree(root / "datasets", tmp_path / "datasets")
    with pytest.raises(PermissionError):
        run_experiment(p, tmp_path / "results")


def test_figures_are_clean_pngs(run_dir, tmp_path):
    paths = make_figures(load_run(run_dir), tmp_path)
    assert len(paths) == 6
    for p in paths:
        assert set(png_chunk_types(p)) <= {"IHDR", "PLTE", "IDAT", "IEND"}


def test_committed_mock_run_reproduces(root):
    runs = [r for r in find_runs(root / "results") if r.parent.name == "mock"]
    assert runs, "a mock run must be committed under results/mock/"
    assert main(["reproduce", "--run", str(runs[0]), "--config", str(root / "configs" / "experiment_001.json")]) == 0


def test_dashboard_data_loads_committed_run(root):
    run = load_run(find_runs(root / "results")[0])
    assert run["simulated"] and "SIMULATED" in run["manifest"]["notice"]
    src = (root / "dashboard" / "app.py").read_text()
    assert "mode_label" in src and "tag" in src


def test_cli_generate_check_and_validate(root, monkeypatch):
    monkeypatch.chdir(root)
    assert main(["generate-dataset", "--check"]) == 0
    assert main(["validate-dataset"]) == 0


def test_committed_figures_regenerate_byte_identically(root, tmp_path):
    import matplotlib

    run = load_run(find_runs(root / "results")[0])
    recorded = run["manifest"]["dependencies"]["matplotlib"]
    if matplotlib.__version__ != recorded:
        pytest.skip(f"figures were rendered with matplotlib {recorded}; this environment has {matplotlib.__version__}")
    for p in make_figures(run, tmp_path):
        assert p.read_bytes() == (root / "figures" / p.name).read_bytes(), p.name
