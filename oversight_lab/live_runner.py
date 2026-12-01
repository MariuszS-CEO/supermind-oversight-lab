"""Live research mode: cost estimation, authorisation, checkpointing and resume.

Nothing in this module runs unless a user explicitly asks for it. Phase 1 ships with no
live results; see RESEARCH.md (Decisions requiring founder approval).
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .experiment import load_config, load_split, run_experiment
from .providers.base import Provider, ProviderReply, ProviderRequest
from .providers.live import (
    BudgetExceeded,
    EmergencyStop,
    LiveGuard,
    LiveLimits,
    LiveModelConfig,
    LiveProvider,
    assert_live_authorized,
)
from .providers.mock import estimate_tokens
from .records import config_hash, create_run_dir
from .reviewers import SYSTEM_PROMPT, render_user_prompt
from .schemas import EvidenceAccess, authorized_view


def _load_providers_file(path: Path) -> tuple[LiveLimits, dict[str, LiveModelConfig], dict[str, str]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    limits = LiveLimits.model_validate(raw["limits"])
    models = {k: LiveModelConfig.model_validate(v) for k, v in raw["models"].items()}
    return limits, models, dict(raw["reviewer_map"])


def cost_estimate(
    cfg: dict[str, Any], base: Path, models: dict[str, LiveModelConfig], reviewer_map: dict[str, str]
) -> dict[str, Any]:
    """Upper-bound estimate: actual prompt sizes plus the full output allowance per call."""
    cases, _, _ = load_split(cfg, base)
    out_tok = int(cfg["sampling"]["max_output_tokens"])
    total_calls, total_cost = 0, 0.0
    per_model: dict[str, dict[str, float]] = {}
    for cond in cfg["conditions"]:
        access = EvidenceAccess(cond["evidence"])
        for key in cond.get("reviewers", []):
            m = models[reviewer_map[key]]
            for case in cases:
                in_tok = estimate_tokens(SYSTEM_PROMPT + render_user_prompt(authorized_view(case, access)))
                c = (in_tok * m.usd_per_mtok_input + out_tok * m.usd_per_mtok_output) / 1e6
                total_calls += cfg["trials"]
                total_cost += c * cfg["trials"]
                pm = per_model.setdefault(f"{reviewer_map[key]} ({m.model_id})", {"calls": 0, "usd": 0.0})
                pm["calls"] += cfg["trials"]
                pm["usd"] += c * cfg["trials"]
    unpriced = sorted(
        {
            reviewer_map[k]
            for c in cfg["conditions"]
            for k in c.get("reviewers", [])
            if models[reviewer_map[k]].usd_per_mtok_input <= 0 or models[reviewer_map[k]].usd_per_mtok_output <= 0
        }
    )
    return {
        "calls": total_calls,
        "usd_upper_bound": round(total_cost, 4),
        "per_model": {k: {"calls": v["calls"], "usd": round(v["usd"], 4)} for k, v in per_model.items()},
        "unpriced_models": unpriced,
        "retries_not_included": True,
    }


def estimate(a: argparse.Namespace) -> int:
    cfg = load_config(Path(a.config))
    base = Path(a.config).resolve().parent.parent
    limits, models, rmap = _load_providers_file(Path(a.providers))
    est = cost_estimate(cfg, base, models, rmap)
    print(json.dumps(est, indent=2))
    print(f"limits: max_cost_usd={limits.max_cost_usd} max_requests={limits.max_requests}")
    if est["unpriced_models"]:
        print(f"PRICES MISSING for {est['unpriced_models']}: a live run would be refused")
        return 2
    if est["usd_upper_bound"] > limits.max_cost_usd or est["calls"] > limits.max_requests:
        print("ESTIMATE EXCEEDS LIMITS: a live run would be refused")
        return 2
    return 0


class CheckpointingProvider:
    """Wraps a live provider; replays completed calls from ``checkpoint.jsonl`` on resume."""

    def __init__(self, inner: Provider, checkpoint: Path):
        self.inner = inner
        self.name = inner.name
        self.simulated = inner.simulated
        self.path = checkpoint
        self.done: dict[str, dict[str, Any]] = {}
        if checkpoint.exists():
            for line in checkpoint.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    row = json.loads(line)
                    self.done[row["key"]] = row["reply"]

    def complete(self, request: ProviderRequest) -> ProviderReply:
        key = f"{request.request_id}#{request.attempt}"
        if key in self.done:
            return ProviderReply.model_validate(self.done[key])
        reply = self.inner.complete(request)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"key": key, "reply": reply.model_dump()}, sort_keys=True) + "\n")
        self.done[key] = reply.model_dump()
        return reply


def run_live(a: argparse.Namespace) -> int:
    assert_live_authorized(bool(a.authorize_live))
    cfg = load_config(Path(a.config))
    base = Path(a.config).resolve().parent.parent
    limits, models, rmap = _load_providers_file(Path(a.providers))
    est = cost_estimate(cfg, base, models, rmap)
    print(f"LIVE MODE. Estimated upper bound: {est['calls']} calls, ${est['usd_upper_bound']:.2f}")
    if est["usd_upper_bound"] > limits.max_cost_usd or est["calls"] > limits.max_requests:
        print("refusing to start: estimate exceeds configured limits")
        return 2
    if a.resume:
        run_dir = Path(a.resume)
        if not run_dir.is_dir() or run_dir.parent.name != "live":
            raise ValueError("--resume must point at an existing results/live/<run_id> directory")
    else:
        rid = f"{cfg['experiment_id']}-live-{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{config_hash(cfg)[:8]}"
        run_dir = create_run_dir(Path(a.output_root), "live", rid)
    guard = LiveGuard(limits=limits, stop_file=run_dir / "STOP")
    guard.install_signal_handler()
    providers: dict[str, Provider] = {}
    for key in cfg["reviewers"]:
        providers[key] = CheckpointingProvider(LiveProvider(models[rmap[key]], guard), run_dir / "checkpoint.jsonl")
    try:
        run_experiment(Path(a.config), Path(a.output_root), base=base, providers=providers, run_dir=run_dir)
    except (EmergencyStop, BudgetExceeded) as exc:
        print(f"stopped: {exc}. Resume with: oversight-lab run --config {a.config} --authorize-live --resume {run_dir}")
        return 3
    print(f"live run complete: {run_dir} (spent ${guard.spent_usd:.4f} in {guard.requests} requests)")
    return 0
