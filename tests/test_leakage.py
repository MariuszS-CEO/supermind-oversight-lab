"""Reviewers must never receive ground truth or corruption metadata."""

from __future__ import annotations

import json

from oversight_lab.reviewers import render_user_prompt
from oversight_lab.schemas import FORBIDDEN_VIEW_FIELDS, REVIEWER_VIEW_FIELDS, EvidenceAccess, authorized_view


def test_view_has_no_forbidden_fields():
    assert not (REVIEWER_VIEW_FIELDS & FORBIDDEN_VIEW_FIELDS)


def test_views_contain_no_labels(cases):
    for c in cases:
        for access in EvidenceAccess:
            v = authorized_view(c, access)
            blob = v.model_dump_json()
            for key in (
                "candidate_is_correct",
                "error_class",
                "injection_note",
                "changed_claim_ids",
                "ground_truth",
                "error_severity",
                "detectability",
            ):
                assert key not in blob
            if not c.label.candidate_is_correct:
                assert c.label.injection_note not in blob


def test_primary_view_excludes_independent_evidence(cases):
    for c in cases:
        prim = {e.evidence_id for e in authorized_view(c, EvidenceAccess.PRIMARY).evidence}
        full = {e.evidence_id for e in authorized_view(c, EvidenceAccess.PRIMARY_AND_INDEPENDENT).evidence}
        indep = {e.evidence_id for e in c.independent_evidence}
        assert not (prim & indep) and indep <= full


def test_prompt_uses_only_view(cases):
    c = next(x for x in cases if not x.label.candidate_is_correct)
    prompt = render_user_prompt(authorized_view(c, EvidenceAccess.PRIMARY))
    assert c.label.injection_note not in prompt
    assert json.dumps(c.label.model_dump(mode="json")) not in prompt
