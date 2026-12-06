# Phase 1.2 errata (recorded in Phase 1.3)

**Research direction and proposed frameworks: Mariusz Swita.**
Supermind Oversight Lab — Independent Research Initiative.
Copyright (c) 2026 Mariusz Swita. No license has been granted; see [COPYRIGHT](../COPYRIGHT).

This file corrects statements in the Phase 1.2 documentation that were wrong or out of date
when Phase 1.2 was published on branch `phase-1.2` at commit
`d8f0f07820c741621be170d07314b513364fede9`. **No data, record, hash, dataset or generated report
section was changed.** The branch `phase-1.2` stays frozen at `d8f0f07`. The corrections are
recorded here, on branch `phase-1.3`, and the affected sentences in
[phase1_2_report.md](phase1_2_report.md) carry a marked `[Erratum, Phase 1.3: …]` note next to the
original text. Every note sits outside the `<!-- BEGIN GENERATED -->` / `<!-- END GENERATED -->`
blocks, so `oversight-lab phase12-report --check` is unaffected.

All experimental numbers in this repository remain **SIMULATED** (mock mode). They are not
evidence about any real AI model. IDT and OIM remain proposed research constructs, not
established or validated theories.

Times are US Central (CT, UTC-6). GitHub reports them in UTC, which is given in brackets.

## Evidence used

| Fact | Source | Value |
|---|---|---|
| `main` | GitHub REST API, `GET /repos/MariuszS-CEO/supermind-oversight-lab/branches`, 1 Dec 2026 | `0c92aed1a34a27fd2a123da93be6b3907bebdc92` |
| `phase-1.2` | same | `d8f0f07820c741621be170d07314b513364fede9`, parent `0c92aed` |
| CI on `phase-1.2` | `GET /actions/runs`, `GET /actions/runs/46728546226/jobs` | Run **46728546226**, push on `phase-1.2` at `d8f0f07`, **completed / success**, 1:38:09 PM to 1:41:38 PM CT on 1 Dec 2026 (19:38:09Z to 19:41:38Z); all 5 jobs succeeded: Lint and type-check; Tests (Python 3.11); Tests (Python 3.12); Tests (Python 3.13); Dataset and mock run reproduce bit-for-bit |
| CI on `main` | `GET /actions/runs/46710918954/jobs` | Run **46710918954**, push on `main` at `0c92aed`, **completed / success**, 12:06:42 PM to 12:08:34 PM CT on 1 Dec 2026 (18:06:42Z to 18:08:34Z); all 5 jobs succeeded |
| Commit `54be92b893620f14900167b2297c4dd00e679f1a` | `GET /repos/MariuszS-CEO/supermind-oversight-lab/commits/54be92b893620f14900167b2297c4dd00e679f1a` | HTTP 422: **no such commit on GitHub**. It was a commit in the local working repository before the files were uploaded. The GitHub history of `phase-1.2` has only `d8f0f07` above `0c92aed` |
| Package tree of `d8f0f07` | `source_tree_hash()` logic of `oversight_lab/records.py` applied to the GitHub tarball of `d8f0f07` | `22489156eec14598467604d23082a7055fca34234ab4937c4840d56c38686f82` |
| Package tree recorded in the experiment_002 manifest | `source.package_tree_sha256` | `962796ee499bd25dfd8051084ccaf6ad96f8d941d0b6d62e712ce343a200b8da` |
| Local pre-upload commit `54be92b` (not public) | same `source_tree_hash()` logic on that commit's `oversight_lab/` | `962796ee…`, equal to the manifest value. Its `oversight_lab/` differs from the `d8f0f07` tree only in `label_audit.py` and `reporting.py` |
| Content hashes of experiment_002 at `d8f0f07` | `oversight-lab reproduce --config configs/experiment_002.json --manifest results/pinned/…` in CI run 46728546226 and locally | all four MATCH (values below) |

## Corrections

| # | Where | Original statement | Correction |
|---|---|---|---|
| D1 | [phase1_2_report.md](phase1_2_report.md) section 9 ("These are local runs; GitHub CI has not run this branch yet") and section 11, limitation 12 ("Not yet run on GitHub CI") | GitHub CI had not run `phase-1.2` | Out of date as soon as the branch was pushed. CI run 46728546226 on `d8f0f07` completed with **success, 5 of 5 jobs**, 1:38:09 PM to 1:41:38 PM CT, 1 Dec 2026. |
| D2 | [RESEARCH.md](../RESEARCH.md), Phase 1 acceptance criteria ("Passing locally on CPython 3.11, 3.12 and 3.13"; "not yet confirmed on GitHub CI for 0.1.1") | GitHub CI had not confirmed 0.1.1 | CI run 46710918954 on `main` at `0c92aed` (0.1.1) completed with **success, 5 of 5 jobs**, 12:06:42 PM to 12:08:34 PM CT, 1 Dec 2026. CI run 46728546226 on `phase-1.2` at `d8f0f07` (0.2.0) also succeeded. RESEARCH.md is updated. |
| D3 | [phase1_2_report.md](phase1_2_report.md) section 9 ("Run produced from: commit `54be92b` on `phase-1.2`") | The run was produced from a commit on `phase-1.2` | `54be92b` is **not on GitHub** (HTTP 422). It existed only in the local working repository before upload. The GitHub commit containing the Phase 1.2 code is `d8f0f07`. |
| D4 | `results/pinned/experiment_002-mock-20261201T190003Z-717d5ef9.manifest.json` and the identical `results/mock/experiment_002-mock-20261201T190003Z-717d5ef9/manifest.json`: `source.commit = 54be92b893620f14900167b2297c4dd00e679f1a`, `source.package_tree_sha256 = 962796ee…` | Provenance of the run | The manifest is a historical record and is **not edited**. Its `source.commit` refers to the non-public commit of D3. Its package tree hash `962796ee…` differs from the tree published at `d8f0f07` (`22489156…`). Between the two, only reporting and label-audit code changed (`oversight_lab/reporting.py`, `oversight_lab/label_audit.py`). The four content hashes reproduce bit for bit with the `d8f0f07` code, in CI and locally, so the records are reproducible from the published code, but the manifest does not name a public commit. |
| D5 | [phase1_2_report.md](phase1_2_report.md) section 9 ("about 17 MB and six more files") and section 12, decision 7 ("about 17 MB and six files"); [reproducibility.md](reproducibility.md) ("about 17 MB") | Size of the full records | Measured: the complete local record set is **13 files, 18,225,328 bytes**. That is 7 files in the run directory (including the 5,431,296-byte `audit.sqlite` index and `manifest.json`) and 6 figures. Committed in Phase 1.3 (decision F3(a)): **12 files, 12,794,032 bytes**, which is the run directory without `audit.sqlite` plus the 6 figures. `audit.sqlite` is a rebuildable local index, excluded by `.gitignore` as for experiment_001. |
| D6 | [README.md](../README.md), [LIMITATIONS.md](../LIMITATIONS.md), [results/README.md](../results/README.md) ("full records are regenerated in CI, not committed") | experiment_002 records not committed | Superseded in Phase 1.3: the full SIMULATED records are committed (see below). The pinned manifest is kept unchanged. |

## Experiment 002 records committed in Phase 1.3

Run `experiment_002-mock-20261201T190003Z-717d5ef9` (SIMULATED; dataset `0.2.0-provisional`;
metric definitions v2; started 2026-12-01 19:00:03 UTC, 1:00:03 PM CT).

| File | Bytes | sha256 |
|---|---|---|
| `results/mock/experiment_002-mock-20261201T190003Z-717d5ef9/decisions.jsonl` | 4,773,163 | `442bf19f1ca4fda92627ab0e46e55d475844a9f8ae25ec550361ef182e8d9c50` |
| `…/metrics.json` | 522,735 | `3bfde73b569eddc7e9e0d53f58387cc6a3390d5f838cd6f564e4d5f3e2950c23` |
| `…/reviewer_records.jsonl` | 7,045,180 | `0448f0947339a2170a75229f20cf155a493dcb392128883662d5af200356dee0` |
| `…/statistics.json` | 38,003 | `2bb38c505540d96012dae8c64bcce0658aee8beeff1b5533c1d2f7c36a1e999e` |
| `…/report.md` | 5,385 | `b6bb5162c3fceb4ce172a804072b53dcb33fa24f101bf532e057ac1c74dba50a` (not a content hash; written by the run) |
| `…/manifest.json` | 14,986 | `d24197387892e28dbb77f50a26c2c293993ec6989cc976e012dd3cc6c32da678`, byte-identical to `results/pinned/experiment_002-mock-20261201T190003Z-717d5ef9.manifest.json` |
| `figures/exp002_mock_calibration.png` | 110,504 | `f8a1a3e6bde9fca3b568a80a5c39bc339c003830b622f3b35931ab917772a9af` |
| `figures/exp002_mock_correlated_failure.png` | 57,399 | `336995c5df3af1a9dbe0feec9eeca26126b208d03d737abdd9b701f21fa9647c` |
| `figures/exp002_mock_cost_latency.png` | 68,325 | `531cec5ad708ee22f73b54c8708a47862ec709c6648f65b96e42a113c64f954a` |
| `figures/exp002_mock_detection_rates.png` | 45,071 | `6433324a006308f3c7ef1c5f27b99e07523eafa48cad895f0e9ce7dc798f65b9` |
| `figures/exp002_mock_domain_edr.png` | 71,692 | `27e48312ded19ac6cb1885a1229c5ff87ae71b4c83767a3e37f6cb24b4d2acb8` |
| `figures/exp002_mock_false_consensus.png` | 41,589 | `2fd6fc5ec33de768bbf526724c4748d77d4f8505d6eb900d27ef27b37e4fe4af` |

The four content hashes are the same values recorded in the pinned manifest. Two checks now
run in CI: `oversight-lab reproduce --config configs/experiment_002.json --manifest
results/pinned/…` re-runs the configuration from scratch, and `oversight-lab reproduce --config configs/experiment_002.json --run
results/mock/experiment_002-mock-20261201T190003Z-717d5ef9` re-runs it and compares with the
committed files. The figures and `report.md` are kept as written by the run. They are not part
of the content-hash check.

## Other Phase 1.3 changes made with these errata

* CI (`.github/workflows/ci.yml`) also runs on pushes to `phase-1.3`. The `main`, `phase-1.2`,
  `pull_request` and `workflow_dispatch` triggers are unchanged.
* The live-execution branch-coverage gate on `oversight_lab/live_runner.py` and
  `oversight_lab/providers/live.py` is raised from 90% to **99%**, in CI and in
  `scripts/reproduce_phase1.sh`.
* No GitHub CI result is claimed here for any commit on `phase-1.3`. Its status will be recorded
  only after a run exists.
