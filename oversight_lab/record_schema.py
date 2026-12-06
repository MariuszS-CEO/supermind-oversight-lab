"""Validation of Phase 1.3 records against ``docs/specs/outcome_records.schema.json``.

A small validator for the JSON Schema keywords that the frozen schema uses (``type``, ``enum``,
``const``, ``required``, ``properties``, ``additionalProperties``, ``minimum``, ``maximum``,
``allOf``, ``if``/``then`` and ``format: date-time``). It avoids a new dependency; any other
keyword in the schema raises, so the validator cannot silently ignore a constraint.

Research direction and proposed frameworks: Mariusz Swita. Copyright (c) 2026 Mariusz Swita.
"""

from __future__ import annotations

import json
from datetime import datetime
from functools import lru_cache
from typing import Any

from .spec_p13 import REPO_ROOT

SCHEMA_PATH = REPO_ROOT / "docs" / "specs" / "outcome_records.schema.json"
KNOWN = {
    "type",
    "enum",
    "const",
    "required",
    "properties",
    "additionalProperties",
    "minimum",
    "maximum",
    "allOf",
    "if",
    "then",
    "format",
    "description",
    "title",
}
TYPES: dict[str, tuple[type, ...]] = {
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
    "object": (dict,),
    "array": (list,),
    "null": (type(None),),
}


class SchemaError(ValueError):
    """A record does not satisfy the schema (or the schema uses an unsupported keyword)."""


@lru_cache(maxsize=1)
def schema() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    return data


def _type_ok(value: Any, name: str) -> bool:
    if name in ("integer", "number") and isinstance(value, bool):
        return False
    return isinstance(value, TYPES[name])


def errors(value: Any, sch: dict[str, Any], path: str = "$") -> list[str]:
    unknown = set(sch) - KNOWN
    if unknown:
        raise SchemaError(f"{path}: unsupported schema keywords {sorted(unknown)}")
    out: list[str] = []
    if "type" in sch:
        names = sch["type"] if isinstance(sch["type"], list) else [sch["type"]]
        if not any(_type_ok(value, n) for n in names):
            return [f"{path}: expected {names}, got {type(value).__name__}"]
    if "enum" in sch and value not in sch["enum"]:
        out.append(f"{path}: {value!r} not in {sch['enum']}")
    if "const" in sch and value != sch["const"]:
        out.append(f"{path}: {value!r} != {sch['const']!r}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in sch and value < sch["minimum"]:
            out.append(f"{path}: {value} < {sch['minimum']}")
        if "maximum" in sch and value > sch["maximum"]:
            out.append(f"{path}: {value} > {sch['maximum']}")
    if sch.get("format") == "date-time" and isinstance(value, str):
        try:
            if datetime.fromisoformat(value).tzinfo is None:
                out.append(f"{path}: timestamp has no UTC offset")
        except ValueError:
            out.append(f"{path}: not an ISO 8601 timestamp")
    if isinstance(value, dict):
        for k in sch.get("required", []):
            if k not in value:
                out.append(f"{path}: missing required {k!r}")
        props = sch.get("properties", {})
        for k, v in value.items():
            if k in props:
                out += errors(v, props[k], f"{path}.{k}")
            elif sch.get("additionalProperties") is False:
                out.append(f"{path}: unexpected property {k!r}")
    for sub in sch.get("allOf", []):
        out += errors(value, sub, path)
    if "if" in sch and not errors(value, sch["if"], path) and "then" in sch:
        out += errors(value, sch["then"], path)
    return out


def validate(record: dict[str, Any], definition: str) -> dict[str, Any]:
    """Raise :class:`SchemaError` unless ``record`` satisfies ``$defs/<definition>``."""
    errs = errors(record, schema()["$defs"][definition])
    if errs:
        raise SchemaError(f"{definition}: " + "; ".join(errs))
    return record
