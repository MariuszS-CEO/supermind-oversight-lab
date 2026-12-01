"""Markdown reports and static research figures for a recorded run."""

from __future__ import annotations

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
    if run["simulated"]:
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
        p = out_dir / f"exp001_{prefix}_{name}.png"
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
