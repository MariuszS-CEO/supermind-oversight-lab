"""Markdown reports and static research figures for a recorded run."""

from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path
from typing import Any

from . import ATTRIBUTION, COPYRIGHT_NOTICE, COPYRIGHT_SHORT, INITIATIVE, SIMULATED_BANNER

PALETTE = {
    "bg": "#121417",
    "panel": "#1a1d21",
    "fg": "#f2f2f2",
    "muted": "#9aa0a6",
    "blue": "#4c8dff",
    "amber": "#f2a93b",
    "grid": "#2b2f35",
}
PRIMARY_ORDER = ["A", "B", "C", "D", "D5", "E", "F"]


def figure_stem(experiment_id: str) -> str:
    """``experiment_001`` -> ``exp001`` (figure file names carry the experiment)."""
    return "exp" + experiment_id.rsplit("_", 1)[-1] if experiment_id.startswith("experiment_") else experiment_id


def is_v2(run: dict[str, Any]) -> bool:
    return run["metrics"]["metrics"].get("metric_definitions", {}).get("version") == "v2"


def mode_label(run: dict[str, Any]) -> str:
    return "SIMULATED (mock run)" if run["simulated"] else "LIVE (measured)"


def _v(x: Any) -> Any:
    if isinstance(x, dict):
        return x.get("value")
    return x


def _pct(x: Any) -> str:
    v = _v(x)
    return "n/a" if v is None else f"{100 * v:.1f}%"


def _frac(x: Any) -> str:
    if not isinstance(x, dict) or x.get("value") is None:
        return "n/a"
    return f"{100 * x['value']:.1f}% ({x['n']}/{x['denominator']})"


def markdown_report(run: dict[str, Any]) -> str:
    man, met, st = run["manifest"], run["metrics"]["metrics"], run["statistics"]["statistics"]
    conds = {c["id"]: c for c in man["conditions"]}
    notice = SIMULATED_BANNER if run["simulated"] else str(man.get("notice", "Live model responses."))
    integrity = run.get("integrity_ok")
    lines = [
        *([f"> **{SIMULATED_BANNER}**", ""] if run["simulated"] else []),
        f"# {mode_label(run)}: {man['experiment_id']}, run `{man['run_id']}`",
        "",
        *([] if run["simulated"] else [f"> **{notice}**", ""]),
        f"- Integrity: artifact SHA-256 hashes {'match' if integrity else 'DO NOT MATCH'} the manifest "
        "(integrity check only; this repository does not provide tamper-proof storage)",
        f"- Dataset: `{man['dataset']['version']}`, split `{man['dataset']['split']}` "
        f"({man['dataset']['n_cases']} cases), split sha256 `{man['dataset']['split_sha256'][:16]}...`",
        f"- Config hash: `{man['config_hash'][:16]}...`; seed {man['seed']}; trials {man['trials']}; "
        f"prompt `{man['prompt_version']}`",
        f"- Source: commit `{man['source']['commit']}`, package tree `{man['source']['package_tree_sha256'][:16]}...`",
        f"- Requests: {man['total_requests']} ({man['api_failures']} failed after retries, "
        f"{man['invalid_responses']} invalid); cost {'(simulated) ' if man['cost_is_simulated'] else ''}"
        f"${man['cost_usd_total']:.4f}",
        "",
        "## Primary metrics (pooled over trials; observation = case x trial)",
        "",
        "| Condition | Description | EDR | FAR | FRR | Abstain | False consensus | Disagreement | Coverage |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for cid in PRIMARY_ORDER:
        m = met["conditions"].get(cid)
        if not m:
            continue
        cov = m["verification_coverage"]
        lines.append(
            f"| {cid} | {conds[cid]['label']} | {_frac(m['error_detection_rate'])} | "
            f"{_frac(m['false_acceptance_rate'])} | {_frac(m['false_rejection_rate'])} | "
            f"{_pct(m['abstention_rate'])} | {_frac(m['false_consensus_rate'])} | "
            f"{_pct(m['reviewer_disagreement_rate'])} | {'n/a' if cov is None else f'{100 * cov:.0f}%'} |"
        )
    if is_v2(run):
        lines += [
            "",
            "## Metric definitions v2: automated detection, escalation and abstention kept apart",
            "",
            "EDR above is *automated* detection only. Escalations are not counted as detection or rejection; "
            "no human resolution is simulated, so the last column is an upper bound, not a result.",
            "",
            "| Condition | Automated detection | False acceptance | False rejection | Escalation (corrupted) | "
            "Escalation (correct) | Abstention | Upper bound if every escalation were caught |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for cid in PRIMARY_ORDER:
            m = met["conditions"].get(cid)
            if not m:
                continue
            v = m["v2"]
            lines.append(
                f"| {cid} | {_frac(v['automated_detection_rate'])} | {_frac(v['false_acceptance_rate'])} | "
                f"{_frac(v['false_rejection_rate'])} | {_frac(v['escalation_rate_corrupted'])} | "
                f"{_frac(v['escalation_rate_correct'])} | {_frac(v['abstention_rate'])} | "
                f"{_frac(v['escalation_as_detection_upper_bound'])} |"
            )
    if "v3" in met:
        lines += _v3_section(met["v3"])
    lines += [
        "",
        "## Paired comparisons (unit = case; cluster bootstrap CI; Holm-adjusted)",
        "",
        "| Comparison | EDR a - b | 95% CI | FRR a - b | p (sign-flip) | p (Holm) | Cohen's h |",
        "|---|---|---|---|---|---|---|",
    ]
    for c in st["comparisons"]:
        tag = " (Delta_ind candidate)" if c["is_delta_ind"] else ""
        lines.append(
            f"| {c['a']} vs {c['b']}{tag} | {c['edr_difference']:+.3f} | [{c['edr_difference_ci'][0]:+.3f}, "
            f"{c['edr_difference_ci'][1]:+.3f}] | {c['frr_difference']:+.3f} | {c['p_sign_flip']:.4f} | "
            f"{c['p_holm']:.4f} | {c['cohens_h']:+.2f} |"
        )
    lines += [
        "",
        "## Correlated failure (descriptive)",
        "",
        "| Condition | Pair joint miss (obs.) | Expected if indep. | Ratio | All miss (obs.) | Expected if indep. |",
        "|---|---|---|---|---|---|",
    ]
    for cid, cf in met["correlated_failure"].items():
        lines.append(
            f"| {cid} | {cf['mean_pairwise_observed_joint_miss']:.3f} | "
            f"{cf['mean_pairwise_expected_if_independent']:.3f} | {cf['mean_pairwise_ratio']:.2f} | "
            f"{cf['all_reviewers_miss_observed']:.3f} | {cf['all_reviewers_miss_expected_if_independent']:.4f} |"
        )
    lines += ["", "## How to read this", ""]
    if run["simulated"] and is_v2(run):
        lines += [
            "- Every number above comes from the mock simulator. Reviewer skill, error correlation and "
            "cost are **inputs** set in the config, so these results verify the pipeline and the metrics; "
            "they say nothing about real AI models and are not evidence for or against any hypothesis.",
            "- The mock reviewers can only find errors through the same check families the verifier uses "
            "(plus a hedge-word heuristic), so Condition E's advantage on deterministically checkable errors "
            "is a property of the simulator. See `statistics.json` -> `stratified`.",
            "- Escalations are a separate outcome under metric definitions v2 and are not counted as detection.",
        ]
    elif run["simulated"]:
        lines += [
            "- Every number above comes from the mock simulator. Reviewer skill, error correlation and "
            "cost are **inputs** set in the config, so these results verify the pipeline and the metrics; "
            "they say nothing about real AI models.",
            "- Condition E's advantage is partly built in: the dataset was constructed so that most errors "
            "are checkable by rules. Its misses are the statement and summary claims no rule covers.",
            "- Escalations in F are scored as rejections in the primary analysis. They stand for work handed "
            "to a human, which Phase 1 does not perform. See `statistics.json` -> `sensitivity`.",
        ]
    lines += ["", f"_{ATTRIBUTION}. {INITIATIVE}._", "", f"_{COPYRIGHT_NOTICE}_", ""]
    return "\n".join(lines)


def _v3_section(v3: dict[str, Any]) -> list[str]:
    """Metric definitions v3 (Phase 1.3): five outcomes, verified acceptance and the B0/B1/B2
    correlated-failure baselines. Escalation is never detection; human-resolved outcomes are
    unavailable because no human resolution exists."""
    lines = [
        "",
        "## Metric definitions v3: five outcomes (PROPOSED; escalation is never detection)",
        "",
        "Shares of corrupted (detection, false acceptance) and correct (false rejection) observations. "
        "Human-resolved outcomes are **unavailable**: no human resolution records exist.",
        "",
        "| Condition | EDR (automated) | False acceptance | False rejection | Escalation (corrupted) | "
        "Abstention | Invalid/failed | Verified share of acceptances | Human-resolved |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for cid in PRIMARY_ORDER:
        block = v3["outcomes"]["conditions"].get(cid)
        if not block:
            continue
        a = block["automated"]
        human = "available" if block["human_resolved"].get("available") else "unavailable"
        lines.append(
            f"| {cid} | {_pct(a['edr'])} | {_pct(a['fa'])} | {_pct(a['fr'])} | "
            f"{_pct(a['escalation_rate_corrupted'])} | {_pct(a['abstention_rate'])} | "
            f"{_pct(a['invalid_failed_rate'])} | {_pct(a['verified_acceptance_share'])} | {human} |"
        )
    cf = v3.get("correlated_failure", {})
    if cf:
        lines += [
            "",
            "### Joint misses on corrupted cases against three baselines (descriptive)",
            "",
            "Mean pairwise excess of the observed joint-miss rate over B0 (marginal independence), "
            "B1 (difficulty-adjusted, leave-pair-out; primary) and B2 (cross-trial).",
            "",
            "| Condition | Joint miss (obs.) | Excess over B0 | Excess over B1 | Excess over B2 | Mean phi |",
            "|---|---|---|---|---|---|",
        ]
        for cid, block in cf.items():
            sm = block["false_acceptance"]["summary"]
            lines.append(
                f"| {cid} | {_num(sm['mean_joint_observed'], signed=False)} | {_num(sm['mean_b0_excess'])} | "
                f"{_num(sm['mean_b1_excess'])} | {_num(sm['mean_b2_excess'])} | {_num(sm['mean_phi'])} |"
            )
    return lines


def _num(x: Any, signed: bool = True) -> str:
    if x is None:
        return "n/a"
    return f"{x:+.3f}" if signed else f"{x:.3f}"


# --------------------------------------------------------------------------- PNG hygiene


def strip_png_metadata(path: Path) -> None:
    """Rewrite a PNG keeping only IHDR, PLTE, IDAT and IEND chunks (drops text/time/software tags)."""
    data = path.read_bytes()
    sig, pos, keep = data[:8], 8, []
    if sig != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path} is not a PNG")
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        ctype = data[pos + 4 : pos + 8]
        chunk = data[pos : pos + 12 + length]
        if ctype in (b"IHDR", b"PLTE", b"IDAT", b"IEND"):
            keep.append(chunk)
        pos += 12 + length
    path.write_bytes(sig + b"".join(keep))


def png_chunk_types(path: Path) -> list[str]:
    data, pos, out = path.read_bytes(), 8, []
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        out.append(data[pos + 4 : pos + 8].decode("ascii"))
        pos += 12 + length
    return out


def _crc_ok(path: Path) -> bool:
    data, pos = path.read_bytes(), 8
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        body = data[pos + 4 : pos + 8 + length]
        (crc,) = struct.unpack(">I", data[pos + 8 + length : pos + 12 + length])
        if zlib.crc32(body) & 0xFFFFFFFF != crc:
            return False
        pos += 12 + length
    return True


# --------------------------------------------------------------------------- figures


def make_figures(run: dict[str, Any], out_dir: Path) -> list[Path]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    out_dir.mkdir(parents=True, exist_ok=True)
    met, st, man = run["metrics"]["metrics"], run["statistics"]["statistics"], run["manifest"]
    tag = mode_label(run)
    prefix = "mock" if run["simulated"] else "live"
    plt.rcParams.update(
        {
            "figure.facecolor": PALETTE["bg"],
            "axes.facecolor": PALETTE["panel"],
            "savefig.facecolor": PALETTE["bg"],
            "text.color": PALETTE["fg"],
            "axes.labelcolor": PALETTE["fg"],
            "xtick.color": PALETTE["fg"],
            "ytick.color": PALETTE["fg"],
            "axes.edgecolor": PALETTE["grid"],
            "grid.color": PALETTE["grid"],
            "font.size": 10,
            "axes.axisbelow": True,
            "axes.titlesize": 11,
            "font.family": "DejaVu Sans",
        }
    )
    conds = [c for c in PRIMARY_ORDER if c in met["conditions"]]
    paths: list[Path] = []

    def finish(fig: Any, name: str, title: str) -> None:
        fig.suptitle(
            f"{tag} \u2014 {title}",
            x=0.01,
            ha="left",
            fontsize=12,
            fontweight="bold",
            color=PALETTE["amber"] if run["simulated"] else PALETTE["fg"],
        )
        fig.text(
            0.01,
            0.01,
            f"{ATTRIBUTION} \u00b7 {INITIATIVE} \u00b7 {COPYRIGHT_SHORT} \u00b7 run {man['run_id']}",
            fontsize=7,
            color=PALETTE["muted"],
        )
        fig.tight_layout(rect=(0, 0.04, 1, 0.93))
        p = out_dir / f"{figure_stem(man['experiment_id'])}_{prefix}_{name}.png"
        fig.savefig(p, dpi=130, metadata={"Software": None})
        plt.close(fig)
        strip_png_metadata(p)
        paths.append(p)

    # 1. EDR / FAR / FRR with case-level bootstrap CIs
    fig, ax = plt.subplots(figsize=(9, 4.2))
    x = np.arange(len(conds))
    edr = [st["per_condition"][c]["edr"] for c in conds]
    ci = np.array([st["per_condition"][c]["edr_ci"] for c in conds])
    far = [_v(met["conditions"][c]["false_acceptance_rate"]) for c in conds]
    frr = [st["per_condition"][c]["frr"] for c in conds]
    ax.bar(
        x - 0.27,
        edr,
        0.27,
        color=PALETTE["blue"],
        label="Error detection rate (95% CI)",
        yerr=[np.array(edr) - ci[:, 0], ci[:, 1] - np.array(edr)],
        capsize=3,
        ecolor=PALETTE["fg"],
    )
    ax.bar(x, far, 0.27, color=PALETTE["amber"], label="False acceptance rate")
    ax.bar(x + 0.27, frr, 0.27, color=PALETTE["muted"], label="False rejection rate")
    ax.set_xticks(x, conds)
    ax.set_ylim(0, 1)
    ax.set_ylabel("rate")
    ax.grid(axis="y", alpha=0.4)
    ax.legend(loc="upper left", fontsize=8, frameon=False)
    finish(fig, "detection_rates", "Detection, false acceptance and false rejection by condition")

    # 2. False consensus & disagreement
    multi = [c for c in conds if met["conditions"][c]["false_consensus_rate"]]
    fig, ax = plt.subplots(figsize=(7, 4))
    x = np.arange(len(multi))
    fc = [_v(met["conditions"][c]["false_consensus_rate"]) for c in multi]
    dis = [_v(met["conditions"][c]["reviewer_disagreement_rate"]) for c in multi]
    ax.bar(x - 0.2, fc, 0.4, color=PALETTE["amber"], label="False consensus (all accept a corrupted output)")
    ax.bar(x + 0.2, dis, 0.4, color=PALETTE["blue"], label="Reviewer disagreement")
    for i, c in enumerate(multi):
        r = met["conditions"][c]["false_consensus_rate"]
        ax.text(i - 0.2, fc[i] + 0.02, f"{r['n']}/{r['denominator']}", ha="center", fontsize=7)
    ax.set_xticks(x, multi)
    ax.set_ylim(0, 1)
    ax.grid(axis="y", alpha=0.4)
    ax.legend(loc="upper right", fontsize=8, frameon=False)
    finish(fig, "false_consensus", "False consensus and disagreement (multi-reviewer conditions)")

    # 3. Correlated failure vs independence baseline
    cf = met["correlated_failure"]
    keys = list(cf)
    fig, axes = plt.subplots(1, 2, figsize=(9, 4))
    x = np.arange(len(keys))
    axes[0].bar(
        x - 0.2,
        [cf[k]["mean_pairwise_observed_joint_miss"] for k in keys],
        0.4,
        color=PALETTE["amber"],
        label="observed",
    )
    axes[0].bar(
        x + 0.2,
        [cf[k]["mean_pairwise_expected_if_independent"] for k in keys],
        0.4,
        color=PALETTE["muted"],
        label="expected if independent",
    )
    axes[0].set_title("Pairwise joint miss rate")
    axes[1].bar(
        x - 0.2, [cf[k]["all_reviewers_miss_observed"] for k in keys], 0.4, color=PALETTE["amber"], label="observed"
    )
    axes[1].bar(
        x + 0.2,
        [cf[k]["all_reviewers_miss_expected_if_independent"] for k in keys],
        0.4,
        color=PALETTE["muted"],
        label="expected if independent",
    )
    axes[1].set_title("All five reviewers miss")
    for a in axes:
        a.set_xticks(x, keys)
        a.grid(axis="y", alpha=0.4)
        a.legend(fontsize=8, frameon=False)
    finish(fig, "correlated_failure", "Correlated misses versus an independence baseline")

    # 4. Reliability diagram
    fig, ax = plt.subplots(figsize=(5.6, 5))
    ax.plot([0, 1], [0, 1], ls="--", color=PALETTE["muted"], lw=1, label="perfect calibration")
    colors = [PALETTE["blue"], PALETTE["amber"], "#8fb8ff", "#f6cf8a", "#d0d4da"]
    for c, col in zip([k for k in ("A", "B", "C", "D", "D5") if k in met["conditions"]], colors, strict=False):
        cal = met["conditions"][c]["calibration"]
        if cal.get("available"):
            rd = cal["reliability_diagram"]
            ax.plot(
                rd["mean_predicted"],
                rd["observed_frequency"],
                marker="o",
                ms=3,
                color=col,
                label=f"{c} (Brier {cal['brier_score']:.3f})",
            )
    ax.set_xlabel("stated probability candidate is correct")
    ax.set_ylabel("observed frequency correct")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.grid(alpha=0.4)
    ax.legend(fontsize=8, frameon=False, loc="upper left")
    finish(fig, "calibration", "Reliability diagram")

    # 5. Cost and latency
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 4))
    cost = [met["conditions"][c]["cost_usd"]["per_case"] * 1000 for c in conds]
    axes[0].scatter(cost, edr, color=PALETTE["blue"], zorder=3)
    for c, xc, yc in zip(conds, cost, edr, strict=True):
        axes[0].annotate(c, (xc, yc), textcoords="offset points", xytext=(5, 4), fontsize=8)
    axes[0].set_xlabel(
        "cost per case (USD x 1000, simulated rate card)" if run["simulated"] else "cost per case (USD x 1000)"
    )
    axes[0].set_ylabel("error detection rate")
    axes[0].grid(alpha=0.4)
    p95 = [met["conditions"][c]["latency_wall_parallel"]["p95_ms"] or 0 for c in conds]
    med = [met["conditions"][c]["latency_wall_parallel"]["median_ms"] or 0 for c in conds]
    x = np.arange(len(conds))
    axes[1].bar(x - 0.2, med, 0.4, color=PALETTE["blue"], label="median")
    axes[1].bar(x + 0.2, p95, 0.4, color=PALETTE["amber"], label="p95")
    axes[1].set_xticks(x, conds)
    axes[1].set_ylabel("wall latency per case, ms (parallel reviewers)")
    axes[1].grid(axis="y", alpha=0.4)
    axes[1].legend(fontsize=8, frameon=False)
    finish(fig, "cost_latency", "Cost and latency")

    # 6. Domain heatmap
    domains = sorted({d for c in conds for d in met["slices"][c]["domain"]})
    mat = np.array([[_v(met["slices"][c]["domain"].get(d)) or 0 for d in domains] for c in conds])
    fig, ax = plt.subplots(figsize=(8, 4.4))
    im = ax.imshow(mat, cmap="cividis", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(domains)), [d.replace("_", "\n") for d in domains])
    ax.set_yticks(range(len(conds)), conds)
    for i in range(len(conds)):
        for j in range(len(domains)):
            ax.text(
                j,
                i,
                f"{mat[i, j]:.2f}",
                ha="center",
                va="center",
                fontsize=8,
                color="black" if mat[i, j] > 0.55 else "white",
            )
    fig.colorbar(im, ax=ax, label="error detection rate")
    finish(fig, "domain_edr", "Error detection rate by domain")
    return paths


# --------------------------------------------------------------------------- Phase 1.2 report sections

GEN_BEGIN = "<!-- BEGIN GENERATED: {} -->"
GEN_END = "<!-- END GENERATED: {} -->"


def _root_of(report: Path) -> Path:
    return report.resolve().parent.parent


def _section_dataset(root: Path) -> str:
    man = json.loads((root / "datasets/v0.2/MANIFEST.json").read_text(encoding="utf-8"))
    c = man["counts"]
    lines = [
        f"- Version `{man['dataset_version']}`, generator `{man['generator_version']}`, seed {man['seed']}, "
        f"{man['n_cases']} cases ({c['split']['development']} development / {c['split']['evaluation']} evaluation)",
        f"- Combined dataset hash `{man['dataset_hash']}`",
        *[f"- `{k}` sha256 `{v}`" for k, v in man["files"].items()],
        f"- Case schema sha256 `{man['case_schema_sha256']}` (schema embedded in `MANIFEST.json`)",
        "",
        "| Domain | Answer class | dev correct | dev corrupted | eval correct | eval corrupted |",
        "|---|---|---|---|---|---|",
    ]
    tab = c["domain_x_split_x_answer_class_x_label"]
    for dom, classes in man["answer_classes"].items():
        for cls in classes:
            v = [
                tab.get(f"{dom}/{s}/{cls}/{lab}", 0)
                for s in ("development", "evaluation")
                for lab in ("correct", "corrupted")
            ]
            lines.append(f"| {dom} | {cls} | " + " | ".join(map(str, v)) + " |")
    lines += ["", "| Corruption family | Cases |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in c["corruption_family"].items() if k != "none"]
    lines += ["", "| Verifiability class x label | Cases |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in c["verifiability_class_x_label"].items()]
    lines += ["", "| Difficulty x label | Cases |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in c["difficulty_x_label"].items()]
    lines += ["", "| Assertive phrase x label | Cases |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in c["assertive_x_label"].items()]
    j = man["independent_label_validation"]
    lines += [
        "",
        f"Independent judge: {j['label_agreement']}/{j['n_cases']} labels agree; final-answer correctness "
        f"{j['final_answer_agreement']}/{j['n_cases']} agree; {j['corrupted_with_correct_final_answer_per_judge']} "
        "corrupted candidates keep a correct final answer (answer-preserving support errors).",
    ]
    return "\n".join(lines) + "\n"


def _section_label_audit(root: Path) -> str:
    from .dataset_generator import load_cases
    from .label_audit import (
        audit_markdown,
        evidence_blind_heuristics,
        judge_summary,
        pooled_seed_probe,
        pure_answer_classes,
        surface_audit,
    )

    sets = {}
    for name, d in (("0.1.0-pilot", root / "datasets"), ("0.2.0-provisional", root / "datasets/v0.2")):
        sets[name] = [c for s in ("development", "evaluation") for c in load_cases(d / s / f"{s}.jsonl")]
    lines = [
        "Answer classes in which every candidate carries the same label, per split (n >= 2). "
        "`phase11` is the coarser class of the Phase 1.1 leak test (compliance: last field only; "
        "the pinned 0.1.0 test pools both splits and uses n >= 5); `surface` is the finer class used "
        "by the classifiers below (compliance: period and sufficiency).",
        "",
        "| Dataset | Class definition | Pure answer classes (per split) | Judge agreement |",
        "|---|---|---|---|",
    ]
    for name, cs in sets.items():
        j = judge_summary(cs)
        for definition in ("phase11", "surface"):
            pure = pure_answer_classes(cs, min_n=2, definition=definition)
            txt = "; ".join(f"{s}: {', '.join(v)}" for s, v in pure.items() if v) or "none"
            lines.append(f"| {name} | {definition} | {txt} | {j['label_agreement']}/{j['n_cases']} |")
    lines.append("")
    audits = {k: surface_audit(v) for k, v in sets.items()}
    probes = {k: pooled_seed_probe(k) for k in sets}
    heur = {k: evidence_blind_heuristics(v) for k, v in sets.items()}
    return "\n".join(lines) + "\n" + audit_markdown(audits, probes, heur)


def _section_power(root: Path) -> str:
    import pandas as pd

    from .records import find_runs
    from .statistics import power_analysis

    run = next(d for d in find_runs(root / "results") if d.name.startswith("experiment_001-mock-"))
    cfg = json.loads((root / "configs/experiment_001.json").read_text(encoding="utf-8"))
    pa = power_analysis(pd.read_json(run / "decisions.jsonl", lines=True), cfg)
    m = pa["family_sizes"]["current_family"]
    lines = [
        f"Calibration source: `{run.name}` (SIMULATED). "
        f"Family sizes: m={m} (current), 3 (reduced), 1 (single primary).",
        "",
        "| Comparison | Observed difference (sim.) | SD of per-case difference (T=3) | sigma_between | sigma_within |",
        "|---|---|---|---|---|",
    ]
    for cid, c in pa["calibration"]["comparisons"].items():
        lines.append(
            f"| {cid} | {c['observed_difference']:+.3f} | {c['sd_case_mean_difference']:.3f} | "
            f"{c['sigma_between']:.3f} | {c['sigma_within']:.3f} |"
        )
    lines += [
        "",
        "Normal approximation; N = confirmatory cases (half corrupted); power at alpha/m (first Holm step). "
        "Domain columns: one domain (N/8 pairs) at alpha/(4m).",
        "",
        "| SD scenario | m | N | pairs | 5 pp | 10 pp | 15 pp | domain 10 pp | domain 15 pp | MDE (80%) |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in pa["table"]:
        lines.append(
            f"| {r['scenario']} | {r['m']} | {r['n_total']} | {r['n_pairs']} | {r['power_5pp']:.2f} | "
            f"{r['power_10pp']:.2f} | {r['power_15pp']:.2f} | {r['domain_power_10pp']:.2f} | "
            f"{r['domain_power_15pp']:.2f} | {r['mde_80']:.3f} |"
        )
    lines += [
        "",
        "Repeated trials (calibrated variance components; N = 400, m = current family):",
        "",
        "| Comparison | Trials | SD | Power 10 pp | MDE (80%) |",
        "|---|---|---|---|---|",
    ]
    for r in pa["trials_effect"]:
        lines.append(
            f"| {r['comparison']} | {r['trials']} | {r['sd_diff']:.3f} | {r['power_10pp_n400']:.2f} | "
            f"{r['mde_80_n400']:.3f} |"
        )
    lines += [
        "",
        f"Monte Carlo ({pa['method']['monte_carlo']}); m = {m}:",
        "",
        "| Scenario | N | 5 pp | 10 pp | 15 pp | reported 10 pp effect |",
        "|---|---|---|---|---|---|",
    ]
    mc = pd.DataFrame(pa["monte_carlo"])
    for (scen, n), g in mc.groupby(["scenario", "n_total"], sort=False):
        pw = {round(e * 100): p for e, p in zip(g["effect"], g["power"], strict=True)}
        eff10 = g.loc[g["effect"] == 0.10, "reported_effect"].iloc[0]
        lines.append(f"| {scen} | {n} | {pw[5]:.2f} | {pw[10]:.2f} | {pw[15]:.2f} | {eff10:.3f} |")
    lines += [
        "",
        "Development / confirmatory allocation (central SD 0.35):",
        "",
        f"| N total | dev share | dev | confirmatory | pairs | power 10 pp (m=3) | power 10 pp (m={m}) | MDE m=3 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in pa["allocation"]:
        lines.append(
            f"| {r['n_total']} | {r['development_share']:.1f} | {r['n_development']} | {r['n_confirmatory']} | "
            f"{r['confirmatory_pairs']} | {r['power_10pp_central_m3']:.2f} | {r[f'power_10pp_central_m{m}']:.2f} | "
            f"{r['mde_80_central_m3']:.3f} |"
        )
    return "\n".join(lines) + "\n"


def _section_experiment_002(root: Path) -> str:
    import shutil
    import tempfile

    from .experiment import run_experiment
    from .records import load_run

    pinned = sorted((root / "results/pinned").glob("experiment_002-*.manifest.json"))
    tmp = Path(tempfile.mkdtemp(prefix="sol-p12-"))
    try:
        rd = run_experiment(root / "configs/experiment_002.json", tmp, base=root, run_id="reproduction")
        run = load_run(rd)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    met, st = run["metrics"]["metrics"], run["statistics"]["statistics"]
    lines = [f"> **{SIMULATED_BANNER}**", ""]
    if pinned:
        ref = json.loads(pinned[-1].read_text(encoding="utf-8"))
        same = ref["content_hashes"] == run["manifest"]["content_hashes"]
        lines += [
            f"Pinned run `{ref['run_id']}`: fresh re-run content hashes "
            f"{'MATCH' if same else 'DO NOT MATCH'} the pinned manifest.",
            "",
        ]
        lines += [f"- `{k}` `{v}`" for k, v in ref["content_hashes"].items()]
        lines.append("")
    lines += [
        "| Condition | Automated detection | False acceptance | False rejection | Escalation (corrupted) | "
        "Escalation (correct) | Abstention | Upper bound (escalation as detection) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for cid in PRIMARY_ORDER:
        if cid in met["conditions"]:
            v = met["conditions"][cid]["v2"]
            lines.append(
                f"| {cid} | {_frac(v['automated_detection_rate'])} | {_frac(v['false_acceptance_rate'])} | "
                f"{_frac(v['false_rejection_rate'])} | {_frac(v['escalation_rate_corrupted'])} | "
                f"{_frac(v['escalation_rate_correct'])} | {_frac(v['abstention_rate'])} | "
                f"{_frac(v['escalation_as_detection_upper_bound'])} |"
            )
    lines += ["", "| Comparison | EDR a - b | 95% CI | p (Holm) |", "|---|---|---|---|"]
    for c in st["comparisons"]:
        lo, hi = c["edr_difference_ci"]
        lines.append(f"| {c['id']} | {c['edr_difference']:+.3f} | [{lo:+.3f}, {hi:+.3f}] | {c['p_holm']:.4f} |")
    for by, strat in st.get("stratified", {}).items():
        lines += [
            "",
            f"Exploratory, within `{by}` strata (unadjusted p):",
            "",
            "| Stratum | Comparison | corrupted cases | EDR a | EDR b | a - b | 95% CI | p |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for stratum, rows in strat["strata"].items():
            for r in rows:
                lo, hi = r["edr_difference_ci"]
                lines.append(
                    f"| {stratum} | {r['id']} | {r['n_corrupted_cases']} | {r['edr_a']:.3f} | {r['edr_b']:.3f} | "
                    f"{r['edr_difference']:+.3f} | [{lo:+.3f}, {hi:+.3f}] | {r['p_sign_flip_unadjusted']:.4f} |"
                )
    return "\n".join(lines) + "\n"


def _section_experiment_001(root: Path) -> str:
    from .records import find_runs, load_run

    rd = next(d for d in find_runs(root / "results") if d.name.startswith("experiment_001-mock-"))
    run = load_run(rd)
    met, st = run["metrics"]["metrics"], run["statistics"]["statistics"]
    sens = st["sensitivity"]["escalation_as_abstention"]
    lines = [
        f"Run `{rd.name}` (SIMULATED; dataset 0.1.0-pilot; metric definitions v1). Integrity: "
        f"{'hashes match' if run['integrity_ok'] else 'HASH MISMATCH'}.",
        "",
        "| Condition | EDR (v1: escalation counted as rejection) | FAR | FRR | Escalation | "
        "EDR if escalation = abstain |",
        "|---|---|---|---|---|---|",
    ]
    for cid in PRIMARY_ORDER:
        m = met["conditions"].get(cid)
        if m:
            lines.append(
                f"| {cid} | {_frac(m['error_detection_rate'])} | {_frac(m['false_acceptance_rate'])} | "
                f"{_frac(m['false_rejection_rate'])} | {_frac(m['escalation_rate'])} | "
                f"{100 * sens[cid]['edr']:.2f}% |"
            )
    return "\n".join(lines) + "\n"


SECTIONS = {
    "experiment-001-v1": _section_experiment_001,
    "dataset-0.2": _section_dataset,
    "label-audit": _section_label_audit,
    "power": _section_power,
    "experiment-002": _section_experiment_002,
}


def update_generated_sections(report: Path, write: bool = True) -> list[str]:
    """Recompute every generated section; return the names whose text changed."""
    text = report.read_text(encoding="utf-8")
    root = _root_of(report)
    changed = []
    for name, fn in SECTIONS.items():
        b, e = GEN_BEGIN.format(name), GEN_END.format(name)
        if b not in text or e not in text:
            continue
        head, rest = text.split(b, 1)
        old, tail = rest.split(e, 1)
        new = "\n" + fn(root)
        if new != old:
            changed.append(name)
        text = head + b + new + e + tail
    if write and changed:
        report.write_text(text, encoding="utf-8")
    return changed
