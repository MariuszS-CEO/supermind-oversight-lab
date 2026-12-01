"""Version-independent decimal arithmetic for values written to experimental records.

Why this exists: Python 3.12 changed the built-in ``sum()`` of floats to use compensated
summation, so ``sum(floats) / n`` can differ in the last binary digit between Python 3.11
and 3.12+. When such a mean lies on a rounding boundary (for example 0.83425), ``round()``
then gives a different fourth decimal on different interpreters. That is what made the
committed mock run fail to reproduce on Python 3.11 in Phase 1.

Rules used for every recorded aggregate of recorded floats:

1. Convert each input float to :class:`~decimal.Decimal` through ``repr`` (the shortest
   string that round-trips; identical on every supported CPython), *before* any
   arithmetic. Complements such as ``1 - c`` are computed in decimal, never in binary.
2. Normalise probabilities to :data:`PROB_PLACES` decimal places on input. This removes
   binary representation noise such as ``1.0 - 0.564 == 0.43600000000000005`` while
   keeping far more precision than any reviewer reports.
3. Sum and divide in decimal with a fixed context, then quantize with
   ``ROUND_HALF_EVEN`` to the recorded number of places.

Integer ratios (``k / n``) are produced by a single correctly rounded IEEE division and
are already identical on every interpreter, so they are not routed through here.
"""

from __future__ import annotations

from collections.abc import Iterable
from decimal import ROUND_HALF_EVEN, Context, Decimal

PROB_PLACES = 6
_CTX = Context(prec=34, rounding=ROUND_HALF_EVEN)


def to_decimal(value: float | int | str | Decimal, places: int | None = None) -> Decimal:
    """Exact decimal for a recorded value; optionally normalised to ``places`` decimals."""
    if isinstance(value, Decimal):
        d = value
    elif isinstance(value, bool):
        raise TypeError("booleans are not numeric record values")
    elif isinstance(value, int):
        d = Decimal(value)
    elif isinstance(value, float):
        d = Decimal(repr(value))
    else:
        d = Decimal(value)
    if not d.is_finite():
        raise ValueError(f"non-finite value {value!r}")
    return d if places is None else d.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_EVEN, context=_CTX)


def to_probability(value: float | Decimal) -> Decimal:
    """Decimal probability in [0, 1], normalised to :data:`PROB_PLACES` places."""
    d = to_decimal(value, PROB_PLACES)
    if d < 0 or d > 1:
        raise ValueError(f"probability out of range: {value!r}")
    return d


def complement(p: float | Decimal) -> Decimal:
    """``1 - p`` computed in decimal (never ``1.0 - p`` in binary floating point)."""
    return _CTX.subtract(Decimal(1), to_probability(p))


def dsum(values: Iterable[float | int | Decimal]) -> Decimal:
    total = Decimal(0)
    for v in values:
        total = _CTX.add(total, to_decimal(v))
    return total


def dmean(values: Iterable[float | int | Decimal]) -> Decimal | None:
    vals = [to_decimal(v) for v in values]
    if not vals:
        return None
    return _CTX.divide(dsum(vals), Decimal(len(vals)))


def qround(value: float | int | Decimal, places: int) -> float:
    """Round half-even to ``places`` decimals in decimal arithmetic and return a float."""
    return float(to_decimal(value, places))


def round_sum(values: Iterable[float | int | Decimal], places: int) -> float:
    return qround(dsum(values), places)
