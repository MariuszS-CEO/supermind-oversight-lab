"""Live research mode: cost estimation, authorisation, locking, checkpointing and resume.

Nothing in this module runs unless a user explicitly asks for it. No live run has been
executed for this repository; see README.md (Current engineering status).

Safety controls, each covered by ``tests/test_live_runner.py`` with fake transports:

* authorisation: ``--authorize-live`` *and* ``SOL_LIVE_AUTHORIZED=yes``; refused on CI;
* pre-flight estimate must fit ``max_cost_usd`` and ``max_requests``;
* per-request reservation against the cost and request ceilings (:class:`LiveGuard`),
  cumulative across resumes;
* pacing (``min_interval_s``) and server back-off (``Retry-After``), bounded retries;
* emergency stop: ``STOP`` file in the run directory, ``SOL_EMERGENCY_STOP=1`` or Ctrl-C;
* an append-only checkpoint with a SHA-256 per entry; resume replays completed calls
  (successes *and* charged failures) so nothing already paid for is requested again;
* an exclusive ``RUN.lock`` so two processes cannot drive the same run directory;
* a ``live_run.json`` identity file so a run cannot be resumed with a different config
  or providers file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import socket
from collections.abc import Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from types import TracebackType
from typing import Any

from .experiment import load_config, load_split, run_experiment
from .pilot import PilotConfig, PilotLiveProvider, StalePrices, check_price_freshness, parse_pilot, pilot_estimate
from .providers.base import Provider, ProviderError, ProviderReply, ProviderRequest
from .providers.live import (
    BudgetExceeded,
    EmergencyStop,
    LiveGuard,
    LiveLimits,
    LiveModelConfig,
    LiveProvider,
    Transport,
    assert_live_authorized,
    urllib_transport,
)
from .providers.mock import estimate_tokens
from .records import canonical_json, config_hash, create_run_dir
from .reviewers import SYSTEM_PROMPT, render_user_prompt
from .schemas import EvidenceAccess, authorized_view

LOCK_NAME = "RUN.lock"
CHECKPOINT_NAME = "checkpoint.jsonl"
IDENTITY_NAME = "live_run.json"


class ConcurrentRunError(RuntimeError):
    """Another process holds the run lock."""


class CheckpointCorrupt(RuntimeError):
    """A checkpoint entry failed its integrity check."""


def _load_providers_file(path: Path) -> tuple[LiveLimits, dict[str, LiveModelConfig], dict[str, str]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    limits = LiveLimits.model_validate(raw["limits"])
    models = {k: LiveModelConfig.model_validate(v) for k, v in raw["models"].items()}
    return limits, models, dict(raw["reviewer_map"])


def providers_fingerprint(limits: LiveLimits, models: dict[str, LiveModelConfig], rmap: dict[str, str]) -> str:
    """Hash of limits, model configs and reviewer map. Contains no secrets (only env-var names)."""
    blob = {"limits": limits.model_dump(), "models": {k: v.model_dump() for k, v in models.items()}, "map": rmap}
    return hashlib.sha256(canonical_json(blob).encode()).hexdigest()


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
    pilot = parse_pilot(cfg)
    if pilot is not None:
        plan = pilot_estimate(pilot, cfg, base, models, rmap, limits.max_cost_usd, limits.max_requests)
        print("pilot plan (NOT AUTHORIZED - planning only): " + json.dumps(plan, indent=2))
        if not plan["within_ceiling"]:
            print("PILOT PLAN EXCEEDS ITS CEILING: a live run would be refused")
            return 2
    if est["usd_upper_bound"] > limits.max_cost_usd or est["calls"] > limits.max_requests:
        print("ESTIMATE EXCEEDS LIMITS: a live run would be refused")
        return 2
    return 0


class RunLock:
    """Exclusive lock file created with ``O_CREAT | O_EXCL`` (atomic on local filesystems).

    A lock left behind by a crashed process is *not* removed automatically: the run
    refuses to start and the user must delete ``RUN.lock`` after confirming no other
    process is running. That is deliberately conservative.
    """

    def __init__(self, run_dir: Path):
        self.path = Path(run_dir) / LOCK_NAME
        self._held = False

    def __enter__(self) -> RunLock:
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError as exc:
            try:
                holder = self.path.read_text(encoding="utf-8").strip()
            except OSError:
                holder = "unknown"
            raise ConcurrentRunError(
                f"{self.path} exists (held by {holder}). Another process may be running this run. "
                "If you are sure it is not, delete the lock file and resume."
            ) from exc
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(f"pid={os.getpid()} host={socket.gethostname()} since={datetime.now(UTC).isoformat()}\n")
        self._held = True
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        if self._held:
            self.path.unlink(missing_ok=True)
            self._held = False


def _entry_hash(entry: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json({k: v for k, v in entry.items() if k != "sha256"}).encode()).hexdigest()


class Checkpoint:
    """Append-only record of every charged request, one JSON object per line.

    Each entry carries the SHA-256 of its own content. On load a corrupted entry raises
    :class:`CheckpointCorrupt`; a single unterminated final line (a crash mid-write) is
    discarded and reported, because the request it describes will simply be repeated.
    This is integrity *checking*, not tamper-proofing: someone who edits an entry can
    recompute its hash.
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self.entries: dict[str, dict[str, Any]] = {}
        self.discarded_partial_line = False
        if not self.path.exists():
            return
        data = self.path.read_bytes()
        lines = data.split(b"\n")
        if data and not data.endswith(b"\n"):
            tail = lines.pop()
            try:
                self._add(json.loads(tail), len(lines) + 1)
                lines.append(b"")  # it was complete after all; keep it
                self.path.write_bytes(data + b"\n")
            except (json.JSONDecodeError, CheckpointCorrupt, KeyError, UnicodeDecodeError):
                self.discarded_partial_line = True
                self.path.write_bytes(b"\n".join(lines) + (b"\n" if lines and lines[-1] else b""))
        for n, line in enumerate(lines, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise CheckpointCorrupt(f"{self.path}:{n}: not valid JSON") from exc
            self._add(row, n)

    def _add(self, row: dict[str, Any], n: int) -> None:
        if not isinstance(row, dict) or row.get("sha256") != _entry_hash(row):
            raise CheckpointCorrupt(f"{self.path}:{n}: integrity hash mismatch")
        self.entries[row["key"]] = row

    @property
    def totals(self) -> tuple[float, int]:
        return (
            sum(float(e["charged_usd"]) for e in self.entries.values()),
            sum(int(e["requests"]) for e in self.entries.values()),
        )

    def append(self, entry: dict[str, Any]) -> None:
        entry = {**entry, "sha256": ""}
        entry["sha256"] = _entry_hash(entry)
        with self.path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        self.entries[entry["key"]] = entry


class CheckpointingProvider:
    """Wraps a live provider; replays completed calls from the checkpoint on resume.

    Successful replies and *charged* failures (timeouts, HTTP errors, malformed bodies)
    are checkpointed, so a resumed run never re-sends a request that was already sent.
    Failures that happen before anything is sent (missing API key, budget ceiling,
    emergency stop) are not checkpointed.
    """

    def __init__(self, inner: Provider, checkpoint: Checkpoint, guard: LiveGuard):
        self.inner = inner
        self.name = inner.name
        self.simulated = inner.simulated
        self.checkpoint = checkpoint
        self.guard = guard
        self.replayed = 0

    def complete(self, request: ProviderRequest) -> ProviderReply:
        key = f"{request.request_id}#{request.attempt}"
        done = self.checkpoint.entries.get(key)
        if done is not None:
            self.replayed += 1
            if done["kind"] == "reply":
                return ProviderReply.model_validate(done["reply"])
            err = done["error"]
            raise ProviderError(err["message"], retryable=err["retryable"], retry_after_s=None)
        spent0, req0 = self.guard.spent_usd, self.guard.requests
        try:
            reply = self.inner.complete(request)
        except ProviderError as exc:
            if self.guard.requests > req0:
                self.checkpoint.append(
                    {
                        "key": key,
                        "kind": "error",
                        "error": {"message": str(exc), "retryable": exc.retryable},
                        "charged_usd": self.guard.spent_usd - spent0,
                        "requests": self.guard.requests - req0,
                    }
                )
            raise
        self.checkpoint.append(
            {
                "key": key,
                "kind": "reply",
                "reply": reply.model_dump(),
                "charged_usd": self.guard.spent_usd - spent0,
                "requests": self.guard.requests - req0,
            }
        )
        return reply


def _pilot_preflight(pilot: PilotConfig, cfg: dict[str, Any], today: date) -> dict[str, Any] | str:
    """Freshness of prices and sampling coverage for a pilot config: the freshness record, or a refusal."""
    missing = sorted(k for k in cfg["reviewers"] if k not in pilot.models)
    if missing:
        return f"reviewers without pilot sampling settings: {missing}"
    try:
        return check_price_freshness(pilot, today)
    except StalePrices as exc:
        return str(exc)


def _make_provider(
    key: str,
    m: LiveModelConfig,
    guard: LiveGuard,
    transport: Transport,
    env: Mapping[str, str],
    pilot: PilotConfig | None,
) -> LiveProvider:
    if pilot is not None:
        return PilotLiveProvider(m, guard, transport, env, sampling=pilot.models[key].sampling)
    return LiveProvider(m, guard, transport, env)


def _write_identity(run_dir: Path, identity: dict[str, Any]) -> None:
    tmp = run_dir / (IDENTITY_NAME + ".tmp")
    tmp.write_text(json.dumps(identity, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, run_dir / IDENTITY_NAME)


def run_live(
    a: argparse.Namespace,
    *,
    transport: Transport = urllib_transport,
    env: Mapping[str, str] | None = None,
    guard_factory: Any = None,
    today: date | None = None,
) -> int:
    """Start or resume a live run. ``transport``/``env``/``guard_factory`` exist for tests only.

    Return codes: 0 completed, 2 refused before starting, 3 stopped (budget or emergency
    stop; resumable).
    """
    env = os.environ if env is None else env
    assert_live_authorized(bool(a.authorize_live), env)
    cfg = load_config(Path(a.config))
    if cfg["mode"] != "live":
        raise ValueError('run_live requires a config with "mode": "live"')
    base = Path(a.config).resolve().parent.parent
    limits, models, rmap = _load_providers_file(Path(a.providers))
    missing = sorted({k for k in cfg["reviewers"] if k not in rmap or rmap[k] not in models})
    if missing:
        print(f"refusing to start: reviewers without a model in the providers file: {missing}")
        return 2
    pilot = parse_pilot(cfg)
    freshness: dict[str, Any] | None = None
    if pilot is not None:
        pre = _pilot_preflight(pilot, cfg, today or datetime.now(UTC).date())
        if isinstance(pre, str):
            print(f"refusing to start: {pre}")
            return 2
        freshness = pre
        plan = pilot_estimate(pilot, cfg, base, models, rmap, limits.max_cost_usd)
        planned, ceiling = plan["planned_usd_upper_bound"], plan["ceiling_usd"]
        print(f"pilot plan: {plan['planned_calls']} calls, ${planned:.2f} of ${ceiling:.2f}")
        if not plan["within_ceiling"]:
            print("refusing to start: pilot plan exceeds its ceiling")
            return 2
    est = cost_estimate(cfg, base, models, rmap)
    print(f"LIVE MODE. Estimated upper bound: {est['calls']} calls, ${est['usd_upper_bound']:.2f}")
    if est["unpriced_models"]:
        print(f"refusing to start: prices missing for {est['unpriced_models']}")
        return 2
    if est["usd_upper_bound"] > limits.max_cost_usd or est["calls"] > limits.max_requests:
        print("refusing to start: estimate exceeds configured limits")
        return 2
    identity = {
        "experiment_id": cfg["experiment_id"],
        "config_hash": config_hash(cfg),
        "providers_fingerprint": providers_fingerprint(limits, models, rmap),
        "test_transport": transport is not urllib_transport,
    }
    if a.resume:
        run_dir = Path(a.resume)
        if not run_dir.is_dir() or run_dir.parent.name != "live":
            raise ValueError("--resume must point at an existing results/live/<run_id> directory")
        if (run_dir / "manifest.json").exists():
            raise FileExistsError(f"{run_dir} is a completed run and cannot be resumed")
        try:
            prev = json.loads((run_dir / IDENTITY_NAME).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"{run_dir} has no readable {IDENTITY_NAME}; refusing to resume") from exc
        for k in ("experiment_id", "config_hash", "providers_fingerprint", "test_transport"):
            if prev.get(k) != identity[k]:
                raise ValueError(f"refusing to resume: {k} differs from the original run")
    else:
        rid = f"{cfg['experiment_id']}-live-{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{identity['config_hash'][:8]}"
        run_dir = create_run_dir(Path(a.output_root), "live", rid)
        _write_identity(run_dir, {**identity, "status": "created"})

    with RunLock(run_dir):
        checkpoint = Checkpoint(run_dir / CHECKPOINT_NAME)
        if checkpoint.discarded_partial_line:
            print("checkpoint: discarded one incomplete final line from an interrupted write")
        guard = (guard_factory or LiveGuard)(limits=limits, stop_file=run_dir / "STOP", env=env)
        guard.resume_from(*checkpoint.totals)
        restore = guard.install_signal_handler()
        inner = {key: _make_provider(key, models[rmap[key]], guard, transport, env, pilot) for key in cfg["reviewers"]}
        providers: dict[str, Provider] = {
            key: CheckpointingProvider(inner[key], checkpoint, guard) for key in cfg["reviewers"]
        }
        _write_identity(run_dir, {**identity, "status": "running"})
        try:
            run_experiment(
                Path(a.config),
                Path(a.output_root),
                base=base,
                providers=providers,
                run_dir=run_dir,
                max_retries=limits.max_retries,
                extra_manifest=lambda: {
                    "live_spent_usd_charged": round(guard.spent_usd, 6),
                    "live_requests_sent": guard.requests,
                    "test_transport": identity["test_transport"],
                    **(
                        {
                            "pilot_live": {
                                "price_freshness": freshness,
                                "request_log": {k: getattr(v, "request_log", []) for k, v in sorted(inner.items())},
                                "note": "requests replayed from a checkpoint on resume are not re-logged",
                            }
                        }
                        if pilot is not None
                        else {}
                    ),
                },
            )
        except (EmergencyStop, BudgetExceeded) as exc:
            _write_identity(run_dir, {**identity, "status": "stopped", "reason": str(exc)})
            print(
                f"stopped: {exc}. Resume with: oversight-lab run --config {a.config} --providers {a.providers} "
                f"--authorize-live --resume {run_dir}"
            )
            return 3
        except BaseException as exc:
            _write_identity(run_dir, {**identity, "status": "failed", "reason": repr(exc)})
            raise
        finally:
            restore()
        _write_identity(run_dir, {**identity, "status": "completed"})
    print(f"live run complete: {run_dir} (charged ${guard.spent_usd:.4f} in {guard.requests} requests)")
    return 0
