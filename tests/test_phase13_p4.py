"""Phase 1.3 step P4: draft protocol, power update, live-pilot proposal (planning only), registers,
review package, completion report and version 0.3.0.

No test here calls a live model, opens a socket, runs a leakage-audit look or generates the
confirmatory split. The pilot estimates run ``oversight-lab estimate`` with no transport.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

import oversight_lab
from oversight_lab import phase13_docs as p4
from oversight_lab import pilot as pl
from oversight_lab.cli import main
from oversight_lab.dataset_generator import load_cases
from oversight_lab.experiment import load_config, load_split, select_design_pairs
from oversight_lab.leakage_audit_v3 import look_counter

SCENARIOS = ("smoke", "economical", "recommended", "expanded")
PRICES = {  # USD per 1M tokens (input, output), standard tier, read 1 Dec 2026
    "gpt-6-luna": (0.10, 0.50),
    "gpt-6.2-sol": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-4-hydrogen": (1.50, 7.50),
    "deepseek-v4-pro": (1.32, 3.96),
    "FILL-IN-MISTRAL-LARGE-4-ID": (0.70, 2.10),
}
DOCS = {
    "protocol": "docs/confirmatory_protocol_draft.md",
    "power": "docs/power_analysis_phase1_3.md",
    "pilot": "docs/live_pilot_proposal.md",
    "limitations": "LIMITATIONS.md",
    "repro": "docs/phase1_3_reproducibility_ci_report.md",
    "register": "docs/founder_decision_register.md",
    "review": "docs/review_package/README.md",
    "completion": "docs/phase1_3_completion_report.md",
}
SECTION_8 = (
    "Null and alternative hypotheses",
    "Experimental conditions",
    "Primary outcome and estimand",
    "Reviewer counts",
    "Evidence access",
    "Token and compute budget",
    "Decision threshold",
    "Statistical test",
    "Minimum meaningful effect",
    "Confidence intervals",
    "Multiple-comparison correction",
    "Missing data and abstention",
    "Acceptance and rejection criteria",
)


def _text(root: Path, key: str) -> str:
    return (root / DOCS[key]).read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def estimates(root: Path) -> dict[str, dict[str, Any]]:
    return p4.scenario_results(root)


# ----------------------------------------------------------------------------- subset


@pytest.fixture(scope="module")
def dev_cases(root: Path) -> list[Any]:
    return load_cases(root / "datasets/v0.3/development/development.jsonl")


@pytest.mark.parametrize(("pairs", "per_domain"), [(30, (8, 8, 7, 7)), (60, (15, 15, 15, 15)), (100, (25,) * 4)])
def test_design_pair_subset_is_balanced_and_keeps_twins(dev_cases, pairs, per_domain):
    s = select_design_pairs(dev_cases, pairs)
    assert len(s) == 2 * pairs and sum(not c.label.candidate_is_correct for c in s) == pairs
    by_dom = sorted({c.domain.value for c in s})
    counts = tuple(sum(c.domain.value == d and not c.label.candidate_is_correct for c in s) for d in by_dom)
    assert counts == per_domain
    twins: dict[str, int] = {}
    for c in s:
        twins[c.validation.design_pair] = twins.get(c.validation.design_pair, 0) + 1
    assert set(twins.values()) == {2}
    order = [c.case_id for c in dev_cases if c.case_id in {x.case_id for x in s}]
    assert [c.case_id for c in s] == order
    assert select_design_pairs(dev_cases, pairs) == s


def test_design_pair_subset_refusals(dev_cases, cases_v2):
    with pytest.raises(ValueError, match="between 1 and 100"):
        select_design_pairs(dev_cases, 0)
    with pytest.raises(ValueError, match="between 1 and 100"):
        select_design_pairs(dev_cases, 101)
    with pytest.raises(ValueError, match="complete matched pairs"):
        select_design_pairs(dev_cases[1:], 5)
    plain = [c for c in load_cases(Path(oversight_lab.__file__).parent.parent / "datasets/evaluation/evaluation.jsonl")]
    with pytest.raises(ValueError, match="needs design pairs"):
        select_design_pairs(plain, 1)


def test_load_split_applies_the_subset_only_when_configured(root):
    cfg = load_config(root / "configs" / "pilot_recommended.json")
    cases, path, _ = load_split(cfg, root)
    assert len(cases) == 120 and path.name == "development.jsonl"
    full = load_config(root / "configs" / "experiment_003.json")
    assert len(load_split(full, root)[0]) == 200


# ----------------------------------------------------------------------------- pilot configs


@pytest.mark.parametrize("name", SCENARIOS)
def test_scenario_configs_are_planning_only_and_development_only(root, name):
    cfg = load_config(root / "configs" / f"pilot_{name}.json")
    p = pl.parse_pilot(cfg)
    assert p is not None and p.authorization == "NOT AUTHORIZED - planning only"
    assert "NOT AUTHORIZED" in cfg["_comment"] and "F16" in cfg["_comment"]
    ds = cfg["dataset"]
    assert ds["path"] == "datasets/v0.3" and ds["split"] == "development"
    assert ds["expected_sha256"].startswith("d1fd022d")
    assert set(p.pool) <= {c["id"] for c in cfg["conditions"]}
    assert set(cfg["reviewers"]) == set(p.models)
    assert p.planning is not None and p.price_max_age_days == 7
    prov = json.loads((root / "configs" / f"providers.pilot_{name}.json").read_text(encoding="utf-8"))
    assert prov["limits"]["max_cost_usd"] == p.ceiling_usd
    for key, m in prov["models"].items():
        assert (m["usd_per_mtok_input"], m["usd_per_mtok_output"]) == PRICES[m["model_id"]]
        assert m["base_url"].startswith("https://FILL-IN-ENDPOINT") and m["api_key_env"].endswith("_API_KEY")
        assert p.models[key].price.read_on == date(2026, 12, 1)
        assert f"{m['usd_per_mtok_input']:.2f} / {m['usd_per_mtok_output']:.2f}" in p.models[key].price.source
    assert pl.check_price_freshness(p, date(2026, 12, 8))["max_age_days"] == 7
    with pytest.raises(pl.StalePrices, match="older than 7 days"):
        pl.check_price_freshness(p, date(2026, 12, 9))


def test_scenario_estimates_from_code(estimates):
    sc = {k: v["plan"]["scenario"] for k, v in estimates.items()}
    assert [sc[k]["planned_requests"] for k in SCENARIOS] == [40, 2340, 9000, 18600]
    assert [sc[k]["unique_pool_slots"] for k in SCENARIOS] == [4, 13, 25, 31]
    assert [(sc[k]["n_cases"], sc[k]["n_corrupted"]) for k in SCENARIOS] == [(10, 5), (60, 30), (120, 60), (200, 100)]
    assert [sc[k]["ceiling_usd"] for k in SCENARIOS] == [1.0, 10.0, 250.0, 550.0]
    for k in SCENARIOS:
        s = sc[k]
        assert s["within_ceilings"] and s["expected_usd"] < s["upper_bound_usd"] <= s["ceiling_usd"]
        assert s["requests_with_retry_allowance"] <= s["request_ceiling"]
        assert s["planned_requests"] == s["unique_pool_slots"] * s["n_cases"] * s["trials"]
        assert sum(r["requests"] for r in s["per_model"].values()) == s["planned_requests"]
    assert sc["smoke"]["upper_bound_usd"] < 1.0
    assert estimates["smoke"]["exit"] == 0
    for k in ("economical", "recommended", "expanded"):
        r = estimates[k]
        assert r["exit"] == 2 and r["last_line"] == "ESTIMATE EXCEEDS LIMITS: a live run would be refused"
        assert r["naive"]["calls"] > sc[k]["request_ceiling"]


def test_scenario_plan_needs_planning_assumptions(dev_cases):
    ex = json.loads(
        (Path(oversight_lab.__file__).parent.parent / "docs/examples/pilot_block_example.json").read_text()
    )["pilot"]
    p = pl.PilotConfig.model_validate(ex)
    with pytest.raises(ValueError, match="no planning assumptions"):
        pl.scenario_plan(p, dev_cases[:4], 1, {"alpha": (1.0, 1.0), "beta": (1.0, 1.0)})
    q = pl.PilotConfig.model_validate(
        {
            **ex,
            "planning": {
                "expected_output_tokens": 100,
                "tokenizer_allowance": 1.0,
                "retry_allowance": 0.0,
                "seconds_per_call": [1, 2],
            },
        }
    )
    r = pl.scenario_plan(q, dev_cases[:4], 1, {"alpha": (1.0, 0.0), "beta": (0.0, 0.0)}, 1.0, 10)
    slots = pl.pool_assembly(q)["unique_slots"]
    assert r["planned_requests"] == len(slots) * 4 and r["request_ceiling"] == 10
    assert r["within_ceilings"] is (r["requests_with_retry_allowance"] <= 10 and r["upper_bound_usd"] <= 1.0)
    assert r["per_model"]["beta"]["expected_usd"] == 0.0


def test_estimate_refuses_a_plan_over_its_request_ceiling(root, tmp_path, capsys):
    prov = json.loads((root / "configs" / "providers.pilot_smoke.json").read_text(encoding="utf-8"))
    prov["limits"]["max_requests"] = 41
    path = tmp_path / "providers.json"
    path.write_text(json.dumps(prov))
    from oversight_lab.live_runner import estimate

    a = argparse.Namespace(config=str(root / "configs" / "pilot_smoke.json"), providers=str(path))
    assert estimate(a) == 2
    assert "PILOT PLAN EXCEEDS ITS CEILING" in capsys.readouterr().out


# ----------------------------------------------------------------------------- generated docs


def test_generated_p4_documents_match_the_code(capsys):
    assert main(["phase13-docs", "--check"]) == 0
    assert capsys.readouterr().out.strip().endswith("MATCH")


def test_generated_documents_are_written_and_checked_in_a_temp_root(root, tmp_path, capsys):
    for rel in ("configs", "datasets/v0.3", "docs/live_pilot_proposal.md", str(p4.CALIBRATION_RUN / "decisions.jsonl")):
        src, dst = root / rel, tmp_path / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if src.is_dir() else shutil.copy2)(src, dst)
    (tmp_path / "docs" / "live_pilot_proposal.md").write_text(
        f"head\n{p4.BEGIN}\nstale\n{p4.END}\ntail\n", encoding="utf-8"
    )
    args = ["phase13-docs", "--root", str(tmp_path)]
    assert main([*args, "--check"]) == 1
    assert "MISMATCH" in capsys.readouterr().out
    assert main(args) == 0
    assert main([*args, "--check"]) == 0
    doc = (tmp_path / "docs" / "live_pilot_proposal.md").read_text(encoding="utf-8")
    assert doc.startswith("head\n" + p4.BEGIN) and doc.endswith(p4.END + "\ntail\n") and "stale" not in doc
    assert (tmp_path / p4.POWER_DOC).read_text(encoding="utf-8") == (root / p4.POWER_DOC).read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="no generated pilot-scenario block"):
        p4.replace_block("no markers", "x")


def test_variance_components_on_known_data():
    rows = []
    for case, diffs in (("c1", (1, 1, 1)), ("c2", (0, 0, 0)), ("c3", (1, 0, 1))):
        for t, d in enumerate(diffs, start=1):
            rows.append(
                {
                    "case_id": case,
                    "trial": t,
                    "condition_key": "A",
                    "candidate_is_correct": False,
                    "outcome": "correct_rejection" if d else "false_acceptance",
                }
            )
            rows.append(
                {
                    "case_id": case,
                    "trial": t,
                    "condition_key": "B",
                    "candidate_is_correct": False,
                    "outcome": "false_acceptance",
                }
            )
    df = pd.DataFrame(rows)
    v = p4.variance_components(df, "A", "B", "automated_detection", "corrupted")
    assert v["n_cases"] == 3 and v["trials"] == 3
    assert v["observed_difference"] == pytest.approx(round(5 / 9, 4))
    within = (0 + 0 + 1 / 3) / 3
    assert v["sigma_within"] == pytest.approx(round(within**0.5, 4))
    fa = p4.variance_components(df, "A", "B", "false_acceptance", "corrupted")
    assert fa["observed_difference"] == pytest.approx(-v["observed_difference"])
    df2 = df.assign(candidate_is_correct=True)
    assert p4.variance_components(df2, "A", "B", "false_rejection", "correct")["observed_difference"] == 0
    loss = p4.variance_components(df2, "A", "B", "loss", "all")
    assert loss["observed_difference"] == pytest.approx(-5 / 9, abs=1e-4)
    with pytest.raises(ValueError, match="unknown score"):
        p4.variance_components(df, "A", "B", "nope", "corrupted")


def test_noninferiority_power():
    assert p4.power_noninferiority(0.05, 0.0, 100) == 1.0
    assert 0.04 < p4.power_noninferiority(0.05, 10.0, 2) < 0.06
    assert p4.power_noninferiority(0.05, 0.2, 400) > p4.power_noninferiority(0.05, 0.2, 100)


def test_power_document_states_its_status(root):
    t = _text(root, "power")
    assert "SIMULATED" in t and "F7" in t and "No real-model variance" in t
    for h in ("### H1", "### H2", "### H3"):
        assert h in t


# ----------------------------------------------------------------------------- documents


def test_protocol_heading_checklist(root):
    t = _text(root, "protocol")
    assert "**DRAFT — requires founder approval before execution.**" in t
    heads = re.findall(r"^### (H\d) ", t, flags=re.M)
    assert heads == ["H1", "H2", "H3"]
    parts = re.split(r"^### H\d ", t, flags=re.M)[1:]
    for part in parts:
        sub = re.findall(r"^#### (.+)$", part.split("\n## ")[0], flags=re.M)
        assert tuple(sub) == SECTION_8
    for phrase in (
        "not pass",
        "F5",
        "audit_look_seeds(2)",
        "next",
        "Holm",
        "pair-cluster bootstrap",
        "sign-flip",
        "mixed-effects",
        "10 percentage points",
        "F8",
        "F12",
        "not**",
        "secondary",
    ):
        assert phrase in t, phrase


def test_pilot_proposal_is_preparation_only(root):
    t = _text(root, "pilot")
    assert "**PREPARATION ONLY — NOT AUTHORIZED.**" in t and "F16" in t
    assert "development split only" in t.lower() or "Dataset 0.3 development split only" in t
    for url in (
        "https://developers.openai.com/api/docs/pricing",
        "https://platform.claude.com/docs/en/about-claude/pricing",
        "https://aistudio.google.com/docs/pricing",
        "https://api-docs.deepseek.com/quick_start/pricing/",
        "https://docs.mistral.ai/inference/pricing",
    ):
        assert url in t
    for phrase in ("1 Dec 2026", "older than 7 days", "W10", "not wired into execution", "2,340", "12,960", "33,000"):
        assert phrase in t, phrase


def test_registers_and_reports_exist_with_attribution(root):
    for key in DOCS:
        if key != "limitations":
            assert "Mariusz Swita" in _text(root, key), key
    reg = _text(root, "register")
    for i in range(1, 18):
        assert re.search(rf"^\| \*\*F{i}[ a-z|*]", reg, flags=re.M), f"F{i}"
    assert "merge phase-1.2 into main" in reg and "license" in reg.lower()
    comp = _text(root, "completion")
    assert "Research direction and proposed frameworks: Mariusz Swita" in comp
    rows = re.findall(r"^\| (\d+) \| ", comp, flags=re.M)
    assert [int(r) for r in rows[:14]] == list(range(1, 15))
    for col in ("Completed", "Verified", "Simulated", "Proposed", "Unresolved"):
        assert col in comp
    assert "NOT met" in comp and "8f2a51f" in comp and "46790434782" in comp
    rep = _text(root, "repro")
    for ref in (
        "0c92aed",
        "46710918954",
        "d8f0f07",
        "46728546226",
        "69316cb",
        "a05bcdd",
        "46766543863",
        "d9918a1",
        "46770687517",
        "f919ee9",
        "46779735080",
        "8f2a51f",
        "46790434782",
    ):
        assert ref in rep, ref
    rev = _text(root, "review")
    assert "not been sent" in rev and "F13" in rev
    lim = _text(root, "limitations")
    for phrase in ("not pass", "n_pairs=3", "93.", "not-a-git-checkout", "54be92b", "F15", "G1", "G6", "mbedding"):
        assert phrase in lim, phrase


def test_version_is_0_3_0_and_boundaries_hold(root):
    assert oversight_lab.__version__ == "0.3.0"
    assert re.search(r"^version: 0\.3\.0$", (root / "CITATION.cff").read_text(encoding="utf-8"), flags=re.M)
    assert "## [0.3.0]" in (root / "CHANGELOG.md").read_text(encoding="utf-8")
    assert not (root / "LICENSE").exists()
    assert not re.search(r"^\s*license\s*=", (root / "pyproject.toml").read_text(encoding="utf-8"), flags=re.M)
    assert look_counter() == 1
    assert not (root / "datasets" / "v0.3" / "CONFIRMATORY_FREEZE.json").exists()
