"""Run directories, hashing, manifests and the SQLite audit index.

Completed runs are immutable: a run directory is created exclusively and the code
refuses to write into an existing one. Mock runs live under ``results/mock/`` and live
runs under ``results/live/``, so a live run can never overwrite the checked-in
simulated run.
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


def load_run(run_dir: Path) -> dict[str, Any]:
    """Load a completed run for reporting or the dashboard."""
    run_dir = Path(run_dir)
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    return {
        "run_dir": run_dir,
        "manifest": manifest,
        "simulated": bool(manifest.get("simulated", True)),
        "records": read_jsonl(run_dir / "reviewer_records.jsonl"),
        "decisions": read_jsonl(run_dir / "decisions.jsonl"),
        "metrics": json.loads((run_dir / "metrics.json").read_text(encoding="utf-8")),
        "statistics": json.loads((run_dir / "statistics.json").read_text(encoding="utf-8")),
    }


def find_runs(root: Path) -> list[Path]:
    return sorted(p.parent for p in Path(root).glob("*/*/manifest.json"))
