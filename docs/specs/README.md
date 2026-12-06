# Phase 1.3 P1 specifications (PROPOSED, written before any Phase 1.3 data exists)

**Research direction and proposed frameworks: Mariusz Swita.**
Supermind Oversight Lab — Independent Research Initiative.
Copyright (c) 2026 Mariusz Swita. No license has been granted; see [COPYRIGHT](../../COPYRIGHT).

These documents are step **P1** of the approved Phase 1.3 plan: the specifications are written and
frozen **before** any generator 3.0.0 code, any Dataset 0.3 case, any audit pool or any annotation
exists. They are specifications only:

* **No data was generated** for them. Dataset 0.3 does not exist yet; its confirmatory split is
  specified here but is **not generated** and must not be generated in Phase 1.3.
* No generator, audit, annotation interface or verifier 1.1.0 code is part of P1 (that is step P2).
* No live or paid API call, no human-subject activity and no recruitment is authorised.
* Nothing here is merged into `main`.

## Status labels used in these files

| Label | Meaning |
|---|---|
| **VERIFIED** | Checked in this repository by running code or reading committed records; the check is named |
| **SIMULATED** | Produced by the deterministic mock simulator; says nothing about real models |
| **PROPOSED** | A design choice written down for founder review; not yet implemented or tested |
| **UNRESOLVED** | Needs a founder decision or an external resource before it can be acted on |

## Documents

| Workstream | Document | Machine-readable part |
|---|---|---|
| W2 Dataset 0.3 development specification | [dataset_0_3_development_spec.md](dataset_0_3_development_spec.md) | `dataset_0_3` in [phase1_3_p1_spec.json](phase1_3_p1_spec.json) |
| W3 Leakage audit pre-registration (working margins, seeds, look counter) | [leakage_audit_preregistration.md](leakage_audit_preregistration.md) | `leakage_audit` and `seed_registry` in [phase1_3_p1_spec.json](phase1_3_p1_spec.json) |
| W4 Human annotation protocol (protocol and instructions only) | [human_annotation_protocol.md](human_annotation_protocol.md) | `annotation_record` in [outcome_records.schema.json](outcome_records.schema.json) |
| W5 Verifier coverage matrix specification | [verifier_coverage_matrix_spec.md](verifier_coverage_matrix_spec.md) | `verifier` in [phase1_3_p1_spec.json](phase1_3_p1_spec.json) |
| W6 Correlated-failure measurement specification | [correlated_failure_spec.md](correlated_failure_spec.md) | — |
| W8/W9 Outcome and escalation schema | [outcome_and_escalation_schema.md](outcome_and_escalation_schema.md) | [outcome_records.schema.json](outcome_records.schema.json) |
| W7 Proposed H1–H3 formulations (notes only) | [proposed_hypotheses_notes.md](proposed_hypotheses_notes.md) | — |

The plan places the confirmatory protocol (W7) in step P4. The H1–H3 note is therefore a short
record of the **PROPOSED** formulations only, pending F8 and F12; it is not a protocol, fixes no
sample size and cannot be executed.

## Founder decisions these specifications depend on

All are **UNRESOLVED** unless the founder has recorded otherwise: F5 (leakage margins — the values
in the pre-registration are working margins from the approved plan and may be revised before P3),
F6 (confirmatory seed procedure), F8 (loss weights), F9/F10 (reviewers, ethics route), F11
(non-public annotation split), F12 (hypotheses). Gates G1 (human validation) and G2 (ethics) stay
**UNRESOLVED**.

## Freeze

These files are the P1 specification freeze on branch `phase-1.3`, committed before any P2 code.
This text does not claim a CI result for that commit.
`tests/test_phase13_specs.py` checks that the machine-readable file is internally consistent,
that the declared seeds have never been used, and that no confirmatory freeze marker or
Dataset 0.3 data exists.
