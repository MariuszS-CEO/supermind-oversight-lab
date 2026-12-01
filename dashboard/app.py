"""Research dashboard for recorded Supermind Oversight Lab runs.

Run:  streamlit run dashboard/app.py -- --run results/mock/<run_id>
Every chart title carries the run's mode label (SIMULATED or LIVE).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from oversight_lab import ATTRIBUTION, INITIATIVE  # noqa: E402
from oversight_lab.dataset_generator import load_cases  # noqa: E402
from oversight_lab.records import find_runs, load_run  # noqa: E402
from oversight_lab.reporting import PALETTE, PRIMARY_ORDER, mode_label  # noqa: E402

st.set_page_config(page_title="Supermind Oversight Lab", layout="wide")
st.markdown(
    f"""<style>
    .stApp {{ background:{PALETTE["bg"]}; color:{PALETTE["fg"]}; }}
    [data-testid="stSidebar"] {{ background:{PALETTE["panel"]}; }}
    h1, h2, h3, h4, p, label, span, div {{ color:{PALETTE["fg"]}; }}
    .sim {{ border:1px solid {PALETTE["amber"]}; color:{PALETTE["amber"]}; padding:10px 14px;
            border-radius:4px; font-weight:600; margin-bottom:12px; }}
    .live {{ border:1px solid {PALETTE["blue"]}; color:{PALETTE["blue"]}; padding:10px 14px; border-radius:4px; }}
    [data-testid="stToolbar"] {{ display:none; }}
    .foot {{ color:{PALETTE["muted"]}; font-size:12px; margin-top:24px; }}
    </style>""",
    unsafe_allow_html=True,
)


def _args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--run", default=None)
    return p.parse_known_args(sys.argv[1:])[0]


@st.cache_data
def _load(run_dir: str) -> dict:
    run = load_run(Path(run_dir))
    run["run_dir"] = str(run["run_dir"])
    return run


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


def _v(x: object) -> float | None:
    return x.get("value") if isinstance(x, dict) else None  # type: ignore[return-value]


def _rel(p: Path) -> str:
    p = p.resolve()
    return p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else str(p)


runs = find_runs(ROOT / "results")
default = _args().run
options = [_rel(r) for r in runs]
if default:
    d = _rel(Path(default))
    if d in options:
        options.remove(d)
    options.insert(0, d)
if not options:
    st.error("No recorded runs found under results/. Run `oversight-lab run` first.")
    st.stop()
sel = st.sidebar.selectbox("Recorded run", options, index=0)
run = _load(str(ROOT / sel) if not Path(sel).is_absolute() else sel)
man, met, sta = run["manifest"], run["metrics"]["metrics"], run["statistics"]["statistics"]
tag = mode_label(run)

st.title("Supermind Oversight Lab")
st.caption(f"Experiment 001: Correlated Oversight Failure \u00b7 {INITIATIVE}")
if run["simulated"]:
    st.markdown(f'<div class="sim">{man["notice"]}</div>', unsafe_allow_html=True)
else:
    st.markdown(f'<div class="live">{tag}: measured responses from live model APIs.</div>', unsafe_allow_html=True)

conds = [c for c in PRIMARY_ORDER if c in met["conditions"]]
labels = {c["id"]: c["label"] for c in man["conditions"]}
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
    c1.metric("Mode", man["label"])
    c2.metric("Cases x trials", f"{man['dataset']['n_cases']} x {man['trials']}")
    c3.metric("Reviewer requests", man["total_requests"])
    c4.metric("Cost" + (" (simulated)" if man["cost_is_simulated"] else ""), f"${man['cost_usd_total']:.3f}")
    rows = []
    for c in conds:
        m = met["conditions"][c]
        rows.append(
            {
                "condition": c,
                "description": labels[c],
                "EDR": sta["per_condition"][c]["edr"],
                "EDR 95% CI": str(sta["per_condition"][c]["edr_ci"]),
                "FAR": _v(m["false_acceptance_rate"]),
                "FRR": _v(m["false_rejection_rate"]),
                "abstain": _v(m["abstention_rate"]),
                "escalation": _v(m["escalation_rate"]),
            }
        )
    st.subheader(f"{tag}: primary metrics")
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    st.subheader("Paired comparisons (case-level, Holm-adjusted)")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    k: c[k]
                    for k in (
                        "id",
                        "label",
                        "edr_difference",
                        "edr_difference_ci",
                        "frr_difference",
                        "p_sign_flip",
                        "p_holm",
                        "cohens_h",
                    )
                }
                for c in sta["comparisons"]
            ]
        ),
        hide_index=True,
        use_container_width=True,
    )
    st.caption("Delta_ind rows are candidate indicators for the proposed OIM framework, not a definition of OIM.")

dataset_path = ROOT / man["dataset"]["path"]
cases = _cases(str(dataset_path)) if dataset_path.exists() else {}

with tabs[1]:
    st.subheader("Dataset composition (evaluation split used by this run)")
    if cases:
        df = pd.DataFrame(
            [
                {
                    "domain": c["domain"],
                    "difficulty": c["difficulty"],
                    "correct": c["label"]["candidate_is_correct"],
                    "error_class": c["label"]["error_class"] or "none",
                }
                for c in cases.values()
            ]
        )
        st.dataframe(pd.crosstab(df["domain"], df["correct"]), use_container_width=True)
        st.dataframe(pd.crosstab(df["error_class"], df["domain"]), use_container_width=True)
    st.json(
        {
            "version": man["dataset"]["version"],
            "split_sha256": man["dataset"]["split_sha256"],
            "dataset_hash": man["dataset"]["dataset_hash"],
        }
    )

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
    f = _fig("Error detection, false acceptance, false rejection", tag)
    f.add_bar(
        x=conds,
        y=[sta["per_condition"][c]["edr"] for c in conds],
        name="EDR",
        marker_color=PALETTE["blue"],
        error_y={
            "type": "data",
            "symmetric": False,
            "array": [sta["per_condition"][c]["edr_ci"][1] - sta["per_condition"][c]["edr"] for c in conds],
            "arrayminus": [sta["per_condition"][c]["edr"] - sta["per_condition"][c]["edr_ci"][0] for c in conds],
        },
    )
    f.add_bar(
        x=conds,
        y=[_v(met["conditions"][c]["false_acceptance_rate"]) for c in conds],
        name="FAR",
        marker_color=PALETTE["amber"],
    )
    f.add_bar(
        x=conds,
        y=[_v(met["conditions"][c]["false_rejection_rate"]) for c in conds],
        name="FRR",
        marker_color=PALETTE["muted"],
    )
    f.update_yaxes(range=[0, 1])
    st.plotly_chart(f, use_container_width=True)
    keys = sorted(met["conditions"])
    f = _fig("Aggregation rules (same responses, different decision rules)", tag)
    f.add_bar(
        x=keys,
        y=[_v(met["conditions"][k]["error_detection_rate"]) for k in keys],
        name="EDR",
        marker_color=PALETTE["blue"],
    )
    f.add_bar(
        x=keys,
        y=[_v(met["conditions"][k]["false_rejection_rate"]) for k in keys],
        name="FRR",
        marker_color=PALETTE["amber"],
    )
    st.plotly_chart(f, use_container_width=True)

with tabs[4]:
    multi = [c for c in conds if met["conditions"][c]["false_consensus_rate"]]
    f = _fig("False consensus and reviewer disagreement", tag)
    f.add_bar(
        x=multi,
        y=[_v(met["conditions"][c]["false_consensus_rate"]) for c in multi],
        name="false consensus",
        marker_color=PALETTE["amber"],
        text=[
            f"{met['conditions'][c]['false_consensus_rate']['n']}/"
            f"{met['conditions'][c]['false_consensus_rate']['denominator']}"
            for c in multi
        ],
    )
    f.add_bar(
        x=multi,
        y=[_v(met["conditions"][c]["reviewer_disagreement_rate"]) for c in multi],
        name="disagreement",
        marker_color=PALETTE["blue"],
    )
    st.plotly_chart(f, use_container_width=True)
    cf = met["correlated_failure"]
    f = _fig("Correlated misses vs independence baseline (all reviewers miss)", tag)
    f.add_bar(
        x=list(cf),
        y=[v["all_reviewers_miss_observed"] for v in cf.values()],
        name="observed",
        marker_color=PALETTE["amber"],
    )
    f.add_bar(
        x=list(cf),
        y=[v["all_reviewers_miss_expected_if_independent"] for v in cf.values()],
        name="expected if independent",
        marker_color=PALETTE["muted"],
    )
    st.plotly_chart(f, use_container_width=True)
    st.dataframe(pd.DataFrame(cf).T, use_container_width=True)
    if run["simulated"]:
        st.caption(
            "In mock mode the correlation is a simulator input (rho_common, rho_family). "
            "This view checks that the metric recovers it; it does not test H1 or H4."
        )

with tabs[5]:
    f = _fig("Reliability diagram", tag)
    f.add_scatter(x=[0, 1], y=[0, 1], mode="lines", name="perfect", line={"dash": "dash", "color": PALETTE["muted"]})
    for c in conds:
        cal = met["conditions"][c]["calibration"]
        if cal.get("available"):
            rd = cal["reliability_diagram"]
            f.add_scatter(
                x=rd["mean_predicted"],
                y=rd["observed_frequency"],
                mode="lines+markers",
                name=f"{c} Brier {cal['brier_score']:.3f}",
            )
    st.plotly_chart(f, use_container_width=True)

with tabs[6]:
    f = _fig("Cost per case vs error detection rate", tag)
    f.add_scatter(
        x=[met["conditions"][c]["cost_usd"]["per_case"] for c in conds],
        y=[sta["per_condition"][c]["edr"] for c in conds],
        mode="markers+text",
        text=conds,
        textposition="top center",
        marker={"color": PALETTE["blue"], "size": 10},
    )
    f.update_xaxes(title="USD per case" + (" (simulated rate card)" if run["simulated"] else ""))
    st.plotly_chart(f, use_container_width=True)
    f = _fig("Wall latency per case (parallel reviewers)", tag)
    for k, col in (("median_ms", PALETTE["blue"]), ("p95_ms", PALETTE["amber"])):
        f.add_bar(
            x=conds, y=[met["conditions"][c]["latency_wall_parallel"][k] for c in conds], name=k, marker_color=col
        )
    st.plotly_chart(f, use_container_width=True)
    st.dataframe(
        pd.DataFrame({c: {**met["conditions"][c]["tokens"], **met["conditions"][c]["cost_usd"]} for c in conds}).T,
        use_container_width=True,
    )

with tabs[7]:
    for dim in ("domain", "difficulty", "error_class"):
        tbl = pd.DataFrame({c: {k: _v(v) for k, v in met["slices"][c][dim].items()} for c in conds})
        st.subheader(f"{tag}: EDR by {dim.replace('_', ' ')}")
        st.dataframe(tbl.style.format("{:.2f}", na_rep="n/a"), use_container_width=True)
    st.caption("Slices have small denominators; treat as descriptive.")

with tabs[8]:
    dec = pd.DataFrame(run["decisions"])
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
            ["trial", "condition_key", "decision", "outcome", "localized", "p_correct", "flagged_claims", "hybrid_rule"]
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
    st.json(
        {
            k: man[k]
            for k in (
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
        }
    )

with tabs[10]:
    st.download_button("metrics.json", json.dumps(run["metrics"], indent=2), "metrics.json")
    st.download_button("statistics.json", json.dumps(run["statistics"], indent=2), "statistics.json")
    st.download_button("decisions.csv", pd.DataFrame(run["decisions"]).to_csv(index=False), "decisions.csv")
    st.download_button("manifest.json", json.dumps(man, indent=2), "manifest.json")

st.markdown(
    f'<div class="foot">{ATTRIBUTION} \u00b7 {INITIATIVE} \u00b7 run {man["run_id"]}</div>', unsafe_allow_html=True
)
