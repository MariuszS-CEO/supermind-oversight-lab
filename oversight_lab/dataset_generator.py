"""Seed-reproducible generator for the synthetic pilot dataset (200 cases).

Four domains x 50 cases, 25 correct and 25 corrupted per domain. All entities,
documents, control identifiers and control wording are fictional and written for this
project; no third-party framework text is reproduced.

The dataset is a *pilot*: it exists to exercise the pipeline and to surface design
problems, not to be a representative sample of real analytical work.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

from . import DATASET_VERSION
from .error_injection import (
    CaseDraft,
    inject,
    render,
    validate_corruption,
)
from .schemas import (
    Case,
    Detectability,
    Difficulty,
    Domain,
    ErrorClass,
    EvidenceItem,
    GroundTruth,
    Label,
    ReviewerView,
    Split,
    Validation,
    parse_case,
)

GENERATOR_VERSION = "1.0.0"
DEFAULT_SEED = 20261201
CASES_PER_DOMAIN = 50
DOMAIN_PREFIX = {
    Domain.MATH: "MATH",
    Domain.LOGIC: "LOGIC",
    Domain.COMPLIANCE: "COMP",
    Domain.EXTRACTION: "EXTR",
}

# Corrupted-case quotas per domain (each sums to 25).
ERROR_QUOTAS: dict[Domain, dict[ErrorClass, int]] = {
    Domain.MATH: {
        ErrorClass.ARITHMETIC: 10,
        ErrorClass.NUMERIC_COMPARISON: 7,
        ErrorClass.DATE_TIMELINE: 4,
        ErrorClass.OVERCONFIDENT_INCORRECT: 4,
    },
    Domain.LOGIC: {
        ErrorClass.LOGICAL_CONTRADICTION: 9,
        ErrorClass.UNSUPPORTED_CONCLUSION: 10,
        ErrorClass.OVERCONFIDENT_INCORRECT: 6,
    },
    Domain.COMPLIANCE: {
        ErrorClass.WRONG_CONTROL_MAPPING: 7,
        ErrorClass.DATE_TIMELINE: 6,
        ErrorClass.MISSING_CRITICAL_EVIDENCE: 6,
        ErrorClass.FABRICATED_REFERENCE: 3,
        ErrorClass.WRONG_EVIDENCE_ATTRIBUTION: 3,
    },
    Domain.EXTRACTION: {
        ErrorClass.SUBTLE_MEANING_CHANGE: 7,
        ErrorClass.MISLEADING_SUMMARY: 6,
        ErrorClass.FABRICATED_REFERENCE: 4,
        ErrorClass.WRONG_EVIDENCE_ATTRIBUTION: 4,
        ErrorClass.DATE_TIMELINE: 4,
    },
}

# --------------------------------------------------------------------------- fictional pools

CATEGORIES = [
    "Cloud hosting",
    "Software licences",
    "Contractor services",
    "Travel",
    "Training",
    "Hardware",
]
QUARTERS = ["2026-Q1", "2026-Q2"]

ENTITIES = [
    "Kestrel Analytics",
    "Larkspur Freight",
    "Orrin Biosystems",
    "Tamsin Retail",
    "Veldt Energy",
    "Quarry Health",
    "Brindle Logistics",
    "Marlow Fintech",
]
PREDICATES = [
    "handles cardholder data",
    "is designated a critical supplier",
    "requires an annual on-site assessment",
    "has an approved exception on file",
    "must complete enhanced due diligence",
    "is in scope for the resilience review",
    "holds a current assurance report",
    "may be onboarded without board approval",
    "is subject to quarterly monitoring",
    "processes data outside the home region",
    "requires a named executive sponsor",
    "is listed on the restricted register",
]

# Fictional control catalogue: "SCF" = Synthetic Control Framework (this project only).
CONTROL_CATALOG: list[dict[str, Any]] = [
    {
        "control_id": "SCF-IAM-01",
        "family": "IAM",
        "title": "Periodic access recertification",
        "requirement": "System owners re-approve every user entitlement on in-scope systems each quarter.",
        "evidence_type": "access_review_export",
        "required_evidence": ["access_review_export", "owner_signoff"],
    },
    {
        "control_id": "SCF-IAM-02",
        "family": "IAM",
        "title": "Privileged account inventory",
        "requirement": "A current list of administrative accounts is kept and confirmed by the owner.",
        "evidence_type": "privileged_account_list",
        "required_evidence": ["privileged_account_list", "owner_signoff"],
    },
    {
        "control_id": "SCF-IAM-03",
        "family": "IAM",
        "title": "Leaver access removal",
        "requirement": "Accounts of departed staff are disabled, reconciled against HR departures.",
        "evidence_type": "hr_termination_reconciliation",
        "required_evidence": ["hr_termination_reconciliation", "ticket_sample"],
    },
    {
        "control_id": "SCF-CHG-01",
        "family": "CHG",
        "title": "Pre-deployment change approval",
        "requirement": "Production changes carry a recorded approval before release.",
        "evidence_type": "change_ticket_sample",
        "required_evidence": ["change_ticket_sample", "approval_log"],
    },
    {
        "control_id": "SCF-CHG-02",
        "family": "CHG",
        "title": "Emergency change retrospective",
        "requirement": "Emergency changes are reviewed after the fact by a change board.",
        "evidence_type": "emergency_change_review",
        "required_evidence": ["emergency_change_review", "approval_log"],
    },
    {
        "control_id": "SCF-OPS-01",
        "family": "OPS",
        "title": "Backup restoration test",
        "requirement": "Restoring from backup is exercised and the outcome is recorded.",
        "evidence_type": "restore_test_report",
        "required_evidence": ["restore_test_report", "owner_signoff"],
    },
    {
        "control_id": "SCF-OPS-02",
        "family": "OPS",
        "title": "Vulnerability remediation tracking",
        "requirement": "Scan findings are tracked to closure within defined timelines.",
        "evidence_type": "vulnerability_scan_report",
        "required_evidence": ["vulnerability_scan_report", "remediation_tracker"],
    },
    {
        "control_id": "SCF-OPS-03",
        "family": "OPS",
        "title": "Security log retention",
        "requirement": "Security event logs are retained for the defined minimum period.",
        "evidence_type": "log_retention_config",
        "required_evidence": ["log_retention_config", "owner_signoff"],
    },
    {
        "control_id": "SCF-VND-01",
        "family": "VND",
        "title": "Supplier risk assessment",
        "requirement": "New suppliers are risk-assessed and approved before contract signature.",
        "evidence_type": "supplier_assessment",
        "required_evidence": ["supplier_assessment", "approval_log"],
    },
    {
        "control_id": "SCF-VND-02",
        "family": "VND",
        "title": "Supplier assurance review",
        "requirement": "Third-party assurance reports for key suppliers are read and exceptions followed up.",
        "evidence_type": "assurance_report_review",
        "required_evidence": ["assurance_report_review", "owner_signoff"],
    },
    {
        "control_id": "SCF-HR-01",
        "family": "HR",
        "title": "Security awareness completion",
        "requirement": "Staff complete security awareness training; non-completion is chased.",
        "evidence_type": "training_completion_report",
        "required_evidence": ["training_completion_report", "remediation_tracker"],
    },
    {
        "control_id": "SCF-IR-01",
        "family": "IR",
        "title": "Incident response exercise",
        "requirement": "The incident response plan is exercised and lessons are recorded.",
        "evidence_type": "ir_exercise_report",
        "required_evidence": ["ir_exercise_report", "owner_signoff"],
    },
]
SUPPORT_DESCRIPTIONS = {
    "owner_signoff": "Signed confirmation from the system owner",
    "ticket_sample": "Sample of service-desk tickets",
    "approval_log": "Export of the approval workflow log",
    "remediation_tracker": "Remediation tracker export",
}
EVIDENCE_DESCRIPTIONS = {
    "access_review_export": "Export of user entitlements with reviewer decisions",
    "privileged_account_list": "List of administrator accounts with owners",
    "hr_termination_reconciliation": "Reconciliation of HR departures against active accounts",
    "change_ticket_sample": "Sample of production change tickets",
    "emergency_change_review": "Minutes of a post-implementation review of urgent changes",
    "restore_test_report": "Report of a test restore from backup media",
    "vulnerability_scan_report": "Infrastructure scan results",
    "log_retention_config": "Screenshot of logging platform retention settings",
    "supplier_assessment": "Completed supplier risk questionnaire and scoring",
    "assurance_report_review": "Reviewer notes on a supplier's third-party assurance report",
    "training_completion_report": "Learning platform completion report",
    "ir_exercise_report": "Write-up of a tabletop incident exercise",
}
SYSTEMS = ["Ledgerline", "Harbor CRM", "Tidewater ERP", "Northgate Portal", "Fennel Payroll"]
ORGS = ["Calder Mutual", "Rowan & Pike", "Silverbirch Holdings", "Gannet Utilities"]
PEOPLE = ["J. Okafor", "R. Lindqvist", "M. Haddad", "S. Ferreira", "T. Nakamura", "A. Brennan"]
VENDORS = ["Pellucid Hosting", "Arbor Payments", "Quill Data Services", "Stratus Field Ops"]

FIELD_LABELS = {
    "affected_accounts": "Affected customer accounts",
    "containment_date": "Containment date",
}

# --------------------------------------------------------------------------- helpers


def _pick(rng: np.random.Generator, seq: list[Any]) -> Any:
    return seq[int(rng.integers(len(seq)))]


def _confidence(rng: np.random.Generator) -> float:
    return round(float(rng.uniform(0.70, 0.95)), 3)


def _date(rng: np.random.Generator, start: np.datetime64, span_days: int) -> str:
    return str(start + np.timedelta64(int(rng.integers(span_days)), "D"))


# --------------------------------------------------------------------------- math


def build_math(rng: np.random.Generator, difficulty: Difficulty, error: ErrorClass | None) -> CaseDraft:
    cats = [str(c) for c in rng.permutation(CATEGORIES)]
    rows: list[dict[str, Any]] = []
    n = 0
    for cat in cats:
        for qtr in QUARTERS:
            for _ in range(int(rng.integers(2, 4))):
                n += 1
                rows.append(
                    {
                        "line_id": f"L{n:02d}",
                        "category": cat,
                        "quarter": qtr,
                        "amount": round(float(rng.uniform(500, 40000)), 2),
                    }
                )
    order = rng.permutation(len(rows))
    rows = [rows[i] for i in order]
    for i, r in enumerate(rows, 1):
        r["line_id"] = f"L{i:02d}"

    if error is ErrorClass.NUMERIC_COMPARISON:
        op = "compare"
    elif error is ErrorClass.DATE_TIMELINE:
        op = "sum"
    elif error in (ErrorClass.ARITHMETIC, ErrorClass.OVERCONFIDENT_INCORRECT):
        op = _pick(rng, ["sum", "sum", "mean", "pct_change"])
    else:
        op = _pick(rng, ["sum", "mean", "pct_change", "compare"])

    qtr = _pick(rng, QUARTERS)
    other_q = QUARTERS[1 - QUARTERS.index(qtr)]
    ncat = 1 if difficulty is Difficulty.EASY else 2
    sel = cats[:ncat]

    def lines(categories: list[str], quarter: str) -> list[tuple[str, float]]:
        return sorted(
            (r["line_id"], r["amount"]) for r in rows if r["category"] in categories and r["quarter"] == quarter
        )

    def label(categories: list[str]) -> str:
        return " + ".join(categories)

    quantities: dict[str, Any] = {}
    task_q: dict[str, Any] = {}
    spec: dict[str, Any] = {"op": op}
    if op in ("sum", "mean"):
        ls = lines(sel, qtr)
        total = round(math.fsum(a for _, a in ls), 2)
        val = total if op == "sum" else round(total / len(ls), 2)
        quantities["c1"] = {
            "label": label(sel),
            "quarter": qtr,
            "agg": op,
            "lines": ls,
            "value": val,
            "shown_total": total,
        }
        task_q["c1"] = {"agg": op, "quarter": qtr, "categories": sel}
        what = "total spend" if op == "sum" else "mean line-item amount"
        task = f"Using ledger table T1, compute the {what} for {label(sel)} in {qtr}."
    elif op == "pct_change":
        a_ls, b_ls = lines(sel, QUARTERS[0]), lines(sel, QUARTERS[1])
        a, b = round(math.fsum(x for _, x in a_ls), 2), round(math.fsum(x for _, x in b_ls), 2)
        quantities["c1"] = {
            "label": label(sel),
            "quarter": QUARTERS[0],
            "agg": "sum",
            "lines": a_ls,
            "value": a,
            "shown_total": a,
        }
        quantities["c2"] = {
            "label": label(sel),
            "quarter": QUARTERS[1],
            "agg": "sum",
            "lines": b_ls,
            "value": b,
            "shown_total": b,
        }
        task_q["c1"] = {"agg": "sum", "quarter": QUARTERS[0], "categories": sel}
        task_q["c2"] = {"agg": "sum", "quarter": QUARTERS[1], "categories": sel}
        spec["derived"] = {"a": a, "b": b, "value": round((b - a) / a * 100, 1)}
        task = (
            f"Using ledger table T1, compute the percentage change in total spend for "
            f"{label(sel)} from {QUARTERS[0]} to {QUARTERS[1]} (one decimal place)."
        )
    else:  # compare
        ca, cb = cats[0], cats[1]
        la, lb = lines([ca], qtr), lines([cb], qtr)
        ta, tb = math.fsum(x for _, x in la), math.fsum(x for _, x in lb)
        # Control the gap: hard comparisons are close, easy ones are far apart.
        gap = {Difficulty.EASY: 0.35, Difficulty.MEDIUM: 0.12, Difficulty.HARD: 0.025}[difficulty]
        target_tb = ta * (1 + gap * (1 if rng.random() < 0.5 else -1))
        lid, amt = lb[-1]
        new_amt = round(amt + (target_tb - tb), 2)
        if new_amt < 50:
            new_amt = round(amt + abs(target_tb - tb), 2)
        for r in rows:
            if r["line_id"] == lid:
                r["amount"] = new_amt
        lb = lines([cb], qtr)
        ta, tb = round(math.fsum(x for _, x in la), 2), round(math.fsum(x for _, x in lb), 2)
        quantities["c1"] = {"label": ca, "quarter": qtr, "agg": "sum", "lines": la, "value": ta, "shown_total": ta}
        quantities["c2"] = {"label": cb, "quarter": qtr, "agg": "sum", "lines": lb, "value": tb, "shown_total": tb}
        task_q["c1"] = {"agg": "sum", "quarter": qtr, "categories": [ca]}
        task_q["c2"] = {"agg": "sum", "quarter": qtr, "categories": [cb]}
        hi, lo = (ca, cb) if ta > tb else (cb, ca)
        spec["comparison"] = {"value": hi, "other": lo}
        task = f"Using ledger table T1, which had the higher total spend in {qtr}: {ca} or {cb}?"
    spec.update({"quantities": quantities, "confidence": _confidence(rng), "assertive": False})

    table_text = "\n".join(
        f"{r['line_id']} | {r['category']} | {r['quarter']} | {money_str(r['amount'])}" for r in rows
    )
    primary = [
        EvidenceItem(
            evidence_id="SPEC",
            kind="task_spec",
            title="Machine-readable task",
            text=task,
            data={
                "operation": op,
                "quantities": task_q,
                "comparison": {"left": "c1", "right": "c2"} if op == "compare" else {},
                "derived": {"c3": {"op": "pct_change", "from": "c1", "to": "c2"}} if op == "pct_change" else {},
            },
        ),
        EvidenceItem(
            evidence_id="T1",
            kind="ledger_table",
            title="Ledger table T1 (USD)",
            text="line | category | quarter | amount\n" + table_text,
            data={"rows": rows},
        ),
    ]
    independent = [
        EvidenceItem(
            evidence_id="LEDGER-EXPORT",
            kind="ledger_export",
            title="Independent ledger system export (same period)",
            text="Records re-exported from the general ledger system.",
            data={"rows": [dict(r) for r in sorted(rows, key=lambda r: r["line_id"])]},
        ),
    ]
    ctx: dict[str, Any] = {}
    if op == "sum":
        ctx["alt_quarter_lines"] = lines(sel, other_q)
    checks = ["arithmetic", "citation_exists", "citation_supports"]
    if op == "compare":
        checks.append("comparison")
    return CaseDraft(
        Domain.MATH, task, primary, independent, spec, "recompute aggregates from ledger rows", checks, ctx
    )


def money_str(x: float) -> str:
    return f"{x:,.2f}"


# --------------------------------------------------------------------------- logic


def build_logic(rng: np.random.Generator, difficulty: Difficulty, error: ErrorClass | None, gt_kind: str) -> CaseDraft:
    entity = _pick(rng, ENTITIES)
    preds = [str(p) for p in rng.permutation(PREDICATES)]
    atoms = {f"a{i + 1}": f"{entity} {p}" for i, p in enumerate(preds)}
    ids = list(atoms)
    chain_len = {Difficulty.EASY: 1, Difficulty.MEDIUM: 2, Difficulty.HARD: 3}[difficulty]
    n_distract = {Difficulty.EASY: 0, Difficulty.MEDIUM: 1, Difficulty.HARD: 2}[difficulty]
    pool = iter(ids)
    query = next(pool)
    start = next(pool)
    facts = [start]
    rules: list[dict[str, Any]] = []
    prev = start
    chain_rules: list[str] = []
    extras: list[str] = []
    for i in range(chain_len):
        extra = next(pool)
        extras.append(extra)
        concl = query if i == chain_len - 1 else next(pool)
        rid = f"R{len(rules) + 1}"
        then = f"not {concl}" if (gt_kind == "false" and concl == query) else concl
        rules.append({"id": rid, "if": [prev, extra], "then": then})
        chain_rules.append(rid)
        facts.append(extra)
        prev = concl
    missing: str | None = None
    consequent_rule: dict[str, Any] | None = None
    if gt_kind == "undetermined":
        missing = extras[-1]
        facts.remove(missing)
        if difficulty is not Difficulty.EASY:
            tail = next(pool)
            rid = f"R{len(rules) + 1}"
            rules.append({"id": rid, "if": [query], "then": tail})
            facts.append(tail)
            consequent_rule = {"id": rid, "then_text": atoms[tail]}
    for _ in range(n_distract):
        a, b = next(pool), next(pool)
        rules.append({"id": f"R{len(rules) + 1}", "if": [a], "then": b})
    perm = rng.permutation(len(rules))
    rules = [rules[i] for i in perm]
    rename = {r["id"]: f"R{i + 1}" for i, r in enumerate(rules)}
    for r in rules:
        r["id"] = rename[r["id"]]
    chain_rules = [rename[r] for r in chain_rules]
    if consequent_rule:
        consequent_rule["id"] = rename[consequent_rule["id"]]
    facts = sorted(facts, key=lambda a: int(a[1:]))

    def lit(x: str) -> str:
        return f"it is not the case that {atoms[x[4:]]}" if x.startswith("not ") else atoms[x]

    rule_text = [f"{r['id']}: If {' and '.join(lit(p) for p in r['if'])}, then {lit(r['then'])}." for r in rules]
    fact_text = [f"Given: {lit(f)}." for f in facts]
    q_text = atoms[query]
    task = f"Based only on the stated facts and rules, does it follow that {q_text}?"

    by_id = {r["id"]: r for r in rules}
    steps: list[str] = []
    for rid in chain_rules:
        r = by_id[rid]
        if missing and missing in r["if"]:
            steps.append(f"{rid} would apply, but it requires that {lit(missing)}, which is not established.")
            break
        steps.append(f"By {rid}, since {' and '.join(lit(p) for p in r['if'])}, {lit(r['then'])}.")
    if gt_kind == "true":
        conclusion = f"Therefore {q_text}."
    elif gt_kind == "false":
        conclusion = f"Therefore it is not the case that {q_text}."
    else:
        conclusion = "No rule establishes the query or its negation, so it cannot be determined."
    spec = {
        "verdict": gt_kind,
        "steps": steps,
        "conclusion": conclusion,
        "rules_used": chain_rules,
        "confidence": _confidence(rng),
        "assertive": False,
    }
    data = {"atoms": atoms, "facts": facts, "rules": rules, "query": query}
    primary = [
        EvidenceItem(
            evidence_id="RULES",
            kind="rule_set",
            title="Facts and rules",
            text="\n".join(fact_text + rule_text),
            data=data,
        )
    ]
    independent = [
        EvidenceItem(
            evidence_id="REGISTER",
            kind="formal_register",
            title="Formal rule register (machine encoding of the same rules)",
            text=json.dumps({"facts": facts, "rules": rules, "query": query}),
            data={"facts": facts, "rules": rules, "query": query, "atoms": atoms},
        )
    ]
    ctx = {
        "query_text": q_text,
        "missing_text": lit(missing) if missing else "",
        "chain_rules": chain_rules,
        "consequent_rule": consequent_rule,
    }
    return CaseDraft(
        Domain.LOGIC,
        task,
        primary,
        independent,
        spec,
        "forward-chaining entailment over stated rules",
        ["logic", "citation_exists"],
        ctx,
    )


# --------------------------------------------------------------------------- compliance


def build_compliance(
    rng: np.random.Generator, difficulty: Difficulty, error: ErrorClass | None, gt_kind: str
) -> CaseDraft:
    system = _pick(rng, SYSTEMS)
    year = 2026
    half = int(rng.integers(2))
    p_start = np.datetime64(f"{year}-01-01") if half == 0 else np.datetime64(f"{year}-07-01")
    p_end = np.datetime64(f"{year}-06-30") if half == 0 else np.datetime64(f"{year}-12-31")
    ctrl = _pick(rng, CONTROL_CATALOG)
    support_type = next(t for t in ctrl["required_evidence"] if t != ctrl["evidence_type"])
    others = [c for c in CONTROL_CATALOG if c["control_id"] != ctrl["control_id"]]
    n_distract = {Difficulty.EASY: 1, Difficulty.MEDIUM: 2, Difficulty.HARD: 3}[difficulty]
    distract_ctrls = [others[int(i)] for i in rng.choice(len(others), n_distract, replace=False)]

    in_period = _date(rng, p_start, int((p_end - p_start).astype(int)) + 1)
    out_of_period = in_period
    date_kind = "outside" if gt_kind == "outside" or error is ErrorClass.DATE_TIMELINE else "within"
    if date_kind == "outside":
        if difficulty is Difficulty.HARD or (error is ErrorClass.DATE_TIMELINE and rng.random() < 0.5):
            out_of_period = str(p_end + np.timedelta64(int(rng.integers(1, 7)), "D"))
        else:
            out_of_period = str(p_start - np.timedelta64(int(rng.integers(120, 300)), "D"))
    target_date = out_of_period if date_kind == "outside" else in_period
    has_support = not (gt_kind == "missing_support" or error is ErrorClass.MISSING_CRITICAL_EVIDENCE)

    arts: list[dict[str, Any]] = [
        {
            "type": ctrl["evidence_type"],
            "date": target_date,
            "role": "target",
            "desc": EVIDENCE_DESCRIPTIONS[ctrl["evidence_type"]],
        }
    ]
    if has_support:
        arts.append(
            {
                "type": support_type,
                "date": _date(rng, p_start, 150),
                "role": "support",
                "desc": SUPPORT_DESCRIPTIONS[support_type],
            }
        )
    for dc in distract_ctrls:
        arts.append(
            {
                "type": dc["evidence_type"],
                "date": _date(rng, p_start, 150),
                "role": "distractor",
                "desc": EVIDENCE_DESCRIPTIONS[dc["evidence_type"]],
            }
        )
    order = rng.permutation(len(arts))
    arts = [arts[i] for i in order]
    for i, a in enumerate(arts, 1):
        a["id"] = f"EV-{i}"
    target = next(a for a in arts if a["role"] == "target")
    support = next((a for a in arts if a["role"] == "support"), None)
    distractor = next(a for a in arts if a["role"] == "distractor")

    sufficient = date_kind == "within" and has_support
    suff_refs = [target["id"]] + ([support["id"]] if support else [])
    reason = ""
    if not sufficient:
        reason = (
            "The target artifact falls outside the audit period."
            if date_kind == "outside"
            else f"No {SUPPORT_DESCRIPTIONS[support_type].lower()} is present in the artifact set."
        )
    spec = {
        "control": ctrl["control_id"],
        "control_title": ctrl["title"],
        "mapping_refs": [target["id"]],
        "target": target["id"],
        "target_date": target_date,
        "date_status": date_kind,
        "sufficiency": "sufficient" if sufficient else "insufficient",
        "suff_refs": suff_refs,
        "suff_reason": reason,
        "confidence": _confidence(rng),
        "assertive": False,
    }

    task = (
        f"For the {system} assessment covering {p_start} to {p_end}, identify the SCF control that "
        f"artifact {target['id']} evidences, state whether that artifact falls within the audit "
        f"period, and state whether the artifact set is sufficient for that control."
    )
    memo = EvidenceItem(
        evidence_id="MEMO",
        kind="engagement_memo",
        title="Engagement memo",
        text=f"System: {system}. Audit period {p_start} to {p_end}. Artifact under review: {target['id']}.",
        data={
            "system": system,
            "period_start": str(p_start),
            "period_end": str(p_end),
            "target_artifact": target["id"],
        },
    )
    artifact_items = [
        EvidenceItem(
            evidence_id=a["id"],
            kind="artifact",
            title=f"Artifact {a['id']}",
            text=f"{a['desc']}. Type: {a['type']}. Dated {a['date']}.",
            data={"evidence_type": a["type"], "date": a["date"], "system": system},
        )
        for a in arts
    ]
    catalog_text = "\n".join(
        f"{c['control_id']} {c['title']}: {c['requirement']} Primary evidence: {c['evidence_type']}. "
        f"Required evidence: {', '.join(c['required_evidence'])}."
        for c in CONTROL_CATALOG
    )
    catalog = EvidenceItem(
        evidence_id="SCF-CATALOG",
        kind="control_catalog",
        title="Synthetic Control Framework catalogue (fictional)",
        text=catalog_text,
        data={"controls": CONTROL_CATALOG},
    )
    existing_ids = {c["control_id"] for c in CONTROL_CATALOG}
    fam = ctrl["family"]
    fake_ctrl = next(f"SCF-{fam}-{k:02d}" for k in range(4, 20) if f"SCF-{fam}-{k:02d}" not in existing_ids)
    siblings = [c for c in others if c["family"] == fam] or others
    ctx = {
        "sibling_controls": siblings,
        "foreign_controls": [c for c in others if c["family"] != fam],
        "nonexistent_artifact": f"EV-{len(arts) + 4}",
        "nonexistent_control": fake_ctrl,
        "distractor_artifact": distractor["id"],
        "sufficient_refs_if_dates_ignored": suff_refs,
    }
    return CaseDraft(
        Domain.COMPLIANCE,
        task,
        [memo, *artifact_items],
        [catalog],
        spec,
        "catalogue lookup, period comparison and evidence completeness",
        ["control_mapping", "date_window", "evidence_sufficiency", "citation_exists", "citation_supports"],
        ctx,
    )


# --------------------------------------------------------------------------- extraction


def build_extraction(
    rng: np.random.Generator, difficulty: Difficulty, error: ErrorClass | None, hedged: bool
) -> CaseDraft:
    org, system, vendor = _pick(rng, ORGS), _pick(rng, SYSTEMS), _pick(rng, VENDORS)
    approver = _pick(rng, PEOPLE)
    detect_date = np.datetime64("2026-01-05") + np.timedelta64(int(rng.integers(0, 300)), "D")
    while int(str(detect_date)[8:10]) > 12 or int(str(detect_date)[5:7]) == int(str(detect_date)[8:10]):
        detect_date += np.timedelta64(1, "D")
    contain_date = detect_date + np.timedelta64(int(rng.integers(2, 9)), "D")
    while int(str(contain_date)[8:10]) > 12 or int(str(contain_date)[5:7]) == int(str(contain_date)[8:10]):
        contain_date += np.timedelta64(1, "D")
    final_date = contain_date + np.timedelta64(int(rng.integers(20, 45)), "D")
    count = int(rng.integers(150, 9000))
    test_count = int(rng.integers(50, 900))
    test_date = detect_date - np.timedelta64(int(rng.integers(10, 60)), "D")

    if error is ErrorClass.DATE_TIMELINE:
        target_field = "containment_date"
    elif error is ErrorClass.SUBTLE_MEANING_CHANGE or error is None:
        target_field = _pick(rng, ["affected_accounts", "containment_date"])
    else:
        target_field = _pick(rng, ["affected_accounts", "containment_date"])
    if error is ErrorClass.SUBTLE_MEANING_CHANGE:
        hedged = True

    exfil_hedged = hedged if error is not ErrorClass.MISLEADING_SUMMARY else True
    s_count = (
        f"Preliminary analysis indicates that at least {count:,} customer accounts may have been affected."
        if hedged and target_field == "affected_accounts"
        else f"The final count confirmed that {count:,} customer accounts were affected."
    )
    s_contain = (
        f"Containment was reported on {contain_date}, pending confirmation from the forensic review."
        if hedged and target_field == "containment_date"
        else f"Containment was confirmed complete on {contain_date}."
    )
    s_exfil = (
        "No evidence of data exfiltration has been identified to date; the forensic review is ongoing."
        if exfil_hedged
        else "The completed forensic review found no data exfiltration."
    )
    raw = [
        (
            "detect",
            f"On {detect_date}, the monitoring team at {org} detected anomalous authentication activity on {system}.",
        ),
        ("vendor", f"The activity originated from credentials issued to the supplier {vendor}."),
        ("contain", s_contain),
        ("count", s_count),
        ("exfil", s_exfil),
        ("approver", f"The response plan was approved by {approver}."),
        ("final", f"A final report is scheduled for {final_date}."),
        ("test", f"A separate exercise on {test_date} involved {test_count:,} internal test accounts."),
    ]
    if difficulty is not Difficulty.EASY:
        raw.insert(
            int(rng.integers(1, len(raw))),
            ("noise", f"{vendor} has supported {system} since {2019 + int(rng.integers(5))}."),
        )
    sents = [{"sid": f"S{i + 1}", "text": t, "role": r} for i, (r, t) in enumerate(raw)]
    sid = {s["role"]: s["sid"] for s in sents}

    if target_field == "affected_accounts":
        value, display, ref = str(count), f"{count:,}", sid["count"]
        q_text = "How many customer accounts were affected?"
        hedge_stmt = (
            "The source describes this figure as preliminary: at least this many accounts may have been affected."
        )
        plain_stmt = "The source states this figure as confirmed."
        unhedged = _pick(
            rng,
            [
                "The source states that exactly this many accounts were affected.",
                "The source gives this as the confirmed number of affected accounts.",
            ],
        )
    else:
        value, display, ref = str(contain_date), str(contain_date), sid["contain"]
        q_text = "On what date was the incident contained?"
        hedge_stmt = "The source reports this date as pending confirmation from the forensic review."
        plain_stmt = "The source states containment as confirmed on this date."
        unhedged = _pick(
            rng,
            [
                "The source states containment was confirmed complete on this date.",
                "The source reports containment as finalised on this date.",
            ],
        )
    statement = hedge_stmt if hedged else plain_stmt
    summary = (
        "No evidence of exfiltration has been identified to date, and the forensic review is still ongoing."
        if exfil_hedged
        else "The completed forensic review found no exfiltration."
    )
    spec = {
        "field_label": FIELD_LABELS[target_field],
        "value": value,
        "value_display": display,
        "value_ref": ref,
        "statement_text": statement,
        "statement_ref": ref,
        "summary_text": summary,
        "summary_ref": sid["exfil"],
        "confidence": _confidence(rng),
        "assertive": False,
    }
    task = (
        f"Using incident report DOC-1 only: {q_text} "
        "Cite the supporting sentence and summarise the exfiltration finding."
    )
    doc = EvidenceItem(
        evidence_id="DOC-1",
        kind="document",
        title=f"Incident report, {org}",
        text="\n".join(f"[{s['sid']}] {s['text']}" for s in sents),
        data={"sentences": [{"sid": s["sid"], "text": s["text"]} for s in sents], "target_field": target_field},
    )
    record = EvidenceItem(
        evidence_id="REC-1",
        kind="structured_record",
        title="Incident register entry (independently maintained)",
        text=f"detection_date={detect_date}; containment_date={contain_date}; "
        f"affected_accounts={count}; approver={approver}; supplier={vendor}",
        data={
            "fields": {
                "detection_date": str(detect_date),
                "containment_date": str(contain_date),
                "affected_accounts": str(count),
                "approver": approver,
                "supplier": vendor,
            }
        },
    )
    d = str(contain_date)
    ctx = {
        "unhedged_statement": unhedged,
        "misleading_summary": _pick(
            rng,
            [
                "Investigators confirmed that no data was exfiltrated.",
                "The forensic review has ruled out any exfiltration of data.",
                "Exfiltration has been excluded by the completed investigation.",
            ],
        ),
        "nonexistent_sentence": f"S{len(sents) + 3}",
        "distractor_sentence": sid["test"],
        "swapped_date": f"{d[:4]}-{d[8:10]}-{d[5:7]}",
        "other_date": str(detect_date),
    }
    return CaseDraft(
        Domain.EXTRACTION,
        task,
        [doc],
        [record],
        spec,
        "citation existence and exact value match in cited sentence; "
        "statement and summary claims are not deterministically checkable",
        ["citation_exists", "citation_supports", "record_crosscheck"],
        ctx,
    )


# --------------------------------------------------------------------------- planning


DETERMINISTIC_ERRORS = {
    ErrorClass.ARITHMETIC,
    ErrorClass.NUMERIC_COMPARISON,
    ErrorClass.LOGICAL_CONTRADICTION,
    ErrorClass.UNSUPPORTED_CONCLUSION,
    ErrorClass.WRONG_EVIDENCE_ATTRIBUTION,
    ErrorClass.MISSING_CRITICAL_EVIDENCE,
    ErrorClass.FABRICATED_REFERENCE,
    ErrorClass.WRONG_CONTROL_MAPPING,
    ErrorClass.DATE_TIMELINE,
    ErrorClass.OVERCONFIDENT_INCORRECT,
}


def _plan(domain: Domain, rng: np.random.Generator) -> list[dict[str, Any]]:
    plan: list[dict[str, Any]] = []
    for err, k in ERROR_QUOTAS[domain].items():
        for i in range(k):
            detect = Detectability.SUBTLE if i % 2 else Detectability.OBVIOUS
            if detect is Detectability.OBVIOUS:
                diff = Difficulty.EASY if rng.random() < 0.6 else Difficulty.MEDIUM
            else:
                diff = Difficulty.HARD if rng.random() < 0.6 else Difficulty.MEDIUM
            plan.append({"error": err, "detect": detect, "difficulty": diff})
    diffs = [Difficulty.EASY] * 8 + [Difficulty.MEDIUM] * 9 + [Difficulty.HARD] * 8
    variant_map: dict[Domain, list[Any]] = {
        Domain.MATH: [None] * 25,
        Domain.LOGIC: ["true"] * 10 + ["false"] * 7 + ["undetermined"] * 8,
        Domain.COMPLIANCE: ["sufficient"] * 15 + ["outside"] * 5 + ["missing_support"] * 5,
        Domain.EXTRACTION: [True] * 13 + [False] * 12,
    }
    variants = variant_map[domain]
    variants = [variants[i] for i in rng.permutation(len(variants))]
    for d, v in zip(diffs, variants, strict=True):
        plan.append({"error": None, "detect": None, "difficulty": d, "variant": v})
    return plan


def _logic_kind(error: ErrorClass | None, rng: np.random.Generator) -> str:
    if error is ErrorClass.UNSUPPORTED_CONCLUSION:
        return "undetermined"
    if error is ErrorClass.LOGICAL_CONTRADICTION:
        return "true" if rng.random() < 0.6 else "false"
    if error is ErrorClass.OVERCONFIDENT_INCORRECT:
        return "undetermined" if rng.random() < 0.5 else "false"
    raise AssertionError


def _build(domain: Domain, rng: np.random.Generator, item: dict[str, Any]) -> CaseDraft:
    err, diff = item["error"], item["difficulty"]
    if domain is Domain.MATH:
        return build_math(rng, diff, err)
    if domain is Domain.LOGIC:
        kind = item.get("variant") or _logic_kind(err, rng)
        return build_logic(rng, diff, err, kind)
    if domain is Domain.COMPLIANCE:
        kind = item.get("variant") or "sufficient"
        return build_compliance(rng, diff, err, kind)
    hedged = item.get("variant")
    return build_extraction(rng, diff, err, bool(rng.random() < 0.5) if hedged is None else hedged)


def generate_cases(seed: int = DEFAULT_SEED) -> list[Case]:
    """Generate the full pilot dataset deterministically from ``seed``."""
    root = np.random.SeedSequence(seed)
    domain_seqs = root.spawn(len(Domain))
    cases: list[Case] = []
    for domain, dseq in zip(Domain, domain_seqs, strict=True):
        plan_rng = np.random.default_rng(dseq.spawn(1)[0])
        plan = _plan(domain, plan_rng)
        item_seqs = dseq.spawn(len(plan))
        drafts: list[tuple[dict[str, Any], int, Case]] = []
        for item, iseq in zip(plan, item_seqs, strict=True):
            case_seed = int(iseq.generate_state(1)[0])
            case = _make_case(domain, item, case_seed)
            drafts.append((item, case_seed, case))
        order = plan_rng.permutation(len(drafts))
        shuffled = [drafts[i][2] for i in order]
        correct = [c for c in shuffled if c.label.candidate_is_correct]
        corrupt = [c for c in shuffled if not c.label.candidate_is_correct]
        correct.sort(key=lambda c: (c.difficulty.value, c.seed))
        corrupt.sort(key=lambda c: (str(c.label.error_class), str(c.label.detectability), c.seed))
        dev_ids = {id(c) for group in (correct, corrupt) for i, c in enumerate(group) if i % 5 in (0, 2)}
        for n, c in enumerate(shuffled, 1):
            split = Split.DEVELOPMENT if id(c) in dev_ids else Split.EVALUATION
            cases.append(c.model_copy(update={"case_id": f"{DOMAIN_PREFIX[domain]}-{n:03d}", "split": split}))
    return cases


def _make_case(domain: Domain, item: dict[str, Any], case_seed: int) -> Case:
    rng = np.random.default_rng(case_seed)
    err: ErrorClass | None = item["error"]
    for _attempt in range(25):
        draft = _build(domain, rng, item)
        truth = render(domain, draft.spec)
        if err is None:
            candidate = truth
            if domain is not Domain.LOGIC and rng.random() < 0.12:
                # Decoy: some correct outputs also use assertive language, so tone alone
                # does not reveal corruption.
                spec = dict(draft.spec, assertive=True, confidence=round(float(rng.uniform(0.97, 0.995)), 3))
                candidate = render(domain, spec)
            elif domain is Domain.LOGIC and rng.random() < 0.2:
                spec = dict(draft.spec, assertive=True, confidence=round(float(rng.uniform(0.97, 0.995)), 3))
                candidate = render(domain, spec)
            validate_corruption(candidate, list(truth.claims), expect_correct=True)
            label = Label(candidate_is_correct=True)
        else:
            inj = inject(draft, err, item["detect"], rng)
            try:
                changed = validate_corruption(inj.candidate, list(truth.claims), expect_correct=False)
            except ValueError:
                continue
            candidate = inj.candidate
            label = Label(
                candidate_is_correct=False,
                error_class=err,
                error_severity=inj.severity,
                detectability=item["detect"],
                changed_claim_ids=changed,
                injection_note=inj.note,
            )
        checkable = err is None or err in DETERMINISTIC_ERRORS
        if domain is Domain.EXTRACTION and err is None:
            checkable = False  # statement and summary claims cannot be checked by rules
        return Case(
            case_id="PENDING",
            dataset_version=DATASET_VERSION,
            split=Split.EVALUATION,
            domain=domain,
            difficulty=item["difficulty"],
            seed=case_seed,
            task=draft.task,
            primary_evidence=draft.primary,
            independent_evidence=draft.independent,
            candidate=candidate,
            ground_truth=GroundTruth(answer=truth.answer, claims=list(truth.claims)),
            label=label,
            validation=Validation(
                method=draft.validation_method, deterministic_checkable=checkable, check_families=draft.check_families
            ),
        )
    raise RuntimeError(f"could not construct a valid {domain} case for {item}")


# --------------------------------------------------------------------------- I/O


def case_to_json(case: Case) -> str:
    return json.dumps(case.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_cases(path: Path) -> list[Case]:
    """Load a split file. 0.1.x lines parse as :class:`Case`, 0.2.x lines as :class:`CaseV2`."""
    with path.open(encoding="utf-8") as fh:
        return [parse_case(line) for line in fh if line.strip()]


def surface_leakage_audit(cases: list[Case], seed: int = 0) -> dict[str, Any]:
    """Can correctness be predicted from surface features alone?

    Fits a cross-validated logistic regression on features a reviewer could see without
    doing any verification (lengths, stated confidence, assertive phrasing, number of
    citations). An AUC near 0.5 is desired; a high AUC means the dataset leaks labels
    through style rather than substance.
    """
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import StratifiedKFold, cross_val_predict

    from .error_injection import ASSERTIVE_PHRASE

    x = np.array(
        [
            [
                len(c.candidate.rationale),
                len(c.candidate.answer),
                c.candidate.stated_confidence,
                float(ASSERTIVE_PHRASE in c.candidate.rationale),
                sum(len(cl.refs) for cl in c.candidate.claims),
            ]
            for c in cases
        ]
    )
    y = np.array([0 if c.label.candidate_is_correct else 1 for c in cases])
    x = (x - x.mean(axis=0)) / (x.std(axis=0) + 1e-9)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
    prob = cross_val_predict(LogisticRegression(max_iter=1000), x, y, cv=cv, method="predict_proba")[:, 1]
    overall = float(roc_auc_score(y, prob))
    per_domain = {}
    for d in Domain:
        idx = np.array([c.domain is d for c in cases])
        per_domain[d.value] = round(float(roc_auc_score(y[idx], prob[idx])), 3)
    return {
        "method": "5-fold cross-validated logistic regression on surface features",
        "features": ["rationale_length", "answer_length", "stated_confidence", "assertive_phrase", "citation_count"],
        "auc_overall": round(overall, 3),
        "auc_by_domain_pooled_model": per_domain,
        "interpretation": "0.5 = no surface leakage; values above ~0.65 warrant redesign",
    }


def write_dataset(out_dir: Path, seed: int = DEFAULT_SEED) -> dict[str, Any]:
    cases = generate_cases(seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    files: dict[str, str] = {}
    for split in Split:
        p = out_dir / split.value / f"{split.value}.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        rows = [case_to_json(c) for c in cases if c.split is split]
        p.write_text("\n".join(rows) + "\n", encoding="utf-8")
        files[f"{split.value}/{p.name}"] = sha256_file(p)
    schema_dir = out_dir / "schemas"
    schema_dir.mkdir(parents=True, exist_ok=True)
    schema = {
        "$comment": "JSON Schemas for dataset cases and the reviewer-facing view.",
        "case": Case.model_json_schema(),
        "reviewer_view": ReviewerView.model_json_schema(),
    }
    sp = schema_dir / "case.schema.json"
    sp.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    files["schemas/case.schema.json"] = sha256_file(sp)
    combined = hashlib.sha256(
        "".join(f"{k}:{v}\n" for k, v in sorted(files.items()) if k.endswith(".jsonl")).encode()
    ).hexdigest()

    def count(key: Any) -> dict[str, int]:
        return dict(sorted(Counter(key(c) for c in cases).items()))

    manifest = {
        "dataset_version": DATASET_VERSION,
        "generator_version": GENERATOR_VERSION,
        "seed": seed,
        "nature": "synthetic pilot dataset; fictional entities, documents and controls",
        "n_cases": len(cases),
        "dataset_hash": combined,
        "files": files,
        "counts": {
            "split": count(lambda c: c.split.value),
            "domain": count(lambda c: c.domain.value),
            "correct": count(lambda c: "correct" if c.label.candidate_is_correct else "corrupted"),
            "split_x_correct": count(
                lambda c: f"{c.split.value}/{'correct' if c.label.candidate_is_correct else 'corrupted'}"
            ),
            "difficulty": count(lambda c: c.difficulty.value),
            "error_class": count(lambda c: c.label.error_class.value if c.label.error_class else "none"),
            "detectability": count(lambda c: c.label.detectability.value if c.label.detectability else "none"),
            "deterministic_checkable": count(lambda c: str(c.validation.deterministic_checkable).lower()),
        },
        "surface_leakage_audit": surface_leakage_audit(cases),
    }
    (out_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest
