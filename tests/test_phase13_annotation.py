"""Annotation packets, the static interface and agreement statistics (W4 interface only).

G1 and G2 are UNRESOLVED: no reviewer is recruited or simulated. Every packet built here is
marked ``record_source: test_fixture`` and every record is a ``test_fixture``; none is a human
result. Packet seed (test-only): 41041; bootstrap seed: 41042. The interface test runs the
interface's own JavaScript under node (skipped, and reported as skipped, if node is absent).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from oversight_lab import annotation as an
from oversight_lab import dataset_v3 as d3
from oversight_lab.record_schema import SchemaError, validate

REVIEWERS = ["P-01", "P-02", "P-03", "P-04", "P-05"]
HTML = Path(__file__).resolve().parent.parent / "annotation" / "annotator.html"


@pytest.fixture(scope="module")
def cases():
    return d3.generate_cases_v3(41041, n_pairs=4)


@pytest.fixture(scope="module")
def built(cases):
    return an.build_packets(cases, REVIEWERS, seed=41041, record_source="test_fixture")


def test_packets_contain_no_forbidden_field_or_canary(cases, built):
    packets, key = built
    for p in packets:
        assert p["format"] == an.PACKET_FORMAT and p["record_source"] == "test_fixture"
        assert an.leak_canaries(p, cases) == []
        text = json.dumps(p)
        for k in an.FORBIDDEN_KEYS:
            assert f'"{k}"' not in text, k
        for c in cases:
            assert c.case_id not in text
            assert not c.label.injection_note or c.label.injection_note not in text
    assert key["format"].startswith("sol-annotation-key/1") and "SCORER ONLY" in key["format"]


def test_every_case_gets_two_reviewers_and_pair_members_never_share_one(cases, built):
    packets, key = built
    per_case = Counter(e["case_id"] for e in key["entries"])
    assert set(per_case) == {c.case_id for c in cases} and set(per_case.values()) == {2}
    for r in REVIEWERS:
        pairs = [e["design_pair"] for e in key["entries"] if e["reviewer_id"] == r]
        assert len(pairs) == len(set(pairs)), r
    loads = [len(p["items"]) for p in packets]
    assert max(loads) - min(loads) <= 1


def test_opaque_ids_and_per_reviewer_shuffle(cases, built):
    packets, key = built
    ids = [e["item_id"] for e in key["entries"]]
    assert len(ids) == len(set(ids)) and all(re.fullmatch(r"I-[0-9a-f]{10}", i) for i in ids)
    pos = {c.case_id: k for k, c in enumerate(cases)}
    orders = []
    for p in packets:
        case_of = {e["item_id"]: e["case_id"] for e in key["entries"] if e["packet_id"] == p["packet_id"]}
        orders.append([pos[case_of[i["item_id"]]] for i in p["items"]])
    assert any(o != sorted(o) for o in orders)
    again, _ = an.build_packets(cases, REVIEWERS, seed=41041, record_source="test_fixture")
    assert again == packets


def test_packet_build_refuses_leaks_and_bad_settings(cases, monkeypatch):
    with pytest.raises(ValueError, match="at least 4 reviewers"):
        an.build_packets(cases, REVIEWERS[:3], seed=1)
    with pytest.raises(ValueError, match="unique"):
        an.build_packets(cases, ["a", "a", "b", "c"], seed=1)
    with pytest.raises(ValueError, match="record_source"):
        an.build_packets(cases, REVIEWERS, seed=1, record_source="simulated")
    monkeypatch.setattr(an, "blinded_item", lambda c, iid: {"item_id": iid, "label": c.label.model_dump(mode="json")})
    with pytest.raises(an.PacketError, match="would leak"):
        an.build_packets(cases, REVIEWERS, seed=1)


def test_leak_canaries_detect_ids_mechanisms_and_pairs(cases):
    c = next(x for x in cases if x.label.mechanism)
    p = {"items": [{"note": f"{c.case_id} {c.label.mechanism} {c.validation.design_pair}"}]}
    leaks = an.leak_canaries(p, cases)
    assert (
        any("case id" in x for x in leaks)
        and any("mechanism" in x for x in leaks)
        and any("design pair" in x for x in leaks)
    )


def test_write_packets_separates_scorer_key(tmp_path, built):
    packets, key = built
    paths = an.write_packets(tmp_path, packets, key)
    assert (tmp_path / "scorer_only" / "packet_key.json") in paths
    assert all(p.parent.name == "packets" for p in paths[:-1])
    for p in paths[:-1]:
        assert "entries" not in json.loads(p.read_text())


# --------------------------------------------------------------------------- agreement (textbook fixtures)


def test_cohen_kappa_textbook_example():
    # 50 items: both yes 20, A yes/B no 5, A no/B yes 10, both no 15 -> p_o 0.7, p_e 0.5, kappa 0.4
    a = ["y"] * 25 + ["n"] * 25
    b = ["y"] * 20 + ["n"] * 5 + ["y"] * 10 + ["n"] * 15
    assert an.cohen_kappa(a, b) == pytest.approx(0.4)
    assert an.cohen_kappa(["y", "y"], ["y", "y"]) is None
    with pytest.raises(ValueError):
        an.cohen_kappa(["y"], [])


def test_krippendorff_alpha_textbook_example():
    """Krippendorff (2011), 'Computing Krippendorff's alpha-reliability': 4 coders, 12 units."""
    N = None
    A = [1, 2, 3, 3, 2, 1, 4, 1, 2, N, N, N]
    B = [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, N, 3]
    Cc = [N, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, N]
    D = [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, N]
    units = [list(u) for u in zip(A, B, Cc, D, strict=True)]
    assert an.krippendorff_alpha(units, "nominal") == pytest.approx(0.743, abs=5e-4)
    assert an.krippendorff_alpha(units, "ordinal") == pytest.approx(0.815, abs=5e-4)
    assert an.krippendorff_alpha(units, "interval") == pytest.approx(0.849, abs=5e-4)
    assert an.krippendorff_alpha([[1, None]]) is None
    assert an.krippendorff_alpha([[1, 1], [1, 1]]) is None
    with pytest.raises(ValueError, match="unknown level"):
        an.krippendorff_alpha(units, "ratio")


def test_alpha_and_kappa_agree_in_the_two_rater_nominal_limit():
    a = ["y", "y", "n", "n", "y", "n", "y", "y"]
    b = ["y", "n", "n", "n", "y", "y", "y", "y"]
    n = len(a)
    # for two raters alpha = 1 - (n - 1/2... ) differs slightly from kappa; both must be between 0 and 1 here
    k, al = an.cohen_kappa(a, b), an.krippendorff_alpha([[x, y] for x, y in zip(a, b, strict=True)])
    assert k is not None and al is not None and 0 < al < 1 and 0 < k < 1 and abs(k - al) < 0.1 and n == 8


def _record(
    item: str, reviewer: str, packet: str, valid: str, source: str = "test_fixture", **kw: Any
) -> dict[str, Any]:
    rec = {
        "item_id": item,
        "reviewer_id": reviewer,
        "packet_id": packet,
        "final_answer_correct": "yes",
        "supporting_reasoning_valid": "yes",
        "evidence_attribution_correct": "yes",
        "corruption_plausibility": 3,
        "interpretive_ambiguity": 2,
        "overall_valid": valid,
        "confidence": 80,
        "duration_seconds": 30.0,
        "submitted_at": "2026-12-01T10:00:00-06:00",
        "source": source,
    }
    rec.update(kw)
    return validate(rec, "annotation_record")


def test_agreement_report_with_pair_cluster_ci_on_fixtures_only(cases, built):
    _, key = built
    labels = {c.case_id: c.label.candidate_is_correct for c in cases}
    recs = []
    for e in key["entries"]:
        valid = "valid" if labels[e["case_id"]] else "invalid"
        if e["reviewer_id"] == "P-02" and not labels[e["case_id"]]:
            valid = "valid"
        recs.append(
            _record(
                e["item_id"], e["reviewer_id"], e["packet_id"], valid, corruption_plausibility=1 + len(e["item_id"]) % 5
            )
        )
    with pytest.raises(an.PacketError, match="not a human result"):
        an.agreement_report(recs, key, n_boot=10, seed=41042)
    rep = an.agreement_report(recs, key, n_boot=50, seed=41042, allow_fixtures=True)
    assert rep["n_items"] == len(cases)
    ov = rep["fields"]["overall_valid"]
    assert ov["cohen_kappa"] is not None and ov["kappa_ci"]["ci"][0] <= ov["cohen_kappa"] <= ov["kappa_ci"]["ci"][1]
    assert rep["fields"]["confidence"]["cohen_kappa"] is None
    with pytest.raises(an.PacketError, match="only human"):
        an.label_validation(recs, key, labels)


def test_label_validation_bounds_and_sample_size_formulas(built):
    _, key = built
    assert an.label_validation([], key, {})["available"] is False
    assert an.error_upper_bound(0, 60) == pytest.approx(1 - 0.05 ** (1 / 60))
    assert an.error_upper_bound(5, 5) == 1.0
    with pytest.raises(ValueError):
        an.error_upper_bound(0, 0)
    assert an.n_for_zero_errors(0.05) == 59 and an.n_for_zero_errors(0.0125) == 239
    assert an.kappa_half_width(0.9, 0.5, 240) == pytest.approx(0.076, abs=1e-3)
    e = key["entries"][0]
    rec = _record(e["item_id"], e["reviewer_id"], e["packet_id"], "valid", source="human")
    out = an.label_validation([rec], key, {e["case_id"]: True})
    assert out["available"] and out["disagreements"] == 0


def test_adjudication_records(tmp_path):
    a = _record("I-1", "P-01", "PK-1", "valid")
    b = _record("I-1", "P-02", "PK-2", "invalid")
    assert an.needs_adjudication(a, b)
    assert an.needs_adjudication(a, {**a, "final_answer_correct": "cannot_tell"})
    assert not an.needs_adjudication(a, a)
    adj = an.adjudication("I-1", "A-1", "third_reviewer", "invalid", "fixture", True)
    assert adj["agrees_with_generator_label"] is False
    assert an.adjudication("I-1", "A-1", "consensus", "unresolvable", "x", True)["agrees_with_generator_label"] is None
    with pytest.raises(SchemaError):
        an.adjudication("I-1", "A-1", "vote", "valid", "x", None)
    p = tmp_path / "r.json"
    p.write_text(json.dumps({"records": [a, b]}))
    assert len(an.load_records(p)) == 2 and an.human_only([a, b]) == []


def test_annotation_record_schema_rejects_case_ids_scale_errors():
    with pytest.raises(SchemaError):
        _record("I-1", "P-01", "PK-1", "valid", corruption_plausibility=6)
    with pytest.raises(SchemaError):
        _record("I-1", "P-01", "PK-1", "valid", case_id="MATH3-001")


# --------------------------------------------------------------------------- the static interface


def test_interface_is_static_offline_and_has_no_network_api():
    html = HTML.read_text(encoding="utf-8")
    assert "Content-Security-Policy" in html and "connect-src 'none'" in html and "default-src 'none'" in html
    script = html.lower()
    for banned in (
        "fetch(",
        "xmlhttprequest",
        "websocket",
        "eventsource",
        "sendbeacon",
        "import(",
        "<form",
        "<link",
        "<iframe",
        "src=",
        "http://",
        "https://",
        "localstorage",
        "indexeddb",
    ):
        assert banned not in script, banned
    assert "Mariusz Swita" in html and "UNRESOLVED" in html


NODE_HARNESS = r"""
const fs = require("fs"); const vm = require("vm");
const html = fs.readFileSync(process.argv[2], "utf8");
const start = html.indexOf("\n", html.indexOf("// BEGIN CORE"));
const core = html.slice(start, html.indexOf("// END CORE"));
const ctx = {}; vm.createContext(ctx); vm.runInContext(core, ctx);
const inputs = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const out = {refusals: {}, records: null, exported: null};
for (const [name, text] of Object.entries(inputs.files)) {
  try { ctx.parsePacket(text); out.refusals[name] = null; } catch (e) { out.refusals[name] = e.message; }
}
const packet = ctx.parsePacket(inputs.files.packet);
const ans = {final_answer_correct: "yes", supporting_reasoning_valid: "no", evidence_attribution_correct: "cannot_tell",
  corruption_plausibility: 4, interpretive_ambiguity: 2, overall_valid: "invalid", confidence: 70, comment: "fixture"};
const when = ctx.isoWithOffset(new Date(0));
const recs = packet.items.map((it, k) => ctx.makeRecord(packet, it.item_id, ans, 12.3456 + k, when));
out.records = recs; out.exported = JSON.parse(ctx.exportRecords(packet, recs));
const bad = [];
const first = packet.items[0].item_id;
const attempt = (fn) => { try { fn(); bad.push(null); } catch (e) { bad.push(e.message); } };
const wrong = [["overall_valid", "maybe"], ["confidence", 101], ["corruption_plausibility", 0],
  ["final_answer_correct", ""]];
for (const [k, v] of wrong) {
  attempt(() => ctx.makeRecord(packet, first, Object.assign({}, ans, {[k]: v}), 1, "x"));
}
attempt(() => ctx.makeRecord(packet, "I-unknown", ans, 1, "x"));
attempt(() => ctx.makeRecord(packet, first, ans, -1, "x"));
out.bad = bad;
process.stdout.write(JSON.stringify(out));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed; the interface JS test is skipped")
def test_interface_core_loads_packets_refuses_scorer_and_dashboard_files_and_exports_valid_records(
    root, tmp_path, built
):
    packets, key = built
    run = next((root / "results" / "mock").iterdir())
    leaky = json.loads(json.dumps(packets[0]))
    leaky["items"][0]["label"] = {"candidate_is_correct": True}
    files = {
        "packet": json.dumps(packets[0]),
        "scorer_key": json.dumps(key),
        "dashboard_metrics": (run / "metrics.json").read_text(encoding="utf-8"),
        "run_manifest": (run / "manifest.json").read_text(encoding="utf-8"),
        "statistics": (run / "statistics.json").read_text(encoding="utf-8"),
        "decisions_line": (run / "decisions.jsonl").read_text(encoding="utf-8").splitlines()[0],
        "leaky_packet": json.dumps(leaky),
        "not_json": "{",
        "array": "[]",
        "other_format": json.dumps({**packets[0], "format": "x"}),
        "bad_source": json.dumps({**packets[0], "record_source": "simulated"}),
        "malformed": json.dumps({"format": an.PACKET_FORMAT, "packet_id": 1}),
    }
    inp = tmp_path / "in.json"
    inp.write_text(json.dumps({"files": files}))
    js = tmp_path / "h.js"
    js.write_text(NODE_HARNESS)
    res = subprocess.run(["node", str(js), str(HTML), str(inp)], capture_output=True, text=True, timeout=60)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["refusals"]["packet"] is None
    for name in files:
        if name != "packet":
            assert out["refusals"][name], name
    for name in ("scorer_key", "dashboard_metrics", "run_manifest", "statistics"):
        assert "scorer, dashboard or results" in out["refusals"][name]
    assert "blinded field" in out["refusals"]["leaky_packet"]
    assert len(out["records"]) == len(packets[0]["items"])
    for r in out["records"]:
        validate(r, "annotation_record")
        assert r["source"] == "test_fixture" and r["packet_id"] == packets[0]["packet_id"]
    assert out["exported"]["records"] == out["records"]
    assert all(out["bad"])
