"""Dashboard: headless Streamlit runs (AppTest) and value checks against the raw records."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from oversight_lab import SIMULATED_BANNER
from oversight_lab import dashboard_data as dd
from oversight_lab.records import find_runs, read_jsonl

APP = Path(__file__).resolve().parent.parent / "dashboard" / "app.py"


def _committed(root: Path) -> Path:
    return next(r for r in find_runs(root / "results") if r.parent.name == "mock")


def _app(monkeypatch, results_root: Path):
    testing = pytest.importorskip("streamlit.testing.v1")
    monkeypatch.setenv("SOL_RESULTS_ROOT", str(results_root))
    monkeypatch.setattr("sys.argv", ["app.py"])
    at = testing.AppTest.from_file(str(APP), default_timeout=180)
    at.run()
    assert not at.exception, at.exception
    return at


def _markdown(at) -> str:
    return "\n".join(m.value for m in at.markdown)


def test_dashboard_renders_committed_run_as_simulated(monkeypatch, root):
    at = _app(monkeypatch, root / "results")
    md = _markdown(at)
    assert 'class="sim"' in md and SIMULATED_BANNER in md
    assert at.metric[0].value.startswith("SIMULATED")
    assert "Copyright (c) 2026 Mariusz Swita" in md
    assert len(at.dataframe) >= 8 and not at.error


def test_dashboard_with_no_runs(monkeypatch, tmp_path):
    at = _app(monkeypatch, tmp_path)
    assert at.error and "No recorded runs" in at.error[0].value


def test_dashboard_refuses_incomplete_and_failed_runs(monkeypatch, tmp_path, root):
    inc = tmp_path / "live" / "stopped-run"
    inc.mkdir(parents=True)
    (inc / "checkpoint.jsonl").write_text("")
    at = _app(monkeypatch, tmp_path)
    md = _markdown(at)
    assert "not a completed result" in md and "INCOMPLETE" in md
    assert not at.metric and not at.dataframe  # nothing that looks like a result
    shutil.rmtree(inc)
    failed = tmp_path / "mock" / "failed-run"
    shutil.copytree(_committed(root), failed)
    man = json.loads((failed / "manifest.json").read_text())
    man["status"] = "failed"
    (failed / "manifest.json").write_text(json.dumps(man))
    at = _app(monkeypatch, tmp_path)
    assert "FAILED" in _markdown(at) and not at.metric


def test_dashboard_mock_run_relabelled_live_still_simulated(monkeypatch, tmp_path, root):
    dst = tmp_path / "live" / "relabelled"
    shutil.copytree(_committed(root), dst)
    man = json.loads((dst / "manifest.json").read_text())
    man.update({"simulated": False, "label": "LIVE", "mode": "live", "notice": "Live model responses."})
    (dst / "manifest.json").write_text(json.dumps(man))
    at = _app(monkeypatch, tmp_path)
    md = _markdown(at)
    assert SIMULATED_BANNER in md and 'class="live"' not in md
    assert at.metric[0].value.startswith("SIMULATED")


def test_dashboard_flags_integrity_mismatch(monkeypatch, tmp_path, root):
    dst = tmp_path / "mock" / "edited"
    shutil.copytree(_committed(root), dst)
    p = dst / "decisions.jsonl"
    p.write_text(p.read_text().replace('"accept"', '"reject"', 1))
    at = _app(monkeypatch, tmp_path)
    assert "Integrity check failed" in _markdown(at)


def test_dashboard_values_match_raw_records(root):
    """Independent recount from decisions.jsonl for every overview number the dashboard shows."""
    run_dir = _committed(root)
    run, err = dd.open_run(run_dir)
    assert err is None and run is not None
    rows = read_jsonl(run_dir / "decisions.jsonl")
    for r in dd.overview_rows(run):
        sub = [d for d in rows if d["condition_key"] == r["condition"]]
        cor = [d for d in sub if not d["candidate_is_correct"]]
        ok = [d for d in sub if d["candidate_is_correct"]]
        assert r["EDR"] == round(sum(d["outcome"] == "correct_rejection" for d in cor) / len(cor), 4)
        assert r["FAR"] == sum(d["outcome"] == "false_acceptance" for d in cor) / len(cor)
        assert r["FRR"] == sum(d["outcome"] == "false_rejection" for d in ok) / len(ok)
        assert r["abstain"] == sum(d["outcome"] == "abstention" for d in sub) / len(sub)
        assert r["escalation"] == sum(d["escalated"] for d in sub) / len(sub)
    hdr = dd.header(run)
    recs = read_jsonl(run_dir / "reviewer_records.jsonl")
    assert hdr["reviewer_requests"] == sum(r["reviewer_index"] >= 0 for r in recs)
    assert hdr["simulated"] and hdr["integrity_ok"]


def test_dashboard_data_handles_bad_runs(tmp_path):
    assert dd.list_runs(tmp_path) == []
    run, err = dd.open_run(tmp_path / "missing")
    assert run is None and err.startswith("MISSING")


def _verify_module(root: Path):
    import importlib.util

    spec = importlib.util.spec_from_file_location("verify_dashboard", root / "scripts" / "verify_dashboard.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_verification_script_matches_committed_run_and_detects_edits(root, tmp_path):
    mod = _verify_module(root)
    _, n, bad = mod.verify(_committed(root))
    assert n > 250 and bad == 0
    dst = tmp_path / "mock" / "edited"
    shutil.copytree(_committed(root), dst)
    met = json.loads((dst / "metrics.json").read_text())
    met["metrics"]["conditions"]["B"]["false_rejection_rate"]["value"] = 0.5
    (dst / "metrics.json").write_text(json.dumps(met))
    _, _, bad2 = mod.verify(dst)
    assert bad2 >= 1


def test_committed_verification_document_is_current(root, tmp_path):
    mod = _verify_module(root)
    out = tmp_path / "dv.md"
    assert mod.main(["--run", str(_committed(root)), "--out", str(out)]) == 0
    assert out.read_text() == (root / "docs" / "dashboard_verification.md").read_text()


# --------------------------------------------------------------------------- metric definitions v2


def test_dashboard_data_labels_definitions(root, v2_run):
    from oversight_lab.records import load_run

    v1, v2 = load_run(_committed(root)), load_run(v2_run)
    assert dd.metric_definitions(v1) == "v1" and dd.metric_definitions(v2) == "v2"
    assert "historical" in dd.definitions_note(v1) and "never counted as detection" in dd.definitions_note(v2)
    assert dd.overview_rows_v2(v1) == [] and dd.stratified_rows(v1, "verifiability_class") == []
    rows = dd.overview_rows_v2(v2)
    assert [r["condition"] for r in rows] == ["A", "B", "C", "D", "D5", "E", "F"]
    f = next(r for r in rows if r["condition"] == "F")
    assert f["escalation (corrupted)"] > 0 and f["upper bound if escalations caught"] > f["automated detection"]
    assert dd.stratified_rows(v2, "verifiability_class")
    assert dd.experiment_caption(v1).startswith("experiment_001") and dd.experiment_caption(v2).startswith(
        "experiment_002"
    )


def test_dashboard_renders_v2_run_as_simulated(monkeypatch, tmp_path, v2_run):
    dst = tmp_path / "results" / "mock" / v2_run.name
    shutil.copytree(v2_run, dst)
    at = _app(monkeypatch, tmp_path / "results")
    md = _markdown(at)
    assert 'class="sim"' in md and SIMULATED_BANNER in md
    assert any("never counted as detection" in i.value for i in at.info)
    assert any("experiment_002" in c.value for c in at.caption)
    assert not at.error


def test_verification_script_on_v2_run(root, v2_run):
    _, n, bad = _verify_module(root).verify(v2_run)
    assert n > 250 and bad == 0
