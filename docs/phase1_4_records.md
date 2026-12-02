# Phase 1.4 records

Running record of Phase 1.4 facts and founder decisions. Entries are copied into the founder
decision register in a later upload. All times are America/Chicago (CT).

## R1. Founder decisions at gate G-0 (2026-12-02, 7:09 AM CT)

| Decision | Recorded answer |
|---|---|
| F18 | "I approve the Phase 1.4 implementation plan as written." |
| F5 | "Hold F5 for now; I will decide it later." **F5 is HELD**: no margin is frozen. |
| F19 | "Allow a one-time pull request on the website, merged with a merge commit after the integrity checks pass." |

## R2. Phase 1.2 merge into main (WP0 complete)

| Item | Value |
|---|---|
| Integrity check before the merge | WP0, all 10 items PASS; predicted merged tree = tree of `d8f0f07` |
| Pull request | #1, merged with a merge commit (performed by the founder on the website) |
| `main` after the merge | `b3febf2e548678975f1da1fd811b8f726621ecf4` |
| Parents | `0c92aed` (previous main), `d8f0f07` (phase-1.2) |
| Tree | `3127943374b5`, identical to the tree of `d8f0f07` (as predicted by WP0) |
| CI on the merge commit | run 46890558761: success, all 5 jobs (7:21-7:24 AM CT) |
| Branch `phase-1.4` | created on GitHub at `fdc1030`; `phase-1.3` preserved unchanged |
| Pull requests | only #1 (closed, merged) |
| Contributors | MariuszS-CEO only |

Phase 1.3 and Phase 1.4 are **not** merged into main.

## R3. Upload U1 (prepared locally, to be uploaded by the founder to `phase-1.4`)

| Work package | Status in U1 |
|---|---|
| WP1 logic-leakage root cause | Complete on development / design data: `docs/phase1_4_logic_leakage_root_cause.md` |
| WP2 F5 package | **Preparation only**: `docs/phase1_4_f5_margin_recommendation.md`, `docs/phase1_4_seed_ledger_proposal.md` (PROPOSED, NOT FROZEN, awaiting founder decision F5) |
| WP3 generator 4.0.0 | Not started |
| Acceptance looks | None. Look counter for generator 3.0.0 remains 1; no acceptance seed exists |
| CI | `phase-1.4` added to the push branches (F32); no other workflow change |
| Existing test changed | `tests/test_phase13_specs.py`: the declared-seed text scan gains a scoped exemption for the Phase 1.4 development records and guard code (only the development seed, the two design-pool endpoints used, the design upper bound and the endpoints of the protected ranges; every other declared seed, including the other look-1 seeds, stays forbidden there) |
