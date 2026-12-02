# Phase 1.4 F5: proposed leakage-acceptance margins and audit size

> **PROPOSED, NOT FROZEN, awaiting founder decision F5.**
> Founder decision of 2026-12-02 (7:09 AM CT): "Hold F5 for now; I will decide it later."
> Nothing in this document is in force. No margin is frozen, no acceptance seed has been
> allocated or drawn, and no acceptance audit has been run.

All numbers below are **PLANNING COMPUTATIONS** (normal approximation, checked by Monte Carlo in
the approved plan, section 9.1), not audit results. They are produced by
`oversight_lab/audit_planning.py` and written to `results/phase1_4/f5_planning.json` by
`python scripts/plan_phase1_4_f5.py` (`--check` verifies the committed file;
`tests/test_phase1_4_audit_planning.py` checks it too). The required-n values come from a search
grid (step 8 below n = 2,000, 40 up to 20,000), so they can differ from the plan by one grid step.

## 1. Recommendation (Option A)

| Element | Proposal |
|---|---|
| Margin | AUC in **[0.45, 0.55]** (±0.05) for scores; balanced accuracy in [0.45, 0.55] for binary rules |
| Scope | pooled **and** per domain (logic, math, code, factual) |
| Mandatory tests | per domain: the combined classifiers `all_linear` and `all_forest` and the paired (within-pair) adversary, i.e. **12 per-domain tests**; pooled: all frozen families (about 20). Every other per-domain family is secondary (any secondary *fail* blocks a pass) |
| Acceptance pool | **24,000 cases** (6,000 per domain = 3,000 matched pairs per domain), plus an **equal-size training pool** drawn from the same one-shot seed |
| CI method | pair-cluster percentile bootstrap, resampling whole pairs, stratified by domain, **2,000 replicates** minimum; report the 90% and 95% intervals; within-pair permutation p-values reported but not decisive |
| Multiplicity | none for the pass decision (intersection-union: a pass needs **every** mandatory test to pass, which already controls the error of a false pass at 5% per test) ; all tests and both intervals published; Holm-adjusted p-values reported for the descriptive "detected signal" statements |
| Looks | at most 2 acceptance looks in Phase 1.4 (F21), each on a fresh one-shot seed |

### 1.1 Statistical justification

* Null SE of AUC for n balanced independent cases: SE₀(n) = √((n+1) / (12·(n/2)²)).
  The paired design changes this by a design effect DE = (pair-bootstrap SE / SE₀)². Observed DE
  for the combined classifiers was at most 0.92 (look 1 and design pool); the planning value is
  **0.9**, with 1.0 as the conservative case.
* A test passes when its 90% CI lies inside the margin. For true AUC θ:
  P(pass) = Φ((m − z·s − δ)/s) − Φ((−m + z·s − δ)/s), s = √DE·SE₀(n), δ = θ − 0.5, z = 1.645.
* 90% half-widths (DE 0.9): **0.0058 pooled** (n = 24,000) and **0.0116 per domain** (n = 6,000).
  At the Phase 1.3 size they were 0.0225 pooled (n = 1,600) and 0.0451 per domain (n = 400).
* Probability that **all 12 per-domain mandatory tests** pass (independence product, so
  pessimistic; DE 0.9, n = 6,000 per domain):

| True AUC in every domain | 0.50 | 0.52 | 0.53 | 0.54 |
|---|---|---|---|---|
| P(all 12 pass) | 1.00 | **0.945** | 0.221 | 0.000 |
| P(all ~20 pooled pass), n = 24,000 | 1.00 | 1.00 | 0.999 | 0.081 |

  So a generator that is truly within ±0.02 of chance passes with high probability; a residual of
  0.53 is usually *inconclusive* (honest: it cannot be bounded with confidence); look 1's logic
  signal (all_linear 0.5601, 90% CI [0.5319, 0.5878]) would **fail** clearly.

### 1.2 Why the Phase 1.3 audit size cannot demonstrate the margins

| Test at the 1.3 size | DE | θ = 0.50 | θ = 0.52 | θ = 0.53 |
|---|---|---|---|---|
| one pooled test (n = 1,600) | 1.0 | 0.931 | 0.667 | 0.398 |
| one per-domain test (n = 400) | 1.0 | **0.068** | 0.053 | 0.040 |
| one per-domain test (n = 400) | 0.5 | 0.577 | 0.392 | 0.241 |
| all 19 pooled tests (independence) | 1.0 | 0.257 | 0.001 | 0.000 |

At 400 cases per domain a per-domain pass is close to impossible whatever the truth; the outcome
would be "inconclusive" for a perfect generator.

## 2. Required audit sample sizes

Cases **per domain** such that all 12 per-domain mandatory tests pass jointly (independence
product) with the target probability:

| Margin | DE | true AUC | P ≥ 0.8 | P ≥ 0.9 | total (× 4 domains) at P ≥ 0.9 |
|---|---|---|---|---|---|
| ±0.05 | 0.9 | 0.50 | 1,928 | 2,200 | 8,800 |
| ±0.05 | 0.9 | 0.52 | 4,680 | **5,400** | **21,600** |
| ±0.05 | 1.0 | 0.52 | 5,200 | 6,000 | 24,000 |
| ±0.05 | 0.9 | 0.53 | 10,480 | 12,160 | 48,640 |
| ±0.05 | 1.0 | 0.53 | 11,640 | 13,480 | 53,920 |
| ±0.08 (widening) | 0.9 | 0.52 | 1,168 | 1,352 | 5,408 |

The recommended 6,000 per domain covers the θ = 0.52 design target at DE 1.0 (conservative).

## 3. Explicit outcome rules (proposed for the Phase 1.4 pre-registration)

For each test, with M = [0.45, 0.55] and the pair-cluster 90% and 95% CIs
(`oversight_lab.audit_planning.outcome`):

1. **Pass**: 90% CI inside M **and** 95% CI contains 0.5.
2. **Pass with detectable sub-margin signal**: 90% CI inside M **and** 95% CI excludes 0.5. Counts
   as a pass; must be explained at mechanism level and dispositioned by the founder by name; never
   re-labelled as "no signal".
3. **Fail**: 95% CI excludes 0.5 **and** 90% CI not inside M (the Phase 1.3 definition).
4. **Inconclusive**: anything else. **Not a pass.**

Audit decision (`audit_decision`): **PASS** only if every mandatory test is 1 or 2 and no secondary
test is 3; **FAIL** if any mandatory test is 3; otherwise **NOT PASS (inconclusive)**. No
averaging; a non-pass cannot be overturned by re-analysis; a remedy needs a new generator version
and the next look (cap F21). The number of looks used is printed beside the decision.

### 3.1 Reasoning-internal signal (input from WP1, needs a founder ruling with F23)

WP1 (`docs/phase1_4_logic_leakage_root_cause.md`, development data) separates nuisance leakage
from legitimate reasoning-error signal that an evidence-blind reader can detect by checking the
logic inside the rationale. F5 must state whether the mandatory tests apply to the full feature
set (so legitimate internal-consistency signal also has to be neutralised by the generator, the
current 1.3 reading and the recommendation here), or only to nuisance features. This proposal keeps
the full feature set; the alternative is listed in section 5.

## 4. Compute implications (PLANNING timing on this machine, extrapolated)

| Item | Estimate |
|---|---|
| Case generation (48,000 cases incl. training pool) | seconds |
| Fits per family at 24,000 cases | about 10-25 s (linear in n; 12,800 cases: 6.7 / 11.2 / 12.4 s for vocabulary / all_linear / all_forest) |
| 2,000 bootstrap + 2,000 permutations per evaluation | about 6-10 s at 24,000 |
| Full look (about 20 pooled + 48 per-domain evaluations) | **about 1-2 hours** |
| Grouped-CV balance-preserving null (1.3 method) | about 5-6 hours **per family**; proposal: only `all_linear` and `vocabulary`, 100 permutations (F22) |
| Memory | bootstrap index matrix 24,000 × 2,000 int64 ≈ 384 MB: computed in chunks |

No paid or live calls are involved.

## 5. Alternatives

| Option | Margins | Pool | Reading |
|---|---|---|---|
| **A (recommended)** | ±0.05 pooled and per domain | 24,000 + equal training pool | as above |
| **B: two-tier — THIS IS A WIDENING** | pooled ±0.05, per domain **±0.08** | about 6,400 | P(all 12 per-domain pass) = 0.963 at θ = 0.52 with 1,600 per domain. It **widens** the directive's candidate band for domains; with a large pool it would pass a tight per-domain AUC near 0.55 (example in `tests/test_phase1_4_audit_planning.py`), and at θ = 0.56 still passes with probability 0.22 at 6,000 per domain. **Not recommended**; needs an explicit founder justification if chosen |
| C: keep the 1.3 size | ±0.05 | 1,600-3,200 | cannot demonstrate the margins; expected "inconclusive" whatever the truth |
| D: pairs only | pair accuracy in [0.45, 0.55] | 3,000 pairs per domain | part of A (paired adversary), not a replacement |
| E: nuisance-only scope | ±0.05 on nuisance feature families only | as A | would exempt legitimate reasoning-internal signal (section 3.1); needs F23 taxonomy approval; weaker claim |
| F: Bonferroni-TOST | ±0.05 at 1 − 0.05/k | about 1.9× A | stricter than needed for a pass decision under intersection-union; shown for completeness |

## 6. Seed ledger

See `docs/phase1_4_seed_ledger_proposal.md` (also PROPOSED, NOT FROZEN).

## 7. What a founder approval of F5 would freeze

Margins, outcome rules (section 3), mandatory and secondary test lists, feature scope (3.1),
acceptance and training pool sizes, CI method and replicates, analysis seeds, look cap (F21) and the
acceptance-seed procedure, all in `docs/specs/phase1_4/phase1_4_spec.json`, committed and CI-green
**before** any acceptance data exist. Until then this document is a proposal only.
