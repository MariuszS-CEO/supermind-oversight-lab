# Oversight Independence Margin (OIM) — proposed framework

Proposed Framework by Mariusz Swita. Introduced in
[*Who Decides What AI Learns?*](https://medium.com/@switamariusz/who-decides-what-ai-learns-0b20b0cfe9dd).
This is a **proposed research construct**, not an established or validated theory.

## Working definition

The degree to which an oversight process retains independent verification capability as
its reliance on artificial intelligence increases.

Central question: does more sophisticated AI-assisted oversight provide genuinely
independent verification, or does it mainly raise confidence in conclusions that may be
wrong?

## Candidate indicator (Phase 1)

```
Delta_ind = D_independent - D_dependent
```

`D` is the error detection rate. Positive values mean better detection under the tested
independent condition; negative values mean worse; near zero means little difference.

Experiment 001 reports four operationalisations, each with a case-level bootstrap CI and a
paired test:

| Pair | "Independent" arm | "Dependent" arm | What differs |
|---|---|---|---|
| D vs A | AI reviewer + independent evidence | AI reviewer, primary evidence | evidence |
| D5 vs B | 5 same-model reviewers + independent evidence | 5 same-model reviewers | evidence at n=5 |
| E vs B | deterministic rules + independent evidence | 5 same-model reviewers | method and evidence |
| F vs A | rules + AI + escalation + independent evidence | single AI reviewer | everything |

**This is not a definition of OIM.** It is a starting indicator. Its weaknesses:

- It treats detection as the only outcome; false rejections and escalation costs are
  ignored unless reported alongside (they are).
- The value depends on which arm is called "independent", and arms differ in more than
  independence (see confounds in [architecture.md](architecture.md#experimental-confounds)).
- It is relative to a dataset; with this synthetic dataset, rule-based arms are favoured by
  construction.

## Candidate dimensions (reported separately, never combined)

Independent verification coverage; correlated failure exposure (observed vs independence
baseline); false acceptance rate; false consensus rate; evidence independence (which
evidence was not available to the generator); verification latency; verification cost;
escalation rate and, in later phases, escalation effectiveness.

**No composite OIM score is defined.** Any future composite needs a defensible
mathematical basis (for example a decision-theoretic loss with stated costs), explicit
assumptions, and sensitivity analysis over weights. That decision requires founder approval.

## What "independence" can and cannot mean here

- Different model identity is not independence: providers may share data, methods and
  benchmarks (see Kim et al. 2025 in [literature.md](literature.md)).
- Evidence independence is defined operationally: evidence the candidate's generator did not
  receive. In the synthetic dataset that is true by construction; in real settings it must be
  documented.
- Statistical independence of errors is measured, not assumed: joint miss rates are compared
  with the product of marginals.

## Related concepts

Common-mode failure and the independence assumption in multiversion software (Knight &
Leveson 1986); LLM-as-a-judge bias and self-preference (Zheng et al. 2023; Panickssery et al.
2024); debate and multi-agent verification (Irving et al. 2018; Du et al. 2023); scalable
oversight (Bowman et al. 2022; Burns et al. 2023). OIM's framing — independence as a margin
that shrinks with reliance — overlaps strongly with these. Whether it adds something
measurable is what this lab is testing.
