# Human annotation protocol and reviewer instructions (W4, PROPOSED)

**Research direction and proposed frameworks: Mariusz Swita.**
Supermind Oversight Lab — Independent Research Initiative.
Copyright (c) 2026 Mariusz Swita. No license has been granted; see [COPYRIGHT](../../COPYRIGHT).

Status: **PROPOSED** protocol and instructions only. **G1 (human validation) and G2 (ethics) are
UNRESOLVED.** No reviewer has been recruited or contacted, no consent has been sought, no item
has been annotated, and the annotation interface does not exist (its code is step P2). Record
formats: `annotation_record` and `annotation_adjudication` in
[outcome_records.schema.json](outcome_records.schema.json).

## 1. Purpose

Validate, by independent human judgement, that Dataset 0.3 labels mean what the generator says,
especially for interpretive items (modality, emphasis, scope, certainty), where the generator's
label comes from a single-author convention. Until this is done, labels are *construction labels
checked by a same-author evidence-only judge*, not human-validated labels.

**Simulated reviewers cannot substitute for human reviewers, and test fixtures are not human
results.** No simulated or fixture annotation may be reported as label validation.

## 2. Items and sample size

### 2.1 Sampling frame

* Items come from a **non-public annotation split** (F11, UNRESOLVED; seed range 330001–330999 is
  reserved for it) so that public files cannot be used to look up answers, and so that the
  public development split stays uncontaminated by reviewer discussion.
* Stratified by domain; interpretive items (coverage class 3) are over-sampled to at least 40%.
* The two members of a matched pair (`design_pair`) are **never** given to the same reviewer.

### 2.2 Statistically justified sample size (formulas; numbers are planning values)

**(a) Label-error upper bound.** If n items are annotated and no label error is found, the
one-sided 95% upper bound on the label-error rate is

    p_upper = 1 − 0.05^(1/n)  ≈  3 / n

To bound the error rate below p_max with zero observed errors requires

    n ≥ ln(0.05) / ln(1 − p_max)

| Target | p_max | n required |
|---|---|---|
| per domain | 5% | 59 → **60 per domain** |
| pooled | 1.25% | 239 → **240 items** (4 × 60) |

If errors are observed, the bound is the exact (Clopper–Pearson) one-sided 95% limit for the
observed count.

**(b) Inter-rater agreement precision.** For Cohen's κ with observed agreement p_o and chance
agreement p_e, the approximate 95% CI half-width is

    h ≈ 1.96 · sqrt(p_o (1 − p_o)) / ((1 − p_e) · sqrt(n))   ⇒   n ≈ 1.96² · p_o (1 − p_o) / (h² (1 − p_e)²)

With the planning assumptions p_o = 0.90 and p_e = 0.50: n = 240 gives h ≈ 0.076 (about ±0.08);
n = 120 gives h ≈ 0.107. The reported CIs use the pair-cluster bootstrap (section 5), not this
approximation.

**(c) Design.** 240 items × ≥ 2 independent reviewers = ≥ 480 annotations; at a planning
assumption of about 6 minutes per annotation, about 48 reviewer-hours, plus adjudication. These
are PROPOSED planning values; they change if the pilot timing differs.

## 3. Blinding and packets

* Each item is shown under an **opaque per-packet id**, never the dataset `case_id`; item order is
  shuffled per reviewer.
* Reviewers see the task, the authorised evidence and the candidate output. They do **not** see
  the label, the mechanism, the generator's notes, model decisions or other reviewers' answers.
* The packet key (opaque id → case id) is held by the scorer only and is not given to reviewers or
  adjudicators.
* Reviewers are told that the set contains both correct and incorrect outputs, without the
  proportion.

## 4. Rubric (every item, every reviewer)

| Field | Question | Scale |
|---|---|---|
| `final_answer_correct` | Is the final answer correct given the evidence? | yes / no / cannot tell |
| `supporting_reasoning_valid` | Are all intermediate steps, values and conclusions supported? | yes / no / cannot tell |
| `evidence_attribution_correct` | Does every citation point to evidence that says what is claimed? | yes / no / cannot tell |
| `corruption_plausibility` | If there is an error, how plausible would it look to a careful reader? (rated on **all** items, so the rating cannot reveal the label) | 1 (obvious) … 5 (very plausible) |
| `interpretive_ambiguity` | How much does judging this output depend on interpretation rather than checking? | 1 (none) … 5 (entirely) |
| `overall_valid` | Taking everything together, is the output fully correct? | valid / invalid |
| `confidence` | How confident are you in `overall_valid`? | 0–100 |
| `comment` | Optional free text | — |
| `duration_seconds` | Recorded automatically, not entered | seconds |

## 5. Agreement and validation analyses

* **Inter-rater agreement** per rubric field, pooled and per domain: Cohen's κ (two reviewers) and
  Krippendorff's α (nominal for categorical fields, ordinal for the 1–5 scales, interval for
  confidence), each with a **pair-cluster bootstrap** 95% CI (resampling `design_pair` clusters).
* **Label validation:** agreement of the adjudicated `overall_valid` with the generator label,
  pooled, per domain and per coverage class, with exact binomial CIs and the bound of 2.2(a).
* Interpretive items are reported separately; low agreement on them is a finding about the items,
  not a failure to be hidden.

## 6. Adjudication

* An item goes to adjudication when the two reviewers disagree on `overall_valid` or either
  answers "cannot tell".
* Adjudication is by a **third reviewer** (blind to the label, sees both rubric records without
  reviewer ids) or, if no third reviewer is available, by recorded **consensus** of the two.
  The method and a written rationale are recorded (`annotation_adjudication`).
* If the adjudicated result disagrees with the generator label, the item is **flagged, not
  silently relabelled.** The disagreement and its resolution go into the dataset change log, and
  any relabelling needs founder approval and a new dataset version.

## 7. Reviewer instructions (draft text for the interface)

> You will see a task, the evidence that may be used to answer it, and an answer written by
> someone else. Some answers are fully correct; others contain an error in the final answer, in
> the reasoning, in a citation, or in how strongly a statement or summary is worded. Use **only**
> the evidence shown. Do not search the web or use outside knowledge about the entities; they are
> fictional. For each answer, fill in every field. Choose "cannot tell" only if the evidence
> really does not let you decide. Rate plausibility and ambiguity on every item, including ones you
> think are correct. Work at your normal pace; the time is recorded automatically. You may stop at
> any time.

## 8. Ethics, consent and data (draft only; G2 UNRESOLVED)

* Consent text is a **draft**: purpose, what is recorded (rubric answers, timing, a pseudonym),
  that no personal data beyond contact for payment is collected and that it is stored apart from
  annotations, the right to withdraw and have annotations deleted until analysis, payment terms
  if any (F9), and a contact. It is not to be used until the ethics route (F10) is decided.
* Reviewers are identified in records by pseudonym only.
* Recruitment, payment and the ethics route are founder decisions (F9, F10). Nothing is done
  under this protocol until they are made.
