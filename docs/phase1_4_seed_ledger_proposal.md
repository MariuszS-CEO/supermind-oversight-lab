# Phase 1.4 seed-ledger design

> **PROPOSED, NOT FROZEN, awaiting founder decision F5 (with F21 and F30).**
> No acceptance seed has been allocated, derived or drawn. No confirmatory seed exists. This is
> a design only.

## 1. Pools

| Pool | Range / source | Generator | Who may look | Status |
|---|---|---|---|---|
| Phase 1.3 development | 300001 (frozen 1.3 spec) | 3.0.0 | anyone | existing |
| Phase 1.3 design | 310001-310999 (frozen 1.3 spec) | 3.0.0 | anyone | existing; WP1 used 310001-310008 |
| Phase 1.3 audit (look 1 and the unused look-2 seeds) | 320001-320999 | 3.0.0 | **nobody** (closed) | protected; refused by code |
| Phase 1.3 annotation | 330001-330999 | 3.0.0 | annotation only | protected |
| Phase 1.3 audit analysis | 340001-340999 | — | audit only | protected |
| 1.4 development | 400001-400999 | 4.0.0 | developers, freely | proposed |
| 1.4 WP1 root-cause diagnostics | 405001-405999 | 3.0.0 | development only | **in use** (documented in `results/phase1_4/wp1_preregistration.md`) |
| 1.4 design | 410001-410999 | 4.0.0 | developers; results reported | proposed |
| 1.4 remediation | 415001-415999 | 4.0.0 | remediation loop only; every draw logged | proposed |
| 1.4 analysis seeds (bootstrap, permutation, model) | 440001-440999 | — | analysis code | 440001-440003 in use by WP1 |
| 2.0.0 cross-generator | 450001-450999 | 2.0.0 | development and audit comparison | 450001-450008 in use by WP1 |
| **1.4 acceptance** | **no integer range**: derived once per look (section 2) | 4.x | nobody before the look | proposed |
| Confirmatory (not Phase 1.4) | founder-held 128-bit secret (section 4) | frozen | nobody | proposed (F30) |

Rules: the registry goes into `docs/specs/phase1_4/phase1_4_spec.json`; every generator entry
point refuses protected ranges (as `oversight_lab.logic_leakage_wp1.check_seed` already does for
WP1); development and remediation results never count as acceptance evidence; a remediation
change is logged with the seed blocks it was tuned on.

## 2. One-shot acceptance ledger

1. **Freeze commit** `F`: generator 4.x, audit code, margins (F5), spec JSON and ledger schema are
   committed and CI-green on `phase-1.4`. No acceptance seed exists yet.
2. **Seed material** (published after `F`): the first public randomness-beacon pulse with a
   timestamp later than the CI completion of `F` (beacon and pulse rule fixed in the spec), or
   the founder secret of section 4 if F21 chooses it.
3. **Derivation**: `SeedSequence(entropy=[int(sha256(b"phase1.4-acceptance-look-" + k + F + beacon)), …])`
   produces the acceptance pool and the training pool (separate spawned children). The look
   number `k` is part of the input, so a second look gets a disjoint seed automatically.
4. **Ledger entry** `results/leakage_audit_v4/ledger.jsonl` (append-only; one line per look): look
   number, freeze commit, beacon pulse id and value, derived seed hash, pool sha256 for training and
   acceptance, code hashes, start and end timestamps, confirmation phrase, outcome. The look script
   refuses to run if the ledger already has an entry for `k`, if `k` > cap (2), or if the working
   tree differs from `F`.
5. **After the look**: report generated from the look JSON (sha256 recorded); no code, margin or
   rule change can be applied to that look; a non-pass needs a new generator version and look `k+1`.

## 3. Why not a fixed acceptance integer

A fixed integer published before the freeze can be generated and inspected by anyone, including
the developer tuning the generator. Deriving the seed from material that does not exist until after
the freeze prevents tuning on the acceptance pool by construction; it does not rely on discipline.

## 4. Founder-held confirmatory seed (outside Phase 1.4; F30)

* The founder generates a **128-bit** secret `S` offline (e.g. `secrets.token_bytes(16)`) and a
  separate 128-bit salt `r`.
* Only the commitment `C = sha256(b"confirmatory-v1" || r || S)` is published, in a commit
  before any confirmatory generation, together with the protocol freeze hash.
* At execution, the founder generates the data privately; the dataset sha256 is published; cases
  and labels stay in founder-controlled private storage, outside the public repository.
* At reveal, `r` and `S` are published; anyone can check `C` and regenerate the dataset hash.
* The salt prevents brute-force confirmation of a guessed `S`; 128 bits rule out enumeration.

Nothing in this section is executed in Phase 1.4.
