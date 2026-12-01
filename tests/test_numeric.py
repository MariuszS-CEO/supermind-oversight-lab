"""Cross-version numeric stability (Phase 1.1, priority 0).

Background: Python 3.12 changed ``sum()`` of floats to compensated summation. The Phase 1
pipeline computed ``round(sum(p) / n, 4)`` with ``p = 1.0 - confidence`` for reject votes, so
82 of 4,320 recorded ``p_correct`` values differed between Python 3.11 and 3.12.
"""

from __future__ import annotations

import itertools
from decimal import Decimal

import pytest

from oversight_lab.consensus import aggregate, hybrid_decision, mean_p_correct, p_correct_decimal
from oversight_lab.numeric import complement, dmean, dsum, qround, round_sum, to_decimal, to_probability
from oversight_lab.schemas import ReviewerResponse, VerifierResult


def r(verdict, conf=0.9, status="ok"):
    return ReviewerResponse(status=status, verdict=verdict, confidence=conf)


@pytest.mark.parametrize(
    ("value", "places", "expected"),
    [
        (0.83425, 4, 0.8342),  # tie, preceding digit even -> stays
        (0.83435, 4, 0.8344),  # tie, preceding digit odd -> rounds up to even
        (0.12345, 4, 0.1234),
        (0.12355, 4, 0.1236),
        (2.5, 0, 2.0),
        (3.5, 0, 4.0),
        (0.00005, 4, 0.0),
        (0.00015, 4, 0.0002),
        (1.0, 4, 1.0),
        (Decimal("0.834250000000000001"), 4, 0.8343),  # above the tie -> up
    ],
)
def test_round_half_even_boundaries(value, places, expected):
    assert qround(value, places) == expected


def test_float_inputs_go_through_shortest_repr_not_binary_expansion():
    # The binary value of 0.83425 is 0.83425000000000004707...; its shortest repr is "0.83425".
    assert Decimal.from_float(0.83425) != Decimal("0.83425")
    assert to_decimal(0.83425) == Decimal("0.83425")


def test_complement_is_exact_in_decimal():
    assert 1.0 - 0.564 == 0.43600000000000005  # the binary-float hazard itself
    assert complement(0.564) == Decimal("0.436")
    assert complement(Decimal("0.564")) == Decimal("0.436")
    assert to_probability(1.0 - 0.564) == Decimal("0.436")  # binary noise removed on input
    assert complement(0.0) == 1 and complement(1.0) == 0


def test_p_correct_of_single_votes():
    assert p_correct_decimal(r("accept", 0.921)) == Decimal("0.921")
    assert p_correct_decimal(r("reject", 0.564)) == Decimal("0.436")
    assert p_correct_decimal(r("abstain", 0.99)) is None
    assert p_correct_decimal(r(None, None, status="failure")) is None
    assert p_correct_decimal(r("accept", None)) is None


def test_regression_row_from_python_311_ci_failure():
    """The exact vote pattern that differed on Python 3.11 vs 3.12 in CI."""
    votes = [r("accept", 0.99), r("accept", 0.921), r("abstain", 0.99), r("accept", 0.99), r("reject", 0.564)]
    # Exact mean of 0.99, 0.921, 0.99, 0.436 is 0.83425: a tie, rounded half-even to 0.8342.
    assert dmean([Decimal("0.99"), Decimal("0.921"), Decimal("0.99"), Decimal("0.436")]) == Decimal("0.83425")
    assert aggregate(votes, "majority").p_correct == 0.8342
    assert mean_p_correct(votes) == 0.8342


def test_aggregation_is_order_independent():
    """Binary float sums depend on order; the decimal aggregate must not."""
    votes = [r("accept", 0.99), r("accept", 0.921), r("accept", 0.99), r("reject", 0.564), r("reject", 0.777)]
    results = {aggregate(list(p), "majority").p_correct for p in itertools.permutations(votes)}
    assert results == {qround(Decimal("3.56") / 5, 4)} == {0.712}


def test_stable_when_fed_binary_complement_as_a_confidence():
    a = mean_p_correct([r("accept", 0.99), r("accept", 0.921), r("accept", 0.99), r("accept", 1.0 - 0.564)])
    b = mean_p_correct([r("accept", 0.99), r("accept", 0.921), r("accept", 0.99), r("reject", 0.564)])
    assert a == b == 0.8342


def test_multi_reviewer_confidence_aggregation():
    votes = [r("accept", 0.8), r("reject", 0.7), r("accept", 0.65), r(None, None, status="invalid")]
    ag = aggregate(votes, "majority")
    assert ag.n_valid == 3 and ag.decision == "accept"
    assert ag.p_correct == qround((Decimal("0.8") + Decimal("0.3") + Decimal("0.65")) / 3, 4) == 0.5833


def test_confidence_weighted_exact_tie_is_abstain():
    # In binary floats 0.1 + 0.2 > 0.3, which would turn this exact tie into "accept".
    assert 0.1 + 0.2 - 0.3 > 0
    votes = [r("accept", 0.1), r("accept", 0.2), r("reject", 0.3)]
    assert aggregate(votes, "confidence_weighted").decision == "abstain"
    assert aggregate([r("accept", 0.61), r("reject", 0.6)], "confidence_weighted").decision == "accept"
    assert aggregate([r("accept", 0.6), r("reject", 0.61)], "confidence_weighted").decision == "reject"


def test_hybrid_p_correct_uses_decimal_rounding():
    vr = VerifierResult(verdict="accept", checks=[], claims_total=1, claims_checked=1)
    assert hybrid_decision(vr, r("reject", 0.56435)).p_correct == qround(Decimal("0.43565"), 4) == 0.4356


def test_recorded_sums():
    assert round_sum([0.1] * 10, 6) == 1.0
    assert round_sum([1.25e-06, 2.5e-06, 3.75e-06], 8) == 7.5e-06
    assert round_sum([1800.15, 1200.25], 1) == 3000.4  # exact 3000.40
    assert dsum([]) == 0 and dmean([]) is None


def test_invalid_numeric_inputs_rejected():
    with pytest.raises(ValueError):
        to_decimal(float("nan"))
    with pytest.raises(ValueError):
        to_decimal(float("inf"))
    with pytest.raises(TypeError):
        to_decimal(True)
    with pytest.raises(ValueError):
        to_probability(1.2)
    assert to_decimal(3) == 3 and to_decimal("0.5") == Decimal("0.5")
