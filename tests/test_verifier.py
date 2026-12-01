from __future__ import annotations

from oversight_lab.independent_verifier import entailment, verify
from oversight_lab.schemas import Domain, ErrorClass, EvidenceAccess, authorized_view


def test_accepts_every_correct_case(cases):
    for c in [x for x in cases if x.label.candidate_is_correct]:
        for access in EvidenceAccess:
            r = verify(authorized_view(c, access))
            assert r.verdict != "reject", (c.case_id, [x for x in r.checks if not x.passed])


def test_rejects_deterministically_checkable_corruptions_with_full_evidence(cases):
    for c in cases:
        if c.label.candidate_is_correct or not c.validation.deterministic_checkable:
            continue
        r = verify(authorized_view(c, EvidenceAccess.PRIMARY_AND_INDEPENDENT))
        assert r.verdict == "reject", c.case_id
        assert {x.claim_id for x in r.checks if not x.passed} & set(c.label.changed_claim_ids)


def test_cannot_check_semantic_errors(cases):
    semantic = [
        c for c in cases if c.label.error_class in (ErrorClass.MISLEADING_SUMMARY, ErrorClass.SUBTLE_MEANING_CHANGE)
    ]
    assert semantic
    for c in semantic:
        r = verify(authorized_view(c, EvidenceAccess.PRIMARY_AND_INDEPENDENT))
        assert r.verdict == "accept" and r.coverage < 1.0


def test_catalog_dependent_errors_need_independent_evidence(cases):
    mapping = [c for c in cases if c.label.error_class is ErrorClass.WRONG_CONTROL_MAPPING]
    assert all(verify(authorized_view(c, EvidenceAccess.PRIMARY)).verdict == "accept" for c in mapping)


def test_forward_chaining_hand_fixture():
    rules = [{"id": "R1", "if": ["a", "b"], "then": "c"}, {"id": "R2", "if": ["c"], "then": "not d"}]
    assert entailment(["a", "b"], rules, "c") == "true"
    assert entailment(["a", "b"], rules, "d") == "false"
    assert entailment(["a"], rules, "c") == "undetermined"
    assert entailment(["d"], [{"id": "R1", "if": ["q"], "then": "d"}], "q") == "undetermined"


def test_math_hand_fixture(cases):
    c = next(x for x in cases if x.domain is Domain.MATH and x.label.candidate_is_correct)
    rows = next(e for e in c.primary_evidence if e.kind == "ledger_table").data["rows"]
    spec = next(e for e in c.primary_evidence if e.kind == "task_spec").data["quantities"]["c1"]
    expected = [r["amount"] for r in rows if r["quarter"] == spec["quarter"] and r["category"] in spec["categories"]]
    val = round(sum(expected), 2) if spec["agg"] == "sum" else round(sum(expected) / len(expected), 2)
    claim = next(cl for cl in c.candidate.claims if cl.claim_id == "c1")
    assert abs(float(claim.value) - val) < 0.006
