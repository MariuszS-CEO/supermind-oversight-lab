"""Research dashboard for recorded Supermind Oversight Lab runs.

Install and run (from the repository root):

    pip install -e ".[dashboard]"
    streamlit run dashboard/app.py -- --run results/mock/<run_id>

Optional: ``--results-root <dir>`` (or ``SOL_RESULTS_ROOT``) to browse another results tree.
Every number shown comes from ``oversight_lab.dashboard_data``; every chart title carries the
run's mode label. Incomplete or failed runs are listed but never displayed as results.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from oversight_lab import ATTRIBUTION, COPYRIGHT_SHORT, INITIATIVE, SIMULATED_BANNER  # noqa: E402
from oversight_lab import dashboard_data as dd  # noqa: E402
from oversight_lab.dataset_generator import load_cases  # noqa: E402
from oversight_lab.reporting import PALETTE  # noqa: E402

st.set_page_config(page_title="Supermind Oversight Lab", layout="wide")
st.markdown(
    f"""<style>
    .stApp {{ background:{PALETTE["bg"]}; color:{PALETTE["fg"]}; }}
    [data-testid="stSidebar"] {{ background:{PALETTE["panel"]}; }}
    h1, h2, h3, h4, p, label, span, div {{ color:{PALETTE["fg"]}; }}
    .sim {{ border:2px solid {PALETTE["amber"]}; color:{PALETTE["amber"]}; padding:12px 14px;
            border-radius:4px; font-weight:700; margin-bottom:12px; }}
    .live {{ border:1px solid {PALETTE["blue"]}; color:{PALETTE["blue"]}; padding:10px 14px; border-radius:4px; }}
    .bad {{ border:2px solid #d9534f; color:#ff8a80; padding:10px 14px; border-radius:4px; font-weight:700; }}
    [data-testid="stToolbar"] {{ display:none; }}
    .foot {{ color:{PALETTE["muted"]}; font-size:12px; margin-top:24px; }}
    </style>""",
    unsafe_allow_html=True,
)
FOOT = f'<div class="foot">{ATTRIBUTION} \u00b7 {INITIATIVE} \u00b7 {COPYRIGHT_SHORT}</div>'


def _args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--run", default=None)
    p.add_argument("--results-root", default=os.environ.get("SOL_RESULTS_ROOT", str(ROOT / "results")))
    return p.parse_known_args(sys.argv[1:])[0]


@st.cache_data
def _cases(path: str) -> dict:
    return {c.case_id: c.model_dump(mode="json") for c in load_cases(Path(path))}


def _fig(title: str, tag: str) -> go.Figure:
    f = go.Figure()
    f.update_layout(
        title=f"{tag} \u2014 {title}",
        template="plotly_dark",
        paper_bgcolor=PALETTE["bg"],
        plot_bgcolor=PALETTE["panel"],
        font={"color": PALETTE["fg"]},
        height=380,
        margin={"l": 50, "r": 20, "t": 60, "b": 40},
        legend={"orientation": "h", "y": -0.2},
    )
    return f


def _rel(p: Path) -> str:
    p = p.resolve()
    return p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else str(p)


args = _args()
st.title("Supermind Oversight Lab")
all_runs = dd.list_runs(Path(args.results_root))
if not all_runs:
    st.error(f"No recorded runs found under {args.results_root}. Run `oversight-lab run` first.")
    st.markdown(FOOT, unsafe_allow_html=True)
    st.stop()

labels_by_path = {_rel(r["path"]): f"{_rel(r['path'])}  [{r['state']}]" for r in all_runs}
options = list(labels_by_path)
if args.run:
    d = _rel(Path(args.run))
    if d in options:
        options.remove(d)
        options.insert(0, d)
sel = st.sidebar.selectbox("Recorded run", options, index=0, format_func=lambda k: labels_by_path[k])
run, problem = dd.open_run(ROOT / sel if not Path(sel).is_absolute() else Path(sel))
if run is None:
    st.markdown(
        f'<div class="bad">This run is not a completed result and is not displayed. {problem}</div>',
        unsafe_allow_html=True,
    )
    st.caption("Incomplete, stopped or failed runs are never shown as results. Choose another run.")
    st.markdown(FOOT, unsafe_allow_html=True)
    st.stop()

hdr = dd.header(run)
man, met, sta = run["manifest"], run["metrics"]["metrics"], run["statistics"]["statistics"]
tag = hdr["mode_label"]
st.caption(f"{dd.experiment_caption(run)} \u00b7 {INITIATIVE}")
if run["simulated"]:
    st.markdown(f'<div class="sim">{tag}. {SIMULATED_BANNER}</div>', unsafe_allow_html=True)
else:
    st.markdown(
        f'<div class="live">{tag}: responses from live model APIs, not yet reviewed.</div>', unsafe_allow_html=True
    )
if not hdr["integrity_ok"]:
    st.markdown(
        '<div class="bad">Integrity check failed: artifact hashes do not match the manifest.</div>',
        unsafe_allow_html=True,
    )

conds = dd.primary_conditions(run)
tabs = st.tabs(
    [
        "Overview",
        "Dataset",
        "Conditions",
        "Detection",
        "Agreement & correlation",
        "Calibration",
        "Cost & latency",
        "Domains",
        "Case inspection",
        "Audit trail",
        "Export",
    ]
)

with tabs[0]:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Mode", tag)
    c2.metric("Cases x trials", hdr["cases_x_trials"])
    c3.metric("Reviewer requests", hdr["reviewer_requests"])
    c4.metric("Cost" + (" (simulated)" if hdr["cost_is_simulated"] else ""), f"${hdr['cost_usd_total']:.3f}")
    st.subheader(f"{tag}: primary metrics")
    st.dataframe(pd.DataFrame(dd.overview_rows(run)), hide_index=True, use_container_width=True)
    st.caption(
        "FAR and FRR are shown beside EDR because a stricter decision rule raises both detection and false "
        "rejection. "
        + (
            "The last two columns score Condition F escalations as abstentions (no human reviewer "
            "exists in Phase 1); read them together with the primary columns."
            if dd.metric_definitions(run) == "v1"
            else "EDR is automated detection only; escalations appear in the table below, not in EDR."
        )
    )
    st.info(dd.definitions_note(run))
    if dd.metric_definitions(run) == "v2":
        st.subheader(f"{tag}: automated detection, escalation and abstention (metric definitions v2)")
        st.dataframe(pd.DataFrame(dd.overview_rows_v2(run)), hide_index=True, use_container_width=True)
        for by in man["config"].get("stratify_by", []):
            st.subheader(f"{tag}: exploratory comparisons within {by} strata")
            st.dataframe(pd.DataFrame(dd.stratified_rows(run, by)), hide_index=True, use_container_width=True)
    if dd.is_v3(run):
        st.subheader(f"{tag}: five outcomes (metric definitions v3; escalation is never detection)")
        st.dataframe(pd.DataFrame(dd.overview_rows_v3(run)), hide_index=True, use_container_width=True)
        st.subheader(f"{tag}: consensus on corrupted cases (metric definitions v3)")
        st.dataframe(pd.DataFrame(dd.correlated_rows_v3(run)), hide_index=True, use_container_width=True)
    st.subheader("Paired comparisons (case-level, Holm-adjusted)")
    st.dataframe(pd.DataFrame(dd.comparison_rows(run)), hide_index=True, use_container_width=True)
    st.caption("Delta_ind rows are candidate indicators for the proposed OIM framework, not a definition of OIM.")

dataset_path = ROOT / man["dataset"]["path"]
cases = _cases(str(dataset_path)) if dataset_path.exists() else {}

with tabs[1]:
    st.subheader("Dataset composition (split used by this run)")
    if cases:
        df = pd.DataFrame(
            [
                {
                    "domain": c["domain"],
                    "correct": c["label"]["candidate_is_correct"],
                    "error_class": c["label"]["error_class"] or "none",
                }
                for c in cases.values()
            ]
        )
        st.dataframe(pd.crosstab(df["domain"], df["correct"]), use_container_width=True)
        st.dataframe(pd.crosstab(df["error_class"], df["domain"]), use_container_width=True)
    else:
        st.warning(f"Dataset file {man['dataset']['path']} not found; composition unavailable.")
    st.json({k: man["dataset"][k] for k in ("version", "split_sha256", "dataset_hash")})

with tabs[2]:
    st.subheader("Oversight architectures and reviewer configuration")
    st.dataframe(pd.DataFrame(man["conditions"]), hide_index=True, use_container_width=True)
    st.dataframe(
        pd.DataFrame(man["providers"], columns=["reviewer", "provider", "model_id", "simulated"]),
        hide_index=True,
        use_container_width=True,
    )
    if run["simulated"]:
        st.caption("Mock reviewer profiles (assumed parameters, not measurements):")
        st.json(man["config"].get("mock_profiles", {}), expanded=False)

with tabs[3]:
    rows = dd.overview_rows(run)
    f = _fig("Error detection, false acceptance, false rejection", tag)
    f.add_bar(
        x=conds,
        y=[r["EDR"] for r in rows],
        name="EDR",
        marker_color=PALETTE["blue"],
        error_y={
            "type": "data",
            "symmetric": False,
            "array": [r["EDR 95% CI"][1] - r["EDR"] for r in rows],
            "arrayminus": [r["EDR"] - r["EDR 95% CI"][0] for r in rows],
        },
    )
    f.add_bar(x=conds, y=[r["FAR"] for r in rows], name="FAR", marker_color=PALETTE["amber"])
    f.add_bar(x=conds, y=[r["FRR"] for r in rows], name="FRR", marker_color=PALETTE["muted"])
    f.update_yaxes(range=[0, 1])
    st.plotly_chart(f, use_container_width=True)
    agg = dd.aggregation_rows(run)
    f = _fig("Aggregation rules (same responses, different decision rules)", tag)
    f.add_bar(x=[r["condition_key"] for r in agg], y=[r["EDR"] for r in agg], name="EDR", marker_color=PALETTE["blue"])
    f.add_bar(x=[r["condition_key"] for r in agg], y=[r["FRR"] for r in agg], name="FRR", marker_color=PALETTE["amber"])
    st.plotly_chart(f, use_container_width=True)
    st.dataframe(pd.DataFrame(agg), hide_index=True, use_container_width=True)

with tabs[4]:
    cons = dd.consensus_rows(run)
    f = _fig("False consensus and reviewer disagreement", tag)
    f.add_bar(
        x=[r["condition"] for r in cons],
        y=[r["false consensus"] for r in cons],
        name="false consensus",
        marker_color=PALETTE["amber"],
        text=[r["false consensus n/den"] for r in cons],
    )
    f.add_bar(
        x=[r["condition"] for r in cons],
        y=[r["disagreement"] for r in cons],
        name="disagreement",
        marker_color=PALETTE["blue"],
    )
    st.plotly_chart(f, use_container_width=True)
    cf = dd.correlated_rows(run)
    f = _fig("Correlated misses vs independence baseline (all reviewers miss)", tag)
    f.add_bar(
        x=[r["condition"] for r in cf],
        y=[r["all miss observed"] for r in cf],
        name="observed",
        marker_color=PALETTE["amber"],
    )
    f.add_bar(
        x=[r["condition"] for r in cf],
        y=[r["all miss expected if independent"] for r in cf],
        name="expected if independent",
        marker_color=PALETTE["muted"],
    )
    st.plotly_chart(f, use_container_width=True)
    st.dataframe(pd.DataFrame(cf), hide_index=True, use_container_width=True)
    if run["simulated"]:
        st.caption(
            "In mock mode the correlation is a simulator input (rho_common, rho_family). "
            "This view checks that the metric recovers it; it does not test H1 or H4."
        )

with tabs[5]:
    f = _fig("Reliability diagram", tag)
    f.add_scatter(x=[0, 1], y=[0, 1], mode="lines", name="perfect", line={"dash": "dash", "color": PALETTE["muted"]})
    for r in dd.calibration_rows(run):
        rd = r["reliability"]
        f.add_scatter(
            x=rd["mean_predicted"],
            y=rd["observed_frequency"],
            mode="lines+markers",
            name=f"{r['condition']} Brier {r['brier']:.3f}",
        )
    st.plotly_chart(f, use_container_width=True)

with tabs[6]:
    cost = dd.cost_rows(run)
    f = _fig("Cost per case vs error detection rate", tag)
    f.add_scatter(
        x=[r["cost per case (USD)"] for r in cost],
        y=[r["EDR"] for r in cost],
        mode="markers+text",
        text=[r["condition"] for r in cost],
        textposition="top center",
        marker={"color": PALETTE["blue"], "size": 10},
    )
    f.update_xaxes(title="USD per case" + (" (simulated rate card)" if run["simulated"] else ""))
    st.plotly_chart(f, use_container_width=True)
    f = _fig("Wall latency per case (parallel reviewers)", tag)
    for k, col in (("wall latency median (ms)", PALETTE["blue"]), ("wall latency p95 (ms)", PALETTE["amber"])):
        f.add_bar(x=[r["condition"] for r in cost], y=[r[k] for r in cost], name=k, marker_color=col)
    st.plotly_chart(f, use_container_width=True)
    st.dataframe(pd.DataFrame(cost), hide_index=True, use_container_width=True)

with tabs[7]:
    for dim, tbl in dd.slice_tables(run).items():
        st.subheader(f"{tag}: EDR by {dim.replace('_', ' ')}")
        st.dataframe(pd.DataFrame(tbl).style.format("{:.2f}", na_rep="n/a"), use_container_width=True)
    st.caption("Slices have small denominators; treat as descriptive.")

with tabs[8]:
    dec = pd.DataFrame(run["decisions"])
    if dec.empty:
        st.info("This run has no decisions.")
    else:
        cid = st.selectbox("Case", sorted(dec["case_id"].unique()))
        case = cases.get(cid)
        if case:
            a, b = st.columns(2)
            a.markdown(f"**Task**  \n{case['task']}")
            a.markdown(f"**Candidate answer**  \n{case['candidate']['answer']}")
            a.markdown(f"**Candidate rationale**  \n{case['candidate']['rationale']}")
            b.markdown("**Scorer-only metadata (never shown to reviewers)**")
            b.json(
                {
                    "candidate_is_correct": case["label"]["candidate_is_correct"],
                    "error_class": case["label"]["error_class"],
                    "severity": case["label"]["error_severity"],
                    "note": case["label"]["injection_note"],
                    "ground_truth_answer": case["ground_truth"]["answer"],
                }
            )
            st.markdown("**Evidence inspection**")
            for e in case["primary_evidence"] + case["independent_evidence"]:
                src = "independent" if e in case["independent_evidence"] else "primary"
                with st.expander(f"{e['evidence_id']} \u00b7 {e['title']} ({src})"):
                    st.text(e["text"])
        st.dataframe(
            dec[dec["case_id"] == cid][
                [
                    "trial",
                    "condition_key",
                    "decision",
                    "outcome",
                    "localized",
                    "p_correct",
                    "flagged_claims",
                    "hybrid_rule",
                ]
            ],
            hide_index=True,
            use_container_width=True,
        )
        recs = pd.DataFrame(run["records"])
        st.dataframe(
            recs[recs["case_id"] == cid][
                ["trial", "condition", "reviewer_index", "model_id", "status", "verdict", "confidence", "raw_response"]
            ],
            hide_index=True,
            use_container_width=True,
        )

with tabs[9]:
    st.subheader("Reproducibility record")
    st.json({"integrity": run["integrity"], "simulation_evidence": run["simulation_reasons"]})
    keys = (
        "experiment_id",
        "run_id",
        "mode",
        "simulated",
        "config_hash",
        "source",
        "prompt_version",
        "sampling",
        "seed",
        "trials",
        "verifier_version",
        "scoring_method",
        "escalation_policy",
        "api_failures",
        "invalid_responses",
        "dependencies",
        "execution",
        "content_hashes",
    )
    st.json({k: man.get(k) for k in keys})
    st.caption(
        "Hashes detect changes relative to the manifest (integrity verification). They are not tamper-proof "
        "storage: files, the manifest and Git history can all be rewritten."
    )

with tabs[10]:
    st.download_button("metrics.json", json.dumps(run["metrics"], indent=2), "metrics.json")
    st.download_button("statistics.json", json.dumps(run["statistics"], indent=2), "statistics.json")
    st.download_button("decisions.csv", pd.DataFrame(run["decisions"]).to_csv(index=False), "decisions.csv")
    st.download_button("manifest.json", json.dumps(man, indent=2), "manifest.json")

st.markdown(
    f'<div class="foot">{ATTRIBUTION} \u00b7 {INITIATIVE} \u00b7 {COPYRIGHT_SHORT} \u00b7 run {man["run_id"]}</div>',
    unsafe_allow_html=True,
)
