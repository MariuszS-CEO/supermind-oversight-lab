# Results

| Path | Content | Committed |
|---|---|---|
| `mock/<run_id>/` | **SIMULATED** runs from the mock provider | yes |
| `live/<run_id>/` | live model runs | no (git-ignored until reviewed and approved for publication) |
| `pinned/<run_id>.manifest.json` | manifest (content hashes) of a **SIMULATED** run: `oversight-lab reproduce --config <config> --manifest <file>` re-runs it and compares bit for bit (experiment_002). In Phase 1.2 this was the only record of experiment_002; from Phase 1.3 its full records are also in `mock/experiment_002-mock-20261201T190003Z-717d5ef9/`, whose `manifest.json` is byte-identical to the pinned file | yes |

Each run directory contains `manifest.json`, `reviewer_records.jsonl` (raw and parsed
responses), `decisions.jsonl` (scored decisions), `metrics.json`, `statistics.json` and
`report.md`. Runs are never overwritten by the tools; a new run always gets a new directory.
Two SIMULATED runs are recorded: experiment_001 (dataset 0.1.0-pilot, metric definitions v1)
and experiment_002 (dataset 0.2.0-provisional, metric definitions v2; records committed in Phase 1.3,
see docs/phase1_2_errata.md). The experiment_001 run was regenerated once, in 0.1.1, under the
same run id by `scripts/regenerate_committed_run.py` (see CHANGELOG.md). Integrity is checked against the
manifest hashes when a run is loaded; this detects changes but is not tamper-proof
(see docs/reproducibility.md). `audit.sqlite` is a local index and is not committed.

Mock results check the pipeline and the metrics. They are not evidence about AI models.
