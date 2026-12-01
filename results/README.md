# Results

| Path | Content | Committed |
|---|---|---|
| `mock/<run_id>/` | **SIMULATED** runs from the mock provider | yes |
| `live/<run_id>/` | live model runs | no (git-ignored until reviewed and approved for publication) |

Each run directory contains `manifest.json`, `reviewer_records.jsonl` (raw and parsed
responses), `decisions.jsonl` (scored decisions), `metrics.json`, `statistics.json` and
`report.md`. Completed runs are never modified; a new run always gets a new directory.

Mock results check the pipeline and the metrics. They are not evidence about AI models.
