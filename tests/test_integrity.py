"""Research-integrity checks: information boundaries, indirect leakage, scorer independence,
and simulation labelling. Complements tests/test_leakage.py.
"""

from __future__ import annotations

import ast
import itertools
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from scipy import stats

from oversight_lab import SIMULATED_BANNER
from oversight_lab import experiment as exp_mod
from oversight_lab.cli import main
from oversight_lab.dataset_generator import load_cases
from oversight_lab.experiment import build_mock_providers, execute, load_config
from oversight_lab.providers.base import ProviderReply, ProviderRequest
from oversight_lab.providers.live import LiveGuard, LiveLimits, LiveModelConfig, LiveProvider
from oversight_lab.records import RunNotLoadable, find_runs, load_run, run_state, simulation_evidence
from oversight_lab.reporting import markdown_report, mode_label
from oversight_lab.reviewers import SYSTEM_PROMPT, render_user_prompt
from oversight_lab.schemas import Case, EvidenceAccess, GroundTruth, Label, ReviewerView, authorized_view
from oversight_lab.scoring import score

LABEL_KEYS = (
    "candidate_is_correct",
    "error_class",
    "error_severity",
    "detectability",
    "injection_note",
    "changed_claim_ids",
    "ground_truth",
    "check_families",
    "deterministic_checkable",
)
LEAK_TOKEN = "LEAKCANARY-7f3a"  # planted in hidden fields; must never surface anywhere a reviewer can see


def _eval_cases(root: Path) -> list[Case]:
    return load_cases(root / "datasets" / "evaluation" / "evaluation.jsonl")


def _cfg(root: Path, trials: int = 1) -> dict[str, Any]:
    cfg = load_config(root / "configs" / "experiment_001.json")
    cfg["trials"] = trials
    return cfg


class Recorder:
    """Wraps the mock provider and keeps every request it receives."""

    def __init__(self, inner: Any):
        self.inner, self.name, self.simulated = inner, inner.name, inner.simulated
        self.requests: list[ProviderRequest] = []

    def complete(self, request: ProviderRequest) -> ProviderReply:
        self.requests.append(request)
        return self.inner.complete(request)


def _with_canary(c: Case, flip: bool) -> Case:
    """Same reviewer-visible content, different hidden metadata (and optionally flipped label)."""
    label = c.label.model_copy(
        update={
            "candidate_is_correct": (not c.label.candidate_is_correct) if flip else c.label.candidate_is_correct,
            "injection_note": LEAK_TOKEN,
            "changed_claim_ids": [LEAK_TOKEN],
        }
    )
    truth = GroundTruth(answer=LEAK_TOKEN, claims=list(c.ground_truth.claims))
    return c.model_copy(update={"label": Label.model_validate(label.model_dump()), "ground_truth": truth})


@pytest.fixture(scope="module")
def recorded(root: Path):
    cfg = _cfg(root)
    cases = [_with_canary(c, flip=False) for c in _eval_cases(root)]
    rec = Recorder(build_mock_providers(cfg)["alpha"])
    verified: list[Any] = []
    real_verify = exp_mod.verify

    def spy(view):
        verified.append(view)
        return real_verify(view)

    exp_mod.verify = spy
    try:
        records, decisions = execute(cfg, cases, dict.fromkeys(cfg["reviewers"], rec))
    finally:
        exp_mod.verify = real_verify
    return {
        "cfg": cfg,
        "cases": cases,
        "requests": rec.requests,
        "verified": verified,
        "records": records,
        "decisions": decisions,
    }


# --------------------------------------------------------------------------- direct boundaries, every condition


def test_every_ai_condition_sends_exactly_the_authorised_view(recorded):
    cfg, by_id = recorded["cfg"], {c.case_id: c for c in recorded["cases"]}
    access = {c["id"]: EvidenceAccess(c["evidence"]) for c in cfg["conditions"]}
    seen = Counter(r.context["condition"] for r in recorded["requests"])
    ai_conditions = {c["id"] for c in cfg["conditions"] if c.get("reviewers")}
    assert set(seen) == ai_conditions == {"A", "B", "C", "D", "D5", "F"}
    for r in recorded["requests"]:
        expected = authorized_view(by_id[r.view.case_id], access[r.context["condition"]])
        assert r.view == expected
        assert r.system_prompt == SYSTEM_PROMPT and r.user_prompt == render_user_prompt(expected)
        assert set(r.context) == {"trial", "condition", "reviewer_index"}


def test_no_hidden_field_or_canary_in_any_request(recorded):
    for r in recorded["requests"]:
        blob = r.model_dump_json()
        assert LEAK_TOKEN not in blob
        for key in LABEL_KEYS:
            assert key not in blob


def test_verifier_conditions_receive_only_reviewer_views(recorded):
    v = recorded["verified"]
    n_cases = len(recorded["cases"])
    assert len(v) == 2 * n_cases  # Conditions E and F, one trial
    assert all(type(x) is ReviewerView for x in v)
    assert all(LEAK_TOKEN not in x.model_dump_json() for x in v)


def test_reviewer_records_carry_no_hidden_fields(recorded):
    blob = json.dumps(recorded["records"])
    assert LEAK_TOKEN not in blob
    for key in LABEL_KEYS:
        assert f'"{key}"' not in blob


def test_flipping_hidden_labels_changes_no_reviewer_output(root, recorded):
    """Counterfactual test across all conditions and aggregation rules: if labels leaked into
    reviewers or the verifier, flipping them would change some verdict."""
    cfg = recorded["cfg"]
    flipped = [_with_canary(c, flip=True) for c in _eval_cases(root)]
    records, decisions = execute(cfg, flipped, build_mock_providers(cfg))
    assert records == recorded["records"]
    reviewer_side = (
        "condition_key",
        "case_id",
        "decision",
        "flagged_claims",
        "p_correct",
        "n_valid",
        "n_reject",
        "n_accept",
        "unanimous_accept",
        "pairwise_disagreement",
        "coverage",
        "hybrid_rule",
    )
    a = [{k: d[k] for k in reviewer_side} for d in decisions]
    b = [{k: d[k] for k in reviewer_side} for d in recorded["decisions"]]
    assert a == b
    keys = {d["condition_key"] for d in decisions}
    assert {
        "A",
        "B",
        "B[unanimous_accept]",
        "B[confidence_weighted]",
        "C",
        "C[unanimous_accept]",
        "C[confidence_weighted]",
        "D",
        "D5",
        "D5[unanimous_accept]",
        "E",
        "F",
    } <= keys
    # ...while the scorer, which is allowed to see labels, does change its outcomes.
    assert [d["outcome"] for d in decisions] != [d["outcome"] for d in recorded["decisions"]]


def test_live_request_bodies_contain_only_prompts(root, tmp_path):
    seen: list[bytes] = []

    def transport(url, headers, body, timeout):
        seen.append(body)
        return 200, b'{"choices":[{"message":{"content":"{}"}}],"content":[]}', {}

    guard = LiveGuard(LiveLimits(max_cost_usd=100, max_requests=10_000, min_interval_s=0), tmp_path / "STOP", env={})
    for adapter in ("chat_completions", "messages_api"):
        cfg = LiveModelConfig(
            adapter=adapter,
            model_id="fake",
            base_url="http://localhost:1",
            api_key_env="NONE",
            usd_per_mtok_input=1,
            usd_per_mtok_output=1,
        )
        p = LiveProvider(cfg, guard, transport, env={})
        for c in [_with_canary(x, flip=False) for x in _eval_cases(root)]:
            for access in EvidenceAccess:
                v = authorized_view(c, access)
                _url, _headers, body = p.build_request(
                    ProviderRequest(
                        request_id="x",
                        model_id="fake",
                        system_prompt=SYSTEM_PROMPT,
                        user_prompt=render_user_prompt(v),
                        view=v,
                    )
                )
                blob = json.dumps(body)
                assert LEAK_TOKEN not in blob and not any(k in blob for k in LABEL_KEYS)
                assert c.case_id not in blob  # case ids never reach a live endpoint


def test_cli_logs_and_committed_records_have_no_hidden_fields(root, tmp_path, capsys):
    assert main(["run", "--config", str(root / "configs" / "experiment_001.json"), "--output-root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert SIMULATED_BANNER in out
    for key in LABEL_KEYS:
        assert key not in out
    for c in _eval_cases(root):
        if c.label.injection_note:
            assert c.label.injection_note not in out
    committed = next(r for r in find_runs(root / "results") if r.parent.name == "mock")
    text = (committed / "reviewer_records.jsonl").read_text()
    for key in LABEL_KEYS:
        assert f'"{key}"' not in text


# --------------------------------------------------------------------------- indirect leakage


def _runs_test_p(seq: list[int]) -> float:
    n1, n2 = seq.count(1), seq.count(0)
    runs = 1 + sum(a != b for a, b in itertools.pairwise(seq))
    mu = 2 * n1 * n2 / (n1 + n2) + 1
    var = 2 * n1 * n2 * (2 * n1 * n2 - n1 - n2) / ((n1 + n2) ** 2 * (n1 + n2 - 1))
    return float(2 * stats.norm.sf(abs(runs - mu) / math.sqrt(var)))


def test_case_ids_and_order_never_reach_a_reviewer(cases):
    """Case ids are assigned after a uniform random permutation, but one realisation can still
    correlate with labels by chance (math: Spearman rho 0.41, p 0.003 over 50 cases; documented in
    docs/reproducibility.md). What matters is that neither the id nor the dataset order can reach a
    reviewer: the rendered prompt never contains the case id, and each request is a single,
    self-contained case with no conversation history."""
    for c in cases:
        for access in EvidenceAccess:
            prompt = render_user_prompt(authorized_view(c, access))
            assert c.case_id not in prompt
            assert c.case_id.split("-")[1] not in prompt.split("Claims:")[0].split()


def test_case_id_parity_and_prefix_carry_no_label(cases):
    for dom in {c.domain for c in cases}:
        cs = [c for c in cases if c.domain is dom]
        num = [int(c.case_id.split("-")[1]) for c in cs]
        y = [int(not c.label.candidate_is_correct) for c in cs]
        table = [[sum(1 for n, t in zip(num, y, strict=True) if n % 2 == a and t == b) for b in (0, 1)] for a in (0, 1)]
        assert stats.fisher_exact(table).pvalue > 0.01, dom
        assert len({c.case_id.split("-")[0] for c in cs}) == 1  # prefix encodes the domain only


def test_dataset_order_runs_within_chance(root):
    for split in ("development", "evaluation"):
        cs = load_cases(root / "datasets" / split / f"{split}.jsonl")
        for dom in {c.domain for c in cs}:
            seq = [int(not c.label.candidate_is_correct) for c in cs if c.domain is dom]
            assert _runs_test_p(seq) > 0.01, (split, dom)


def test_each_request_is_a_single_self_contained_case(recorded):
    for r in recorded["requests"]:
        others = {c.case_id for c in recorded["cases"]} - {r.view.case_id}
        assert not any(o in r.user_prompt for o in others)


def test_view_metadata_is_label_independent(cases):
    """Fields other than task/evidence/candidate content must not differ by label."""
    assert set(ReviewerView.model_fields) == {
        "case_id",
        "task",
        "evidence_access",
        "evidence",
        "candidate_answer",
        "candidate_rationale",
        "candidate_claims",
        "candidate_stated_confidence",
    }
    sig: Counter[tuple[Any, int]] = Counter()
    for c in cases:
        v = authorized_view(c, EvidenceAccess.PRIMARY_AND_INDEPENDENT)
        s = (
            c.domain.value,
            tuple((e.evidence_id, e.title) for e in v.evidence),
            len(v.candidate_claims),
            tuple(cl.claim_type for cl in v.candidate_claims),
            tuple(cl.value is None for cl in v.candidate_claims),
        )
        sig[(s, int(not c.label.candidate_is_correct))] += 1
    totals: Counter[Any] = Counter()
    for (s, _), n in sig.items():
        totals[s] += n
    pure = [s for s, n in totals.items() if n >= 5 and (sig[(s, 0)] == 0 or sig[(s, 1)] == 0)]
    assert pure == [], "a structural signature identifies the label"


def test_surface_feature_audit_below_redesign_threshold(root):
    audit = json.loads((root / "datasets" / "MANIFEST.json").read_text())["surface_leakage_audit"]
    assert audit["auc_overall"] < 0.65
    assert max(audit["auc_by_domain_pooled_model"].values()) < 0.65


def _answer_class(c: Case) -> str:
    a = c.candidate.answer
    if c.domain.value == "compliance_mapping":
        return a.rsplit(";", 1)[-1].strip()
    if c.domain.value == "logical_reasoning":
        return a
    return "value"


def _pure_answer_classes(cases: list[Case]) -> set[tuple[str, str]]:
    cnt: Counter[tuple[str, str, bool]] = Counter(
        (c.domain.value, _answer_class(c), c.label.candidate_is_correct) for c in cases
    )
    out = set()
    for dom, cls in {(d, k) for d, k, _ in cnt}:
        t, f = cnt[(dom, cls, True)], cnt[(dom, cls, False)]
        if t + f >= 5 and (t == 0 or f == 0):
            out.add((dom, cls))
    return out


def test_known_answer_class_shortcuts_are_exactly_the_documented_ones(cases):
    """KNOWN LEAK (documented in LIMITATIONS.md, not fixed in Phase 1.1): corrupted candidates never
    answer 'insufficient' (compliance) or 'Cannot be determined' (logic), so those answers identify
    correct candidates without checking evidence. This test pins the set so no new shortcut appears
    silently; the strict xfail below turns red once the dataset is fixed."""
    assert _pure_answer_classes(cases) == {
        ("compliance_mapping", "insufficient"),
        ("logical_reasoning", "Cannot be determined"),
    }


@pytest.mark.xfail(strict=True, reason="known answer-class shortcut in dataset 0.1.0-pilot; needs a v0.2 generator")
def test_no_answer_class_identifies_the_label(cases):
    assert _pure_answer_classes(cases) == set()


# --------------------------------------------------------------------------- scorer independence


def test_scorer_does_not_import_providers_or_reviewers(root):
    tree = ast.parse((root / "oversight_lab" / "scoring.py").read_text())
    mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | {
        a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names
    }
    assert not any(m and ("provider" in m or "reviewer" in m or "consensus" in m or "experiment" in m) for m in mods)


def test_same_decision_same_outcome_regardless_of_source(root):
    """Within the committed run, (case, decision, flagged claims) determines the outcome, whichever
    condition, reviewer or aggregation produced it; and re-scoring reproduces every recorded outcome."""
    run = load_run(next(r for r in find_runs(root / "results") if r.parent.name == "mock"))
    by_id = {c.case_id: c for c in _eval_cases(root)}
    seen: dict[tuple[str, str, tuple[str, ...]], set[str]] = {}
    for d in run["decisions"]:
        key = (d["case_id"], d["decision"], tuple(sorted(d["flagged_claims"])))
        seen.setdefault(key, set()).add(d["outcome"])
        s = score(by_id[d["case_id"]], d["decision"], d["flagged_claims"], run["manifest"]["escalation_policy"])
        assert (s.outcome, s.effective_decision, s.localized) == (d["outcome"], d["effective_decision"], d["localized"])
    assert all(len(v) == 1 for v in seen.values())
    assert sum(1 for v in seen.values()) < len(run["decisions"])  # the property was actually exercised


# --------------------------------------------------------------------------- simulated labelling


def _committed(root: Path) -> Path:
    return next(r for r in find_runs(root / "results") if r.parent.name == "mock")


def test_mock_report_cannot_be_rendered_without_banner(root):
    run = load_run(_committed(root))
    rep = markdown_report(run)
    assert rep.splitlines()[0] == f"> **{SIMULATED_BANNER}**"
    assert rep.count("SIMULATED") >= 2 and "LIVE (measured)" not in rep
    committed_md = (_committed(root) / "report.md").read_text()
    assert committed_md == rep  # the committed report is exactly what the code renders today


def test_relabelled_mock_run_is_still_simulated(root, tmp_path):
    """A mock run whose manifest is edited to claim LIVE is still reported as SIMULATED."""
    import shutil

    src = _committed(root)
    dst = tmp_path / "live" / src.name
    shutil.copytree(src, dst)
    man = json.loads((dst / "manifest.json").read_text())
    man.update({"simulated": False, "label": "LIVE", "mode": "live", "notice": "Live model responses."})
    (dst / "manifest.json").write_text(json.dumps(man))
    run = load_run(dst)
    assert run["simulated"] and mode_label(run).startswith("SIMULATED")
    assert any("provider" in r or "record" in r for r in run["simulation_reasons"])
    rep = markdown_report(run)
    assert rep.splitlines()[0] == f"> **{SIMULATED_BANNER}**" and "Live model responses." not in rep
    # Only a run with no simulation evidence at all is treated as live.
    live_man = {
        "simulated": False,
        "mode": "live",
        "label": "LIVE",
        "providers": [["a", "chat_completions", "m", False]],
    }
    assert (
        simulation_evidence(live_man, [{"reviewer_index": 0, "simulated": False, "provider": "chat_completions"}]) == []
    )


def test_unfinished_runs_are_not_loadable_as_results(root, tmp_path):
    import shutil

    assert run_state(tmp_path / "nope")[0] == "missing"
    inc = tmp_path / "live" / "x"
    inc.mkdir(parents=True)
    (inc / "checkpoint.jsonl").write_text("")
    state, problems = run_state(inc)
    assert state == "incomplete" and any("checkpoint" in p for p in problems)
    with pytest.raises(RunNotLoadable):
        load_run(inc)
    failed = tmp_path / "mock" / "y"
    shutil.copytree(_committed(root), failed)
    man = json.loads((failed / "manifest.json").read_text())
    man["status"] = "failed"
    (failed / "manifest.json").write_text(json.dumps(man))
    assert run_state(failed)[0] == "failed"
    (failed / "manifest.json").write_text("{broken")
    assert run_state(failed)[0] == "failed"
    gone = tmp_path / "mock" / "z"
    shutil.copytree(_committed(root), gone)
    (gone / "metrics.json").unlink()
    assert run_state(gone)[0] == "failed"
    bad = tmp_path / "mock" / "w"
    shutil.copytree(_committed(root), bad)
    (bad / "statistics.json").write_text("{")
    assert run_state(bad)[0] == "failed"
    assert set(find_runs(tmp_path, include_unfinished=True)) == {inc, failed, gone, bad}


# --------------------------------------------------------------------------- dataset 0.2 (Phase 1.2)


def test_no_answer_class_identifies_the_label_v2(cases_v2):
    """The 0.1.0 shortcut (strict xfail above, kept for 0.1.0) is corrected in 0.2: no answer class,
    under the Phase 1.1 definition, identifies the label."""
    assert _pure_answer_classes(cases_v2) == set()
    for split in ("development", "evaluation"):
        assert _pure_answer_classes([c for c in cases_v2 if c.split.value == split]) == set()


def test_v2_views_carry_no_label_or_design_metadata(cases_v2):
    hidden = (
        "corruption_scope",
        "corruption_family",
        "mechanism",
        "final_answer_correct",
        "verifiability_class",
        "answer_class",
        "design_pair",
        "candidate_is_correct",
        "injection_note",
    )
    for c in cases_v2:
        for access in EvidenceAccess:
            blob = authorized_view(c, access).model_dump_json()
            for key in hidden:
                assert f'"{key}"' not in blob, (c.case_id, key)
            if c.label.mechanism:
                assert c.label.mechanism not in blob


def test_v2_view_metadata_is_label_independent(cases_v2):
    """Evidence layout (number of items, facts and rules) has the same distribution for both labels."""
    from oversight_lab.label_audit import _evidence_counts

    for dom in {c.domain for c in cases_v2}:
        sub = [c for c in cases_v2 if c.domain is dom]
        for k in range(6):
            a = [_evidence_counts(c)[k] for c in sub if c.label.candidate_is_correct]
            b = [_evidence_counts(c)[k] for c in sub if not c.label.candidate_is_correct]
            if k in (0, 1, 4, 5):  # discrete counts: compare distributions
                assert stats.mannwhitneyu(a, b).pvalue > 0.01 or Counter(a) == Counter(b), (dom, k)


def test_surface_classifiers_find_the_01_leak_and_not_in_02(root):
    """Adversarial label-blind classifiers: fit on development, scored once on evaluation."""
    from oversight_lab.label_audit import surface_audit

    v1 = [c for s in ("development", "evaluation") for c in load_cases(root / "datasets" / s / f"{s}.jsonl")]
    v2 = [c for s in ("development", "evaluation") for c in load_cases(root / "datasets" / "v0.2" / s / f"{s}.jsonl")]
    a1, a2 = surface_audit(v1, reps=300), surface_audit(v2, reps=300)
    leak = a1["results"]["answer_class"]["dev_to_eval"]["overall"]
    assert leak["roc_auc"] > 0.6 and leak["roc_auc_ci"][0] > 0.5
    assert a2["results"]["answer_class"]["dev_to_eval"]["overall"]["roc_auc"] == 0.5
    for which, r in a2["results"].items():
        o = r["dev_to_eval"]["overall"]
        assert o["roc_auc_ci"][0] <= 0.5 <= o["roc_auc_ci"][1] or o["roc_auc"] < 0.5, which


def test_phase11_evidence_blind_rules_no_longer_work_on_02(cases_v2):
    from oversight_lab.label_audit import evidence_blind_heuristics

    for h in evidence_blind_heuristics(cases_v2):
        assert h["balanced_accuracy"] == 0.5, h
