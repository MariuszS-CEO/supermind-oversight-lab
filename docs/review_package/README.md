# Independent methodological review package (Phase 1.3)

Research direction and proposed frameworks: Mariusz Swita.
Copyright (c) 2026 Mariusz Swita. All rights reserved. No license has been granted.

**Status: prepared, not submitted.** This package has not been sent to any person, organisation
or model. Who receives it and through which channel is founder decision **F13**. Sending it to an
automated reviewer would itself be a live call and a disclosure, and is not authorised.

## What the project is

Supermind Oversight Lab is an experimental platform for studying the reliability and
independence of AI-assisted oversight, including the proposed Intelligence Dependency Threshold
(IDT) and Oversight Independence Margin (OIM) frameworks. These are proposed research constructs,
not validated theories. **Every reviewer result in the repository is SIMULATED** (mock
reviewers); no live model has been called, no human annotation exists, and no confirmatory
dataset exists. Branch `phase-1.3` (version 0.3.0), not merged into `main`.

## Documents to review (all paths relative to the repository root)

| Topic | Document | Status |
|---|---|---|
| Draft confirmatory protocol (H1–H3) | [docs/confirmatory_protocol_draft.md](../confirmatory_protocol_draft.md) | DRAFT, PROPOSED |
| Updated power analysis | [docs/power_analysis_phase1_3.md](../power_analysis_phase1_3.md) | generated; SIMULATED calibration |
| Leakage audit of generator 3.0.0, look 1 | [docs/phase1_3_leakage_audit_look1.md](../phase1_3_leakage_audit_look1.md) | completed; pooled decision not pass |
| Leakage audit pre-registration | [docs/specs/leakage_audit_preregistration.md](../specs/leakage_audit_preregistration.md) | frozen at `d9918a1`; margins PROPOSED (F5) |
| Dataset 0.3 development specification | [docs/specs/dataset_0_3_development_spec.md](../specs/dataset_0_3_development_spec.md) | frozen; PROPOSED |
| Human annotation protocol | [docs/specs/human_annotation_protocol.md](../specs/human_annotation_protocol.md) | frozen; no reviewer recruited |
| Correlated-failure measurement | [docs/specs/correlated_failure_spec.md](../specs/correlated_failure_spec.md) | frozen |
| Outcome and escalation schema | [docs/specs/outcome_and_escalation_schema.md](../specs/outcome_and_escalation_schema.md) | frozen |
| Verifier coverage matrix | [docs/verifier_coverage_matrix.md](../verifier_coverage_matrix.md) | generated from code |
| Live-pilot proposal | [docs/live_pilot_proposal.md](../live_pilot_proposal.md) | PREPARATION ONLY, NOT AUTHORIZED |
| Limitations register | [LIMITATIONS.md](../../LIMITATIONS.md) | current |
| Founder decision register | [docs/founder_decision_register.md](../founder_decision_register.md) | current |
| Reproducibility and CI report | [docs/phase1_3_reproducibility_ci_report.md](../phase1_3_reproducibility_ci_report.md) | current |
| Phase 1.3 completion report | [docs/phase1_3_completion_report.md](../phase1_3_completion_report.md) | current |
| Phase 1.2 report and errata | [docs/phase1_2_report.md](../phase1_2_report.md), [docs/phase1_2_errata.md](../phase1_2_errata.md) | historical |

## Questions for reviewers

### Leakage and dataset validity
1. Look 1 returned "not pass" because one cross-generator test was inconclusive, while every
   evidence-blind family passed the pooled equivalence rule. Is the pooled rule (every test must
   pass) the right gate, and is ±0.05 AUC an appropriate margin for a dataset of this kind?
2. `all_linear` and `length_format` pass the equivalence rule although their 95% CIs exclude 0.5.
   Should a signal smaller than the margin but different from 0.5 block confirmatory use?
3. Both combined classifiers fail in logical reasoning, and the corruption mechanism is
   predictable far above chance from surface features. What generator changes would you expect
   to remove these signals without creating new ones?
4. Is the balance-preserving null an adequate test of the "CV AUC below 0.5" phenomenon?
5. Which adversaries are missing (for example an evidence-blind language-model probe, embeddings)?

### Design of the confirmatory study
6. H1 compares a mixed-family ensemble with the mean of same-family ensembles of equal size. Does
   this isolate diversity from ability? Is the model family the right unit, and how should family
   independence be treated?
7. H2's "independent evidence" is a second rendering of the same scenario. Is the length-matched
   control enough to separate evidence source from evidence volume?
8. H3 uses a weighted loss whose weights are not yet set. Is a single-component primary with a
   guardrail preferable?
9. Is the case-level paired analysis with pair-cluster bootstrap and sign-flip test, plus a
   mixed-effects sensitivity analysis, appropriate for T repeated trials and matched twins? How
   should response reuse across conditions be handled?
10. Are the missing-data rules (invalid, abstention and escalation as non-detection in the
    primary analysis) defensible?
11. Is 10 percentage points a sensible minimum meaningful effect, and is N-as-a-table until a
    pilot measures variance acceptable for preregistration?

### Pilot, human validation and integrity
12. Is the recommended pilot (four mid-tier families, 120 development cases, 3 trials) the
    smallest design that can estimate between- and within-case variance?
13. Is the human annotation sample (240 items, 2 reviewers each) adequate to bound label error
    and estimate agreement?
14. Which channels for hidden-label leakage (prompts, logs, paths, identifiers, ordering, tool
    responses, request metadata, dashboard exports, error messages, caches) are not covered by the
    integrity tests?
15. Public labels: what contamination checks should future live runs include?

Reviewers are asked not to treat any SIMULATED number as evidence about AI models.
