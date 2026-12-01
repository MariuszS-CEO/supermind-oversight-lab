"""Run directories, hashing, manifests and the SQLite audit index.

Three different guarantees, which must not be confused (see docs/reproducibility.md):

1. *Overwrite protection* (a process guard): a run directory is created with
   ``mkdir(exist_ok=False)`` and artifacts are opened in exclusive-create mode, so this
   code refuses to write into a completed run. Anyone with file access can still edit
   or delete files.
2. *Integrity verification*: the manifest records SHA-256 hashes of the four
   deterministic artifacts; :func:`verify_content_hashes` and ``oversight-lab
   reproduce`` detect accidental or deliberate changes *if* the manifest itself is
   trusted.
3. *Tamper-proof storage*: **not provided.** Local disks and Git history can be
   rewritten, including the manifest. Nothing here is signed or externally anchored.

Mock runs live under ``results/mock/`` and live runs under ``results/live/``, so a live
run can never overwrite the checked-in simulated run.
"""

from __future__ import annotations

import hashlib
import json
import platform
import sqlite3
import subprocess
from collections.abc import Iterable
from importlib import metadata
from pathlib import Path
from typing import Any

PACKAGE_DIR = Path(__file__).resolve().parent
TRACKED_DEPENDENCIES = ("pydantic", "numpy", "pandas", "scipy", "scikit-learn", "matplotlib", "plotly")
DETERMINISTIC_ARTIFACTS = ("reviewer_records.jsonl", "decisions.jsonl", "metrics.json", "statistics.json")


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def config_hash(config: dict[str, Any]) -> str:
    return sha256_bytes(canonical_json(config).encode())


def source_tree_hash() -> str:
    h = hashlib.sha256()
    for p in sorted(PACKAGE_DIR.rglob("*.py")):
        h.update(p.relative_to(PACKAGE_DIR).as_posix().encode())
        h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=PACKAGE_DIR, capture_output=True, text=True, timeout=5, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return "unavailable"
    return out.stdout.strip() if out.returncode == 0 else "not-a-git-checkout"


def dependency_versions() -> dict[str, str]:
    out = {"python": platform.python_version()}
    for name in TRACKED_DEPENDENCIES:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = "not-installed"
    return out


def create_run_dir(root: Path, mode: str, run_id: str) -> Path:
    if mode not in ("mock", "live"):
        raise ValueError("mode must be 'mock' or 'live'")
    d = root / mode / run_id
    d.parent.mkdir(parents=True, exist_ok=True)
    d.mkdir(exist_ok=False)  # never overwrite an existing run
    return d


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(canonical_json(r) + "\n")


def write_json(path: Path, obj: Any, *, exclusive: bool = True) -> None:
    mode = "x" if exclusive else "w"
    with path.open(mode, encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=True) + "\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def content_hashes(run_dir: Path) -> dict[str, str]:
    return {name: sha256_file(run_dir / name) for name in DETERMINISTIC_ARTIFACTS if (run_dir / name).exists()}


def build_sqlite_index(run_dir: Path) -> Path:
    """Index records and decisions into ``audit.sqlite`` for ad-hoc SQL inspection."""
    db = run_dir / "audit.sqlite"
    if db.exists():
        db.unlink()
    con = sqlite3.connect(db)
    try:
        for table, fname in (("reviewer_records", "reviewer_records.jsonl"), ("decisions", "decisions.jsonl")):
            rows = read_jsonl(run_dir / fname)
            if not rows:
                continue
            cols = sorted({k for r in rows for k in r})
            con.execute(f"CREATE TABLE {table} ({', '.join(f'{c!r} TEXT' for c in cols)})")
            con.executemany(
                f"INSERT INTO {table} VALUES ({', '.join('?' for _ in cols)})",
                [
                    [
                        r.get(c) if isinstance(r.get(c), str | int | float | type(None)) else canonical_json(r.get(c))
                        for c in cols
                    ]
                    for r in rows
                ],
            )
        manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
        con.execute("CREATE TABLE manifest (key TEXT, value TEXT)")
        con.executemany(
            "INSERT INTO manifest VALUES (?, ?)", [(k, canonical_json(v)) for k, v in sorted(manifest.items())]
        )
        con.commit()
    finally:
        con.close()
    return db


class RunNotLoadable(Exception):
    """A run directory is missing, incomplete, failed or unreadable; it must not be shown as a result."""

    def __init__(self, run_dir: Path, state: str, problems: list[str]):
        super().__init__(f"{run_dir}: {state}: {'; '.join(problems)}")
        self.run_dir = run_dir
        self.state = state
        self.problems = problems


REQUIRED_ARTIFACTS = ("manifest.json", *DETERMINISTIC_ARTIFACTS)


def run_state(run_dir: Path) -> tuple[str, list[str]]:
    """Classify a run directory as ``completed``, ``incomplete``, ``failed`` or ``missing``.

    Only ``completed`` runs (manifest with ``status == "completed"`` and every artifact
    present and parseable) may be reported or displayed as results.
    """
    run_dir = Path(run_dir)
    if not run_dir.is_dir():
        return "missing", ["run directory does not exist"]
    problems = [f"{n} missing" for n in REQUIRED_ARTIFACTS if not (run_dir / n).exists()]
    if "manifest.json missing" in problems:
        has_ckpt = (run_dir / "checkpoint.jsonl").exists()
        return "incomplete", problems + (["live checkpoint present: run was stopped or crashed"] if has_ckpt else [])
    try:
        manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return "failed", [*problems, f"manifest.json unreadable: {exc}"]
    status = manifest.get("status")
    if status != "completed":
        return ("failed" if status == "failed" else "incomplete"), [*problems, f"manifest status is {status!r}"]
    for name in DETERMINISTIC_ARTIFACTS:
        p = run_dir / name
        if not p.exists():
            continue
        try:
            read_jsonl(p) if name.endswith(".jsonl") else json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            problems.append(f"{name} unreadable: {exc}")
    return ("completed" if not problems else "failed"), problems


def simulation_evidence(manifest: dict[str, Any], records: list[dict[str, Any]]) -> list[str]:
    """Reasons to treat a run as simulated. Any single reason is sufficient.

    The manifest's own ``simulated`` flag is *not* trusted on its own: a run is simulated
    if its mode is ``mock``, if any provider in the manifest is simulated or is the mock
    provider, or if any reviewer record says it is simulated or came from the mock provider.
    """
    reasons = []
    if manifest.get("simulated", True) is not False:
        reasons.append("manifest marks the run as simulated (or does not say)")
    if manifest.get("mode") != "live":
        reasons.append(f"mode is {manifest.get('mode')!r}, not 'live'")
    if manifest.get("label") != "LIVE":
        reasons.append(f"label is {manifest.get('label')!r}")
    for prov in manifest.get("providers", []):
        if len(prov) >= 4 and (prov[3] or prov[1] == "mock"):
            reasons.append(f"provider {prov[1]}/{prov[2]} is simulated")
            break
    for r in records:
        if r.get("reviewer_index", 0) >= 0 and (r.get("simulated", True) or r.get("provider") == "mock"):
            reasons.append(f"reviewer record {r.get('request_id')} is simulated")
            break
    return reasons


def verify_content_hashes(run_dir: Path, manifest: dict[str, Any]) -> dict[str, bool]:
    """Integrity check: recompute artifact hashes and compare with the manifest (not tamper-proofing)."""
    recorded = manifest.get("content_hashes", {})
    actual = content_hashes(run_dir)
    return {name: recorded.get(name) == actual.get(name) for name in sorted(set(recorded) | set(actual))}


def load_run(run_dir: Path) -> dict[str, Any]:
    """Load a *completed* run for reporting or the dashboard. Raises :class:`RunNotLoadable` otherwise."""
    run_dir = Path(run_dir)
    state, problems = run_state(run_dir)
    if state != "completed":
        raise RunNotLoadable(run_dir, state, problems)
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    records = read_jsonl(run_dir / "reviewer_records.jsonl")
    reasons = simulation_evidence(manifest, records)
    integrity = verify_content_hashes(run_dir, manifest)
    return {
        "run_dir": run_dir,
        "manifest": manifest,
        "simulated": bool(reasons),
        "simulation_reasons": reasons,
        "integrity": integrity,
        "integrity_ok": bool(integrity) and all(integrity.values()),
        "records": records,
        "decisions": read_jsonl(run_dir / "decisions.jsonl"),
        "metrics": json.loads((run_dir / "metrics.json").read_text(encoding="utf-8")),
        "statistics": json.loads((run_dir / "statistics.json").read_text(encoding="utf-8")),
    }


def find_runs(root: Path, include_unfinished: bool = False) -> list[Path]:
    """Run directories under ``root/<mode>/``. By default only those with a manifest."""
    root = Path(root)
    if include_unfinished:
        return sorted(p for p in root.glob("*/*") if p.is_dir() and p.parent.name in ("mock", "live"))
    return sorted(p.parent for p in root.glob("*/*/manifest.json"))
