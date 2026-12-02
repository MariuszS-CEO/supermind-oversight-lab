"""Phase 1.3 integrity tests (W10) and metric-definitions-v3 runs.

* Canaries planted in hidden case fields (label, ground truth, validation) must never appear in
  request bodies, error messages, checkpoint keys or entries, run-directory file paths or
  request identifiers of a fake-transport live run.
* The request order is recorded in the manifest of v3/pilot runs.
* Historic runs are unchanged: metric definitions v1/v2 produce no v3 keys, and a v3 run of the
  same data reproduces every v2 value.

All runs are SIMULATED (mock or fake transport) and written to pytest temp dirs.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest

from oversight_lab.experiment import load_config, run_experiment
from oversight_lab.live_runner import CHECKPOINT_NAME, run_live
from oversight_lab.records import load_run, read_jsonl

CANARY = "SOLCANARY-p2-9c1e"
ENV = {"SOL_LIVE_AUTHORIZED": "yes", "FAKE_KEY_A": "sk-test-FAKE-A", "FAKE_KEY_B": "sk-test-FAKE-B"}
# The frozen 1.2 metrics module averages over an empty slice when every member of a tiny
# multi-reviewer condition errors; that numpy warning is expected in these 4-case fake runs.
pytestmark = pytest.mark.filterwarnings("ignore:Mean of empty slice", "ignore:invalid value encountered")
LABEL_WORDS = ("correct", "corrupt", "true", "false", "error_class", "mechanism", "label")


def _plant(line: str) -> str:
    d = json.loads(line)
    d["label"]["injection_note"] = CANARY
    d["label"]["changed_claim_ids"] = [CANARY]
    d["ground_truth"]["answer"] = CANARY
    d["validation"]["method"] = CANARY
    return json.dumps(d, separators=(",", ":"))


class FlakyFake:
    """Fake endpoint: HTTP 500 on every 3rd call, unparseable text on every 5th, else a verdict."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, str], bytes]] = []

    def __call__(self, url: str, headers: dict[str, str], body: bytes, timeout: float):
        self.calls.append((url, headers, body))
        n = len(self.calls)
        if n % 3 == 0:
            return 500, b'{"error": "server"}', {}
        text = "not json" if n % 5 == 0 else json.dumps({"verdict": "reject", "confidence": 0.6, "flagged_claims": []})
        if url.endswith("/chat/completions"):
            out: dict[str, Any] = {
                "choices": [{"message": {"content": text}}],
                "usage": {"prompt_tokens": 9, "completion_tokens": 4},
            }
        else:
            out = {"content": [{"type": "text", "text": text}], "usage": {"input_tokens": 9, "output_tokens": 4}}
        return 200, json.dumps(out).encode(), {}


@pytest.fixture()
def canary_run(tmp_path: Path, make_live_lab: Any) -> dict[str, Any]:
    lab = make_live_lab(tmp_path, _plant)
    cfg = lab["cfg"]
    cfg["metric_definitions"], cfg["escalation_policy"] = "v3", "separate"
    lab["config"].write_text(json.dumps(cfg))
    fake = FlakyFake()
    a = argparse.Namespace(
        config=str(lab["config"]),
        providers=str(lab["providers"]),
        output_root=str(lab["out"]),
        authorize_live=True,
        resume=None,
    )
    assert run_live(a, transport=fake, env=ENV) == 0
    run_dir = next((lab["out"] / "live").iterdir())
    return {"lab": lab, "fake": fake, "run_dir": run_dir}


def test_canary_never_reaches_requests_errors_checkpoints_paths_or_ids(canary_run):
    fake, run_dir = canary_run["fake"], canary_run["run_dir"]
    assert fake.calls
    for url, headers, body in fake.calls:
        assert CANARY not in url and CANARY not in json.dumps(headers) and CANARY.encode() not in body
    records = read_jsonl(run_dir / "reviewer_records.jsonl")
    errors = [r["error_message"] for r in records if r["error_message"]]
    assert errors, "the flaky fake should have produced error messages"
    for r in records:
        assert CANARY not in r["error_message"] and CANARY not in r["request_id"] and CANARY not in r["raw_response"]
        rid = r["request_id"].lower()
        assert not any(w in rid for w in LABEL_WORDS), rid
    lines = (run_dir / CHECKPOINT_NAME).read_text(encoding="utf-8").splitlines()
    assert lines
    for ln in lines:
        entry = json.loads(ln)
        assert CANARY not in entry["key"] and CANARY not in ln
        assert not any(w in entry["key"].lower() for w in LABEL_WORDS)
    for p in run_dir.rglob("*"):
        assert CANARY not in str(p)
        assert not any(w in p.name.lower() for w in ("correct", "corrupt", "label"))
    for name in ("manifest.json", "live_run.json", CHECKPOINT_NAME):
        assert CANARY not in (run_dir / name).read_text(encoding="utf-8")


def test_request_order_is_recorded_and_matches_records_and_checkpoint(canary_run):
    run_dir = canary_run["run_dir"]
    man = json.loads((run_dir / "manifest.json").read_text())
    ids = [r["request_id"] for r in read_jsonl(run_dir / "reviewer_records.jsonl")]
    order = man["execution_order"]
    assert order["request_ids_sha256"] == hashlib.sha256("\n".join(ids).encode()).hexdigest()
    assert order["n_requests"] == len(ids) and "sequential" in order["policy"]
    keys = [json.loads(x)["key"].split("#")[0] for x in (run_dir / CHECKPOINT_NAME).read_text().splitlines()]
    reviewer_ids = [i for i in ids if not i.endswith("-verifier")]
    dedup = list(dict.fromkeys(keys))
    assert dedup == reviewer_ids
    assert man["metric_definitions"] == "v3"


def test_historic_configs_produce_no_v3_keys(v2_run):
    run = load_run(v2_run)
    assert "v3" not in run["metrics"]["metrics"]
    for k in ("execution_order", "pilot_plan", "pilot_live"):
        assert k not in run["manifest"]
    assert run["manifest"]["metric_definitions"] == "v2"


def test_committed_run_manifests_have_no_phase13_fields(root):
    """Historic (v1/v2) runs carry no Phase 1.3 fields; the v3 run experiment_003 (step P3) records
    its request order and no pilot fields."""
    seen = set()
    for man in (root / "results" / "mock").glob("*/manifest.json"):
        data = json.loads(man.read_text())
        seen.add(data.get("metric_definitions", "v1"))
        if data.get("metric_definitions") == "v3":
            assert "execution_order" in data and not {"pilot_plan", "pilot_live"} & set(data)
        else:
            assert not {"execution_order", "pilot_plan", "pilot_live"} & set(data)
    assert seen >= {"v1", "v2"}


@pytest.fixture(scope="module")
def v3_and_v2(tmp_path_factory, root):
    out = {}
    for md in ("v2", "v3"):
        base = tmp_path_factory.mktemp(f"lab_{md}")
        (base / "configs").mkdir()
        (base / "datasets").symlink_to(root / "datasets", target_is_directory=True)
        cfg = json.loads((root / "configs" / "experiment_002.json").read_text())
        cfg.update({"trials": 1, "metric_definitions": md, "experiment_id": f"phase13_{md}"})
        (base / "configs" / "x.json").write_text(json.dumps(cfg))
        out[md] = run_experiment(base / "configs" / "x.json", base / "results", run_id=f"run-{md}")
    return out


def test_v3_run_reproduces_every_v2_value_and_adds_v3(v3_and_v2):
    m2 = json.loads((v3_and_v2["v2"] / "metrics.json").read_text())["metrics"]
    m3 = json.loads((v3_and_v2["v3"] / "metrics.json").read_text())["metrics"]
    v3 = m3.pop("v3")
    assert m3 == m2
    s2 = json.loads((v3_and_v2["v2"] / "statistics.json").read_text())["statistics"]
    s3 = json.loads((v3_and_v2["v3"] / "statistics.json").read_text())["statistics"]
    assert s3.pop("metric_definitions") == "v3" and s2.pop("metric_definitions") == "v2"
    assert s3 == s2
    assert set(v3) == {"outcomes", "correlated_failure"}
    e = v3["outcomes"]["conditions"]["E"]["automated"]
    assert e["verified_acceptance_share"] is not None and e["claims_checked_per_observation"] is not None
    for c, block in v3["outcomes"]["conditions"].items():
        assert block["human_resolved"] == {
            "available": False,
            "status": "UNRESOLVED: no human resolution records; human-resolved outcomes are unknown",
        }, c
        for row in block["automated"]["partition"].values():
            assert abs(sum(v for v in row.values() if v is not None) - 1) < 1e-5
    assert set(v3["correlated_failure"]) == {"B", "C", "D5"}


def test_dashboard_reconciliation_covers_v3_rows_with_full_match(v3_and_v2, root):
    spec = importlib.util.spec_from_file_location("verify_dashboard", root / "scripts" / "verify_dashboard.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    lines, n, bad = mod.verify(v3_and_v2["v3"])
    assert bad == 0 and n > 0
    assert sum("(v3)" in ln for ln in lines) >= 3 * 7
    assert any("human-resolved" in ln and "unavailable" in ln for ln in lines)
    _, n2, bad2 = mod.verify(v3_and_v2["v2"])
    assert bad2 == 0 and n2 < n


def test_dashboard_data_v3_rows(v3_and_v2):
    from oversight_lab import dashboard_data as dd

    run3, run2 = load_run(v3_and_v2["v3"]), load_run(v3_and_v2["v2"])
    assert dd.is_v3(run3) and not dd.is_v3(run2)
    assert dd.overview_rows_v3(run2) == [] and dd.correlated_rows_v3(run2) == []
    rows = dd.overview_rows_v3(run3)
    assert {r["condition"] for r in rows} == {"A", "B", "C", "D", "D5", "E", "F"}
    assert {r["condition"] for r in dd.correlated_rows_v3(run3)} == {"B", "C", "D5"}


def test_v3_requires_separate_escalation(tmp_path, root):
    cfg = json.loads((root / "configs" / "experiment_002.json").read_text())
    cfg.update({"metric_definitions": "v3", "escalation_policy": "reject"})
    p = tmp_path / "c.json"
    p.write_text(json.dumps(cfg))
    with pytest.raises(ValueError, match="requires escalation_policy"):
        load_config(p)
    cfg["metric_definitions"] = "v4"
    p.write_text(json.dumps(cfg))
    with pytest.raises(ValueError, match="'v1', 'v2' or 'v3'"):
        load_config(p)


def test_v3_block_on_dataset_0_3_cases_reports_edr_by_stratum():
    from oversight_lab import dataset_v3 as d3
    from oversight_lab.experiment import v3_block

    cases = d3.generate_cases_v3(41061, n_pairs=4)
    cfg = {
        "conditions": [{"id": "E", "type": "deterministic", "evidence": "primary_and_independent", "reviewers": []}],
        "reviewers": {},
    }
    decisions = [
        {
            "condition": "E",
            "case_id": c.case_id,
            "trial": 1,
            "is_primary": True,
            "decision": "reject" if not c.label.candidate_is_correct else "accept",
            "candidate_is_correct": c.label.candidate_is_correct,
        }
        for c in cases
    ]
    out = v3_block(cfg, cases, [], decisions)
    assert out["edr_by_coverage_stratum"]["E"]["class 1"]["edr"] == 1.0
    assert out["outcomes"]["conditions"]["E"]["automated"]["edr"] == 1.0


def test_dashboard_renders_v3_sections(v3_and_v2, tmp_path, monkeypatch):
    import shutil

    testing = pytest.importorskip("streamlit.testing.v1")
    dest = tmp_path / "mock" / v3_and_v2["v3"].name
    shutil.copytree(v3_and_v2["v3"], dest)
    monkeypatch.setenv("SOL_RESULTS_ROOT", str(tmp_path))
    monkeypatch.setattr("sys.argv", ["app.py"])
    app = Path(__file__).resolve().parent.parent / "dashboard" / "app.py"
    at = testing.AppTest.from_file(str(app), default_timeout=180)
    at.run()
    assert not at.exception, at.exception
    heads = [s.value for s in at.subheader]
    assert any("five outcomes" in h for h in heads) and any("metric definitions v3" in h for h in heads)
