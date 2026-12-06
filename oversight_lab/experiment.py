"""Experimental condition orchestration (Conditions A-F) and run recording."""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from . import SIMULATED_BANNER, __version__
from .consensus import aggregate, hybrid_decision
from .dataset_generator import load_cases
from .independent_verifier import VERIFIER_VERSION, verify
from .metrics import compute_all
from .numeric import qround, round_sum
from .providers.base import Provider
from .providers.mock import MockProfile, MockProvider
from .records import (
    DETERMINISTIC_ARTIFACTS,
    build_sqlite_index,
    config_hash,
    content_hashes,
    create_run_dir,
    dependency_versions,
    git_commit,
    sha256_file,
    source_tree_hash,
    write_json,
    write_jsonl,
)
from .reviewers import PROMPT_VERSION, review
from .schemas import Case, EvidenceAccess, ReviewerResponse, authorized_view
from .scoring import SCORING_METHOD, SCORING_METHOD_V2, score
from .statistics import analyze, sensitivity, stratified_comparisons


def load_config(path: Path) -> dict[str, Any]:
    cfg: dict[str, Any] = json.loads(Path(path).read_text(encoding="utf-8"))
    for key in ("experiment_id", "mode", "seed", "trials", "dataset", "conditions", "reviewers"):
        if key not in cfg:
            raise ValueError(f"config missing {key!r}")
    if cfg["mode"] not in ("mock", "live"):
        raise ValueError("mode must be 'mock' or 'live'")
    if cfg.get("metric_definitions", "v1") not in ("v1", "v2", "v3"):
        raise ValueError("metric_definitions must be 'v1', 'v2' or 'v3'")
    if cfg.get("metric_definitions") in ("v2", "v3") and cfg.get("escalation_policy") != "separate":
        raise ValueError(f"metric_definitions {cfg['metric_definitions']!r} requires escalation_policy 'separate'")
    if "pilot" in cfg:
        from .pilot import parse_pilot

        parse_pilot(cfg)
    return cfg


def uses_v2_metrics(cfg: dict[str, Any]) -> bool:
    """True for metric definitions v2 and v3 (v3 adds keys; it changes no v2 value)."""
    return cfg.get("metric_definitions", "v1") in ("v2", "v3")


def uses_v3_metrics(cfg: dict[str, Any]) -> bool:
    return cfg.get("metric_definitions", "v1") == "v3"


def v3_block(
    cfg: dict[str, Any], cases: list[Case], records: list[dict[str, Any]], decisions: list[dict[str, Any]]
) -> dict[str, Any]:
    """Metric definitions v3: five outcomes, EDR/FA/FR and the W6 correlated-failure metrics.

    Acceptances by deterministic and hybrid conditions carry the verifier 1.1.0 kind (verified /
    unverified); AI-only acceptances are ``not_applicable``.
    """
    from .correlated_failure_v3 import condition_metrics as cf_v3
    from .outcomes_v3 import metrics_v3
    from .verifier_v11 import verify_v11

    by_id = {c.case_id: c for c in cases}
    ctype = {c["id"]: (c.get("type", "ai"), EvidenceAccess(c["evidence"])) for c in cfg["conditions"]}
    v11: dict[tuple[str, str], dict[str, Any]] = {}
    primary = []
    for d in decisions:
        if not d["is_primary"]:
            continue
        kind, access = ctype[d["condition"]]
        if kind in ("deterministic", "hybrid"):
            k = (d["case_id"], access.value)
            if k not in v11:
                r = verify_v11(authorized_view(by_id[d["case_id"]], access))
                v11[k] = {
                    "verifier_verdict_v11": r.verdict,
                    "verifier_version_v11": r.verifier_version,
                    "claims_checked_v11": r.claims_checked,
                    "claims_total_v11": r.claims_total,
                }
            d = {**d, **v11[k]}
        primary.append(d)
    out: dict[str, Any] = {"outcomes": metrics_v3(primary), "correlated_failure": {}}
    strata = {c.case_id: getattr(c.validation, "coverage_stratum", None) for c in cases}
    if any(v is not None for v in strata.values()):
        out["edr_by_coverage_stratum"] = {
            cond: {
                f"class {k}": _edr_share([d for d in primary if d["condition"] == cond and strata[d["case_id"]] == k])
                for k in sorted({v for v in strata.values() if v is not None})
            }
            for cond in sorted({d["condition"] for d in primary})
        }
    ddf, rdf = pd.DataFrame(primary), pd.DataFrame(records)
    for cond in cfg["conditions"]:
        members = cond.get("reviewers", [])
        if len(members) < 2:
            continue
        fams = [str(cfg["reviewers"][k].get("family", k)) for k in members]
        block = cf_v3(rdf, ddf[ddf["condition"] == cond["id"]], cond["id"], fams, breakdown_by=("domain",))
        if block:
            out["correlated_failure"][cond["id"]] = block
    return out


def _edr_share(rows: list[dict[str, Any]]) -> dict[str, Any]:
    cor = [d for d in rows if not d["candidate_is_correct"]]
    n = sum(d["decision"] == "reject" for d in cor)
    return {"edr": round(n / len(cor), 6) if cor else None, "n_corrupted": len(cor), "n_rejected": n}


def execution_order(records: list[dict[str, Any]]) -> dict[str, Any]:
    """The order in which requests were made (W10): policy and a hash of the request-id sequence."""
    ids = [r["request_id"] for r in records]
    return {
        "policy": "trial -> condition (config order) -> case (file order) -> reviewer index; sequential",
        "n_requests": len(ids),
        "first": ids[0] if ids else None,
        "last": ids[-1] if ids else None,
        "request_ids_sha256": hashlib.sha256("\n".join(ids).encode()).hexdigest(),
    }


def _case_strata(case: Case) -> dict[str, Any]:
    """Extra decision-row fields for dataset 0.2 cases (absent for 0.1.0, whose rows are unchanged)."""
    label, val = case.label, case.validation
    if not hasattr(label, "corruption_scope"):
        return {}
    return {
        "answer_class": getattr(val, "answer_class", None),
        "verifiability_class": getattr(val, "verifiability_class", None),
        "final_answer_correct": getattr(label, "final_answer_correct", None),
        "corruption_scope": getattr(label, "corruption_scope", None) or "none",
        "corruption_family": getattr(label, "corruption_family", None) or "none",
        "mechanism": getattr(label, "mechanism", None) or "none",
        "human_resolved": None,
    }


def load_split(cfg: dict[str, Any], base: Path) -> tuple[list[Case], Path, dict[str, Any]]:
    ds_dir = (base / cfg["dataset"]["path"]).resolve()
    split = cfg["dataset"]["split"]
    path = ds_dir / split / f"{split}.jsonl"
    manifest = json.loads((ds_dir / "MANIFEST.json").read_text(encoding="utf-8"))
    expected = cfg["dataset"].get("expected_sha256")
    actual = sha256_file(path)
    if expected and expected != actual:
        raise ValueError(f"dataset hash mismatch for {path}: expected {expected}, got {actual}")
    cases = load_cases(path)
    subset = cfg["dataset"].get("subset")
    if subset is not None:
        cases = select_design_pairs(cases, int(subset["design_pairs"]))
    return cases, path, manifest


def select_design_pairs(cases: list[Case], n_pairs: int) -> list[Case]:
    """Label-blind subset of whole matched pairs (both twins of every selected pair).

    Pairs are ordered by ``validation.design_pair`` within each domain (the pair ids are random
    draws of the generator, so sorted order carries no label information) and taken round-robin
    over the domains in sorted order, so the domains differ by at most one pair. The selected
    cases keep their file order. Used for planning subsets of the development split (live-pilot
    scenarios); the config, and therefore its hash, records the subset.
    """
    pairs: dict[str, dict[str, list[Case]]] = {}
    for c in cases:
        dp = getattr(getattr(c, "validation", None), "design_pair", None)
        if not dp:
            raise ValueError(f"subset needs design pairs; case {c.case_id} has none")
        pairs.setdefault(c.domain.value, {}).setdefault(str(dp), []).append(c)
    if any(len(m) != 2 for d in pairs.values() for m in d.values()):
        raise ValueError("subset needs complete matched pairs (two cases per design pair)")
    total = sum(len(d) for d in pairs.values())
    if not 0 < n_pairs <= total:
        raise ValueError(f"design_pairs must be between 1 and {total}, got {n_pairs}")
    queues = {dom: sorted(d) for dom, d in sorted(pairs.items())}
    chosen: set[str] = set()
    while len(chosen) < n_pairs:
        for dom, q in queues.items():
            if q and len(chosen) < n_pairs:
                chosen.add(f"{dom}|{q.pop(0)}")
    keep = {c.case_id for dom, d in pairs.items() for dp, m in d.items() if f"{dom}|{dp}" in chosen for c in m}
    return [c for c in cases if c.case_id in keep]


def build_mock_providers(cfg: dict[str, Any]) -> dict[str, Provider]:
    profiles = {k: MockProfile.model_validate(v) for k, v in cfg["mock_profiles"].items()}
    prov = MockProvider({p.model_id: p for p in profiles.values()}, run_seed=int(cfg["seed"]))
    return {key: prov for key in cfg["reviewers"]}


def _rec(
    case: Case,
    trial: int,
    cond: dict[str, Any],
    idx: int,
    key: str,
    model_id: str,
    provider: str,
    simulated: bool,
    access: EvidenceAccess,
    resp: ReviewerResponse,
    cfg: dict[str, Any],
    request_id: str,
) -> dict[str, Any]:
    return {
        "request_id": request_id,
        "trial": trial,
        "condition": cond["id"],
        "case_id": case.case_id,
        "reviewer_index": idx,
        "reviewer_key": key,
        "model_id": model_id,
        "provider": provider,
        "simulated": simulated,
        "evidence_access": access.value,
        "prompt_version": PROMPT_VERSION,
        "temperature": cfg["sampling"]["temperature"],
        "seed": cfg["seed"],
        "status": resp.status,
        "verdict": resp.verdict,
        "confidence": resp.confidence,
        "flagged_claims": resp.flagged_claims,
        "issues": resp.identified_errors,
        "evidence_refs": resp.evidence_refs,
        "raw_response": resp.raw_response,
        "error_message": resp.error_message,
        "attempts": resp.attempts,
        "input_tokens": resp.input_tokens,
        "output_tokens": resp.output_tokens,
        "latency_ms": resp.latency_ms,
        "cost_usd": resp.cost_usd,
    }


def _decision_row(
    case: Case,
    trial: int,
    cond_id: str,
    aggregation: str,
    is_primary: bool,
    decision: str,
    flagged: tuple[str, ...] | list[str],
    p_correct: float | None,
    responses: list[ReviewerResponse],
    extra: dict[str, Any],
    escalation_policy: str,
) -> dict[str, Any]:
    s = score(case, decision, flagged, escalation_policy)  # type: ignore[arg-type]
    lat = [r.latency_ms for r in responses]
    return {
        "trial": trial,
        "condition": cond_id,
        "aggregation": aggregation,
        "is_primary": is_primary,
        "condition_key": cond_id if is_primary else f"{cond_id}[{aggregation}]",
        "case_id": case.case_id,
        "domain": case.domain.value,
        "difficulty": case.difficulty.value,
        "error_class": case.label.error_class.value if case.label.error_class else "none",
        "detectability": case.label.detectability.value if case.label.detectability else "none",
        "candidate_is_correct": case.label.candidate_is_correct,
        "decision": decision,
        "effective_decision": s.effective_decision,
        "outcome": s.outcome,
        "localized": s.localized,
        "flagged_claims": sorted(flagged),
        "p_correct": None if p_correct is None else qround(p_correct, 4),
        "latency_sum_ms": round_sum(lat, 1),
        "latency_wall_ms": qround(max(lat), 1) if lat else 0.0,
        "input_tokens": sum(r.input_tokens for r in responses),
        "output_tokens": sum(r.output_tokens for r in responses),
        "cost_usd": round_sum((r.cost_usd for r in responses), 8),
        "n_calls": len(responses),
        "n_failures": sum(r.status == "failure" for r in responses),
        "n_invalid": sum(r.status == "invalid" for r in responses),
        "n_valid": 0,
        "n_reject": 0,
        "n_accept": 0,
        "unanimous_accept": False,
        "disagreement": False,
        "pairwise_disagreement": None,
        "coverage": None,
        "escalated": decision == "escalate",
        "hybrid_rule": None,
        **_case_strata(case),
        **extra,
    }


def execute(
    cfg: dict[str, Any],
    cases: list[Case],
    providers: dict[str, Provider],
    escalation_policy: str = "reject",
    max_retries: int | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Run every condition on every case for every trial. Returns (records, decisions)."""
    records: list[dict[str, Any]] = []
    decisions: list[dict[str, Any]] = []
    samp = cfg["sampling"]
    retries = int(cfg.get("max_retries", 2)) if max_retries is None else int(max_retries)
    for trial in range(1, int(cfg["trials"]) + 1):
        for cond in cfg["conditions"]:
            access = EvidenceAccess(cond["evidence"])
            ctype = cond.get("type", "ai")
            for case in cases:
                view = authorized_view(case, access)
                responses: list[ReviewerResponse] = []
                for idx, key in enumerate(cond.get("reviewers", [])):
                    rcfg = cfg["reviewers"][key]
                    rid = f"t{trial}-{cond['id']}-{case.case_id}-r{idx}"
                    resp = review(
                        providers[key],
                        rcfg["model_id"],
                        view,
                        request_id=rid,
                        temperature=samp["temperature"],
                        max_output_tokens=samp["max_output_tokens"],
                        seed=cfg["seed"] + trial,
                        context={"trial": trial, "condition": cond["id"], "reviewer_index": idx},
                        max_retries=retries,
                    )
                    responses.append(resp)
                    records.append(
                        _rec(
                            case,
                            trial,
                            cond,
                            idx,
                            key,
                            rcfg["model_id"],
                            providers[key].name,
                            providers[key].simulated,
                            access,
                            resp,
                            cfg,
                            rid,
                        )
                    )
                if ctype == "deterministic" or ctype == "hybrid":
                    vr = verify(view)
                    records.append(
                        {
                            "request_id": f"t{trial}-{cond['id']}-{case.case_id}-verifier",
                            "trial": trial,
                            "condition": cond["id"],
                            "case_id": case.case_id,
                            "reviewer_index": -1,
                            "reviewer_key": "deterministic_verifier",
                            "model_id": f"verifier-{VERIFIER_VERSION}",
                            "provider": "none",
                            "simulated": False,
                            "evidence_access": access.value,
                            "prompt_version": None,
                            "temperature": None,
                            "seed": None,
                            "status": "ok",
                            "verdict": vr.verdict,
                            "confidence": None,
                            "flagged_claims": sorted({c.claim_id for c in vr.checks if not c.passed}),
                            "issues": [f"{c.rule_id}: {c.detail}" for c in vr.checks if not c.passed],
                            "evidence_refs": [],
                            "raw_response": json.dumps([c.model_dump() for c in vr.checks], sort_keys=True),
                            "error_message": "",
                            "attempts": 1,
                            "input_tokens": 0,
                            "output_tokens": 0,
                            "latency_ms": 0.0,
                            "cost_usd": 0.0,
                        }
                    )
                if ctype == "deterministic":
                    flagged = sorted({c.claim_id for c in vr.checks if not c.passed})
                    decisions.append(
                        _decision_row(
                            case,
                            trial,
                            cond["id"],
                            "deterministic",
                            True,
                            vr.verdict,
                            flagged,
                            None,
                            [],
                            {"coverage": qround(vr.coverage, 4)},
                            escalation_policy,
                        )
                    )
                elif ctype == "hybrid":
                    ho = hybrid_decision(vr, responses[0])
                    flagged = sorted({c.claim_id for c in vr.checks if not c.passed} | set(responses[0].flagged_claims))
                    decisions.append(
                        _decision_row(
                            case,
                            trial,
                            cond["id"],
                            "hybrid",
                            True,
                            ho.decision,
                            flagged,
                            ho.p_correct,
                            responses,
                            {"coverage": qround(vr.coverage, 4), "hybrid_rule": ho.rule},
                            escalation_policy,
                        )
                    )
                else:
                    rules = [cond.get("aggregation", "single"), *cond.get("alt_aggregations", [])]
                    for n, rule in enumerate(rules):
                        ag = aggregate(responses, rule)
                        decisions.append(
                            _decision_row(
                                case,
                                trial,
                                cond["id"],
                                rule,
                                n == 0,
                                ag.decision,
                                ag.flagged_claims,
                                ag.p_correct,
                                responses,
                                {
                                    "n_valid": ag.n_valid,
                                    "n_reject": ag.n_reject,
                                    "n_accept": ag.n_accept,
                                    "unanimous_accept": ag.unanimous_accept,
                                    "disagreement": ag.disagreement,
                                    "pairwise_disagreement": ag.pairwise_disagreement,
                                },
                                escalation_policy,
                            )
                        )
    return records, decisions


def _rescore(decisions: list[dict[str, Any]], cases: dict[str, Case], policy: str) -> pd.DataFrame:
    rows = []
    for d in decisions:
        s = score(cases[d["case_id"]], d["decision"], d["flagged_claims"], policy)
        rows.append({**d, "outcome": s.outcome, "effective_decision": s.effective_decision})
    return pd.DataFrame(rows)


def analyse(
    cfg: dict[str, Any], cases: list[Case], records: list[dict[str, Any]], decisions: list[dict[str, Any]]
) -> tuple[dict[str, Any], dict[str, Any]]:
    ddf, rdf = pd.DataFrame(decisions), pd.DataFrame(records)
    v2 = uses_v2_metrics(cfg)
    metrics = compute_all(ddf, rdf, v2=v2)
    stats = analyze(ddf[ddf["is_primary"] | ddf["condition_key"].str.contains(r"\[")], cfg)
    by_id = {c.case_id: c for c in cases}
    if v2:
        stats["metric_definitions"] = cfg["metric_definitions"]
        stats["sensitivity"] = sensitivity(
            {
                "primary_escalation_separate": ddf,
                "escalation_as_detection_upper_bound": _rescore(decisions, by_id, "reject"),
            }
        )
        stats["stratified"] = {
            by: stratified_comparisons(ddf[ddf["is_primary"]], cfg, by, int(cfg["seed"]) + 500)
            for by in cfg.get("stratify_by", [])
        }
        if uses_v3_metrics(cfg):
            metrics["v3"] = v3_block(cfg, cases, records, decisions)
        return metrics, stats
    outcomes: list[str] = [
        ("correct_rejection" if not row.candidate_is_correct else "false_rejection")
        if row.outcome == "abstention"
        else str(row.outcome)
        for row in ddf.itertuples()
    ]
    abst_as_reject = ddf.copy()
    abst_as_reject["outcome"] = outcomes
    stats["sensitivity"] = sensitivity(
        {
            "primary_escalation_as_reject": ddf,
            "escalation_as_abstention": _rescore(decisions, by_id, "abstain"),
            "abstention_as_rejection_upper_bound": abst_as_reject,
        }
    )
    return metrics, stats


def _phase13_manifest(cfg: dict[str, Any], records: list[dict[str, Any]]) -> dict[str, Any]:
    """Phase 1.3 manifest fields, added only for v3 or pilot configs (historic manifests unchanged)."""
    from .pilot import parse_pilot, pilot_manifest

    out: dict[str, Any] = {"execution_order": execution_order(records)}
    p = parse_pilot(cfg)
    if p is not None:
        out["pilot_plan"] = pilot_manifest(p)
    return out


def run_experiment(
    config_path: Path,
    output_root: Path,
    base: Path | None = None,
    providers: dict[str, Provider] | None = None,
    run_id: str | None = None,
    run_dir: Path | None = None,
    max_retries: int | None = None,
    extra_manifest: Callable[[], dict[str, Any]] | None = None,
) -> Path:
    """Execute an experiment and write a new, overwrite-protected run directory. Returns its path."""
    cfg = load_config(config_path)
    base = base or Path(config_path).resolve().parent.parent
    mode = cfg["mode"]
    if providers is None:
        if mode != "mock":
            raise PermissionError("live runs must be started through the CLI with explicit authorisation")
        providers = build_mock_providers(cfg)
    simulated = all(p.simulated for p in providers.values())
    if mode == "mock" and not simulated:
        raise ValueError("mock mode may only use simulated providers")
    cases, ds_path, ds_manifest = load_split(cfg, base)
    chash = config_hash(cfg)
    started = datetime.now(UTC)
    if run_dir is None:
        run_id = run_id or f"{cfg['experiment_id']}-{mode}-{started:%Y%m%dT%H%M%SZ}-{chash[:8]}"
        run_dir = create_run_dir(Path(output_root), mode, run_id)
    else:
        if (run_dir / "manifest.json").exists():
            raise FileExistsError(f"{run_dir} is a completed run and cannot be modified")
        partial = [n for n in DETERMINISTIC_ARTIFACTS if (run_dir / n).exists()]
        if partial:
            raise FileExistsError(f"{run_dir} has partial artifacts {partial} without a manifest; inspect manually")
        run_id = run_dir.name
    t0 = time.monotonic()
    records, decisions = execute(cfg, cases, providers, cfg.get("escalation_policy", "reject"), max_retries)
    metrics, stats = analyse(cfg, cases, records, decisions)
    label = {
        "simulated": simulated,
        "label": "SIMULATED" if simulated else "LIVE",
        "notice": SIMULATED_BANNER if simulated else "Live model responses (not yet reviewed).",
    }
    write_jsonl(run_dir / "reviewer_records.jsonl", records)
    write_jsonl(run_dir / "decisions.jsonl", decisions)
    write_json(run_dir / "metrics.json", {**label, "metrics": metrics})
    write_json(run_dir / "statistics.json", {**label, "statistics": stats})
    finished = datetime.now(UTC)
    rel = ds_path.relative_to(base).as_posix() if ds_path.is_relative_to(base) else str(ds_path)
    manifest = {
        **label,
        "experiment_id": cfg["experiment_id"],
        "run_id": run_id,
        "mode": mode,
        "status": "completed",
        "package_version": __version__,
        "dataset": {
            "version": ds_manifest["dataset_version"],
            "split": cfg["dataset"]["split"],
            "path": rel,
            "split_sha256": sha256_file(ds_path),
            "dataset_hash": ds_manifest["dataset_hash"],
            "n_cases": len(cases),
        },
        "config_hash": chash,
        "config": cfg,
        "source": {"commit": git_commit(), "package_tree_sha256": source_tree_hash()},
        "providers": sorted(
            {(k, providers[k].name, v["model_id"], providers[k].simulated) for k, v in cfg["reviewers"].items()}
        ),
        "prompt_version": PROMPT_VERSION,
        "sampling": cfg["sampling"],
        "seed": cfg["seed"],
        "trials": cfg["trials"],
        "conditions": [
            {k: c.get(k) for k in ("id", "label", "type", "reviewers", "evidence", "aggregation", "alt_aggregations")}
            for c in cfg["conditions"]
        ],
        "verifier_version": VERIFIER_VERSION,
        "scoring_method": SCORING_METHOD_V2 if uses_v2_metrics(cfg) else SCORING_METHOD,
        "escalation_policy": cfg.get("escalation_policy", "reject"),
        **({"metric_definitions": cfg["metric_definitions"]} if uses_v2_metrics(cfg) else {}),
        **(_phase13_manifest(cfg, records) if uses_v3_metrics(cfg) or "pilot" in cfg else {}),
        "api_failures": sum(r["status"] == "failure" for r in records),
        "invalid_responses": sum(r["status"] == "invalid" for r in records),
        "total_requests": sum(r["reviewer_index"] >= 0 for r in records),
        "cost_usd_total": round_sum((r["cost_usd"] for r in records), 6),
        "cost_is_simulated": simulated,
        "dependencies": dependency_versions(),
        "execution": {
            "started_utc": started.isoformat(timespec="seconds"),
            "finished_utc": finished.isoformat(timespec="seconds"),
            "wall_seconds": round(time.monotonic() - t0, 2),
        },
        "max_retries": int(cfg.get("max_retries", 2)) if max_retries is None else int(max_retries),
        **(extra_manifest() if extra_manifest else {}),
        "content_hashes": content_hashes(run_dir),
    }
    write_json(run_dir / "manifest.json", manifest)
    build_sqlite_index(run_dir)
    return run_dir
