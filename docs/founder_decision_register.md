# Outstanding founder decision register (Phase 1.3)

Research direction and proposed frameworks: Mariusz Swita.
Copyright (c) 2026 Mariusz Swita. All rights reserved. No license has been granted.

Decisions F1–F17 were listed in the Phase 1.3 plan (section 6). "Acted on as plan default" means
the engineering work followed the plan's recommendation; the founder can still overrule it.
Nothing in this register is an approval unless the Status column says the founder approved it.

| Decision | Subject | Status | What is needed |
|---|---|---|---|
| **F1** | Approve the Phase 1.3 plan | **Approved** by the founder | — |
| **F2** | Merge `phase-1.2` into `main` | **Not done.** `main` is Phase 1.1 at `0c92aed`; `phase-1.2` is at `d8f0f07` | The explicit phrase "merge phase-1.2 into main", and whether before or after the errata |
| **F3** | Experiment 002 full records | **Acted on as plan default (a):** 12 uncompressed files committed in P0; `audit.sqlite` excluded | Confirm or choose (b) archive / (c) manifest only |
| **F4** | Errata location | **Acted on as plan default:** on `phase-1.3` only ([errata](phase1_2_errata.md)); no commit on `phase-1.2` | Confirm, or ask for one additive erratum commit on `phase-1.2` |
| **F5** | Leakage equivalence margins (±0.05 pooled AUC, ±0.08 per domain, ±0.05 balanced accuracy) | **Open.** Frozen as working values by the P1 commit `d9918a1` before the audit; not approved. **Now urgent:** look 1 of generator 3.0.0 returned "not pass" (one inconclusive cross-generator test; per-domain logic fails; mechanism predictability far above chance), and the P1 "fail-level signal" note disagrees with rule 5's precedence for `all_linear` and `length_format` | Approve or change the margins; decide how look 1 is read; decide whether a new generator version is built and audited once on the next audit block |
| **F6** | Confirmatory seed procedure | **Open.** Proposed: a public randomness beacon value taken after the design freeze. No confirmatory seed exists; `CONFIRMATORY_FREEZE.json` does not exist | Choose the procedure |
| **F7** | Sample size N | **Open.** N is a table ([power update](power_analysis_phase1_3.md)), not frozen; SIMULATED variance only | Accept N as a table until pilot data exist, then freeze |
| **F8** | H3 loss weights (w_FA, w_FR, w_esc) | **Open** | Set the weights or choose a single-component H3 |
| **F9** | Human reviewers (240 items × 2 proposed) | **Open.** None recruited; human validation G1 UNRESOLVED | Who, how many, paid or not |
| **F10** | Ethics and consent route for annotation | **Open** (G2 UNRESOLVED). Draft consent text is in the frozen [annotation protocol](specs/human_annotation_protocol.md), section 8; not legal advice | Choose the route |
| **F11** | Private annotation split | **Open.** Proposed: generated from a seed whose output stays unpublished until annotation ends | Approve or change |
| **F12** | Primary hypotheses H1–H3 | **Open.** Formulations in the [draft protocol](confirmatory_protocol_draft.md) | Approve the three, change them or name others |
| **F13** | External review package recipients | **Open.** The [review package](review_package/README.md) has not been sent anywhere | Who receives it and how |
| **F14** | CI live gate raised from 90% to 99% | **Acted on as plan default** in P0 (`ci.yml`); met at 99% | Confirm |
| **F15** | Python support (3.14 and later) | **Open.** `requires-python = ">=3.11"`; CI tests 3.11–3.13 only; 3.14 not added | Add later versions to CI or cap `requires-python` |
| **F16** | Live pilot scenario and families | **Open.** [Proposal](live_pilot_proposal.md) recommends Recommended after a 40-request smoke test; **not authorised** | Choose the scenario; any live run needs a separate written authorisation with a spending cap |
| **F17** | Phase 1.2 items still open (t41u approved 1.2 as a milestone only) | **Open.** Phase 1.2 decisions 1–10 (N, comparison family, E comparison, interpretive stratum, human labels, once-only confirmatory set, records policy, merge, live pilot, license). The plan proposed answers to 2, 3, 4, 5 and 7; none to 8, 9 or 10 | Decide each item |

Additional boundaries that need the founder:

* **Phase 1.3 merge into `main`** requires founder review (directive section 16). Not done; no
  pull request exists.
* **License:** not selected. No license file or license field has been added; `COPYRIGHT` is
  unchanged.
* **Confirmatory generation and execution, live or paid calls, human-subject research:** not
  authorised.
