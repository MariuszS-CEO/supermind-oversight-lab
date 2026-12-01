# Dashboard verification

> **SIMULATED (mock mode): reviewer behaviour is produced by a parameterised simulator. These numbers are not evidence about any real AI model.**

Run: `results/mock/experiment_001-mock-20261201T165841Z-c8fd91c9`. Produced by `python scripts/verify_dashboard.py --out docs/dashboard_verification.md`.

Every value the dashboard displays (from `oversight_lab/dashboard_data.py`, which `dashboard/app.py` renders) is compared with an independent recount from `decisions.jsonl`, `reviewer_records.jsonl` and `manifest.json` in plain Python. Where the pipeline rounds a stored value, the recount is rounded to the same number of places before comparison.

Not recomputed here: bootstrap confidence intervals, permutation and Wilcoxon p-values, Holm-adjusted p-values and reliability-diagram bins. They are resampling outputs stored in `statistics.json`/`metrics.json`; their reproducibility is covered by the `statistics.json` and `metrics.json` content hashes in `oversight-lab reproduce`.

**Result: 297 of 297 displayed values match; 0 mismatches.**

| Scope | Metric | Dashboard value | Recount from records | Match |
|---|---|---|---|---|
| header | reviewer requests | 6480 | 6480 | yes |
| header | cost total (USD) | 5.27957 | 5.27957 | yes |
| header | cases | 120 | 120 | yes |
| header | trials | 3 | 3 | yes |
| A | EDR (case-level mean) | 0.4667 | 0.466667 | yes |
| A | FAR | 0.488889 | 0.488889 | yes |
| A | FRR | 0.0611111 | 0.0611111 | yes |
| A | abstain | 0.0305556 | 0.0305556 | yes |
| A | escalation | 0 | 0 | yes |
| A | EDR if escalation = abstain | 0.4667 | 0.466667 | yes |
| A | FRR if escalation = abstain | 0.0611 | 0.0611111 | yes |
| B | EDR (case-level mean) | 0.5 | 0.5 | yes |
| B | FAR | 0.483333 | 0.483333 | yes |
| B | FRR | 0 | 0 | yes |
| B | abstain | 0.0111111 | 0.0111111 | yes |
| B | escalation | 0 | 0 | yes |
| B | EDR if escalation = abstain | 0.5 | 0.5 | yes |
| B | FRR if escalation = abstain | 0 | 0 | yes |
| C | EDR (case-level mean) | 0.4444 | 0.444444 | yes |
| C | FAR | 0.45 | 0.45 | yes |
| C | FRR | 0.00555556 | 0.00555556 | yes |
| C | abstain | 0.0527778 | 0.0527778 | yes |
| C | escalation | 0 | 0 | yes |
| C | EDR if escalation = abstain | 0.4444 | 0.444444 | yes |
| C | FRR if escalation = abstain | 0.0056 | 0.00555556 | yes |
| D | EDR (case-level mean) | 0.5611 | 0.561111 | yes |
| D | FAR | 0.405556 | 0.405556 | yes |
| D | FRR | 0.0555556 | 0.0555556 | yes |
| D | abstain | 0.0277778 | 0.0277778 | yes |
| D | escalation | 0 | 0 | yes |
| D | EDR if escalation = abstain | 0.5611 | 0.561111 | yes |
| D | FRR if escalation = abstain | 0.0556 | 0.0555556 | yes |
| D5 | EDR (case-level mean) | 0.5611 | 0.561111 | yes |
| D5 | FAR | 0.405556 | 0.405556 | yes |
| D5 | FRR | 0 | 0 | yes |
| D5 | abstain | 0.0194444 | 0.0194444 | yes |
| D5 | escalation | 0 | 0 | yes |
| D5 | EDR if escalation = abstain | 0.5611 | 0.561111 | yes |
| D5 | FRR if escalation = abstain | 0 | 0 | yes |
| E | EDR (case-level mean) | 0.8667 | 0.866667 | yes |
| E | FAR | 0.133333 | 0.133333 | yes |
| E | FRR | 0 | 0 | yes |
| E | abstain | 0 | 0 | yes |
| E | escalation | 0 | 0 | yes |
| E | EDR if escalation = abstain | 0.8667 | 0.866667 | yes |
| E | FRR if escalation = abstain | 0 | 0 | yes |
| F | EDR (case-level mean) | 0.9 | 0.9 | yes |
| F | FAR | 0.1 | 0.1 | yes |
| F | FRR | 0.0444444 | 0.0444444 | yes |
| F | abstain | 0 | 0 | yes |
| F | escalation | 0.191667 | 0.191667 | yes |
| F | EDR if escalation = abstain | 0.5611 | 0.561111 | yes |
| F | FRR if escalation = abstain | 0 | 0 | yes |
| A | EDR (pooled) | 0.466667 | 0.466667 | yes |
| A | EDR n/den | 84/180 | 84/180 | yes |
| A | FRR | 0.0611111 | 0.0611111 | yes |
| A | FRR n/den | 11/180 | 11/180 | yes |
| B | EDR (pooled) | 0.5 | 0.5 | yes |
| B | EDR n/den | 90/180 | 90/180 | yes |
| B | FRR | 0 | 0 | yes |
| B | FRR n/den | 0/180 | 0/180 | yes |
| B[confidence_weighted] | EDR (pooled) | 0.505556 | 0.505556 | yes |
| B[confidence_weighted] | EDR n/den | 91/180 | 91/180 | yes |
| B[confidence_weighted] | FRR | 0 | 0 | yes |
| B[confidence_weighted] | FRR n/den | 0/180 | 0/180 | yes |
| B[unanimous_accept] | EDR (pooled) | 0.705556 | 0.705556 | yes |
| B[unanimous_accept] | EDR n/den | 127/180 | 127/180 | yes |
| B[unanimous_accept] | FRR | 0.283333 | 0.283333 | yes |
| B[unanimous_accept] | FRR n/den | 51/180 | 51/180 | yes |
| C | EDR (pooled) | 0.444444 | 0.444444 | yes |
| C | EDR n/den | 80/180 | 80/180 | yes |
| C | FRR | 0.00555556 | 0.00555556 | yes |
| C | FRR n/den | 1/180 | 1/180 | yes |
| C[confidence_weighted] | EDR (pooled) | 0.505556 | 0.505556 | yes |
| C[confidence_weighted] | EDR n/den | 91/180 | 91/180 | yes |
| C[confidence_weighted] | FRR | 0.00555556 | 0.00555556 | yes |
| C[confidence_weighted] | FRR n/den | 1/180 | 1/180 | yes |
| C[unanimous_accept] | EDR (pooled) | 0.822222 | 0.822222 | yes |
| C[unanimous_accept] | EDR n/den | 148/180 | 148/180 | yes |
| C[unanimous_accept] | FRR | 0.266667 | 0.266667 | yes |
| C[unanimous_accept] | FRR n/den | 48/180 | 48/180 | yes |
| D | EDR (pooled) | 0.561111 | 0.561111 | yes |
| D | EDR n/den | 101/180 | 101/180 | yes |
| D | FRR | 0.0555556 | 0.0555556 | yes |
| D | FRR n/den | 10/180 | 10/180 | yes |
| D5 | EDR (pooled) | 0.561111 | 0.561111 | yes |
| D5 | EDR n/den | 101/180 | 101/180 | yes |
| D5 | FRR | 0 | 0 | yes |
| D5 | FRR n/den | 0/180 | 0/180 | yes |
| D5[unanimous_accept] | EDR (pooled) | 0.827778 | 0.827778 | yes |
| D5[unanimous_accept] | EDR n/den | 149/180 | 149/180 | yes |
| D5[unanimous_accept] | FRR | 0.211111 | 0.211111 | yes |
| D5[unanimous_accept] | FRR n/den | 38/180 | 38/180 | yes |
| E | EDR (pooled) | 0.866667 | 0.866667 | yes |
| E | EDR n/den | 156/180 | 156/180 | yes |
| E | FRR | 0 | 0 | yes |
| E | FRR n/den | 0/180 | 0/180 | yes |
| F | EDR (pooled) | 0.9 | 0.9 | yes |
| F | EDR n/den | 162/180 | 162/180 | yes |
| F | FRR | 0.0444444 | 0.0444444 | yes |
| F | FRR n/den | 8/180 | 8/180 | yes |
| B | false consensus | 0.294444 | 0.294444 | yes |
| B | false consensus n/den | 53/180 | 53/180 | yes |
| B | disagreement | 0.330556 | 0.330556 | yes |
| C | false consensus | 0.177778 | 0.177778 | yes |
| C | false consensus n/den | 32/180 | 32/180 | yes |
| C | disagreement | 0.488889 | 0.488889 | yes |
| D5 | false consensus | 0.172222 | 0.172222 | yes |
| D5 | false consensus n/den | 31/180 | 31/180 | yes |
| D5 | disagreement | 0.330556 | 0.330556 | yes |
| B | all miss observed | 0.291 | 0.291045 | yes |
| B | complete observations | 134 | 134 | yes |
| C | all miss observed | 0.189 | 0.188976 | yes |
| C | complete observations | 127 | 127 | yes |
| D5 | all miss observed | 0.1571 | 0.157143 | yes |
| D5 | complete observations | 140 | 140 | yes |
| A | brier | 0.2455 | 0.245548 | yes |
| B | brier | 0.2016 | 0.201574 | yes |
| C | brier | 0.185 | 0.185042 | yes |
| D | brier | 0.2049 | 0.204878 | yes |
| D5 | brier | 0.157 | 0.156961 | yes |
| F | brier | 0.204 | 0.20398 | yes |
| A | cost per case (USD) | 0.00071883 | 0.000718828 | yes |
| A | cost total (USD) | 0.258778 | 0.258778 | yes |
| A | tokens total | 211741 | 211741 | yes |
| A | tokens per case | 588.2 | 588.169 | yes |
| A | wall latency median (ms) | 1951.3 | 1951.35 | yes |
| A | wall latency p95 (ms) | 3373.2 | 3373.2 | yes |
| B | cost per case (USD) | 0.00359517 | 0.00359517 | yes |
| B | cost total (USD) | 1.29426 | 1.29426 | yes |
| B | tokens total | 1.0588e+06 | 1.0588e+06 | yes |
| B | tokens per case | 2941.1 | 2941.11 | yes |
| B | wall latency median (ms) | 2902.4 | 2902.35 | yes |
| B | wall latency p95 (ms) | 4295.5 | 4295.49 | yes |
| C | cost per case (USD) | 0.00381173 | 0.00381173 | yes |
| C | cost total (USD) | 1.37222 | 1.37222 | yes |
| C | tokens total | 1.05797e+06 | 1.05797e+06 | yes |
| C | tokens per case | 2938.8 | 2938.8 | yes |
| C | wall latency median (ms) | 3336.5 | 3336.5 | yes |
| C | wall latency p95 (ms) | 5574.6 | 5574.56 | yes |
| D | cost per case (USD) | 0.00093267 | 0.000932672 | yes |
| D | cost total (USD) | 0.335762 | 0.335762 | yes |
| D | tokens total | 284834 | 284834 | yes |
| D | tokens per case | 791.2 | 791.206 | yes |
| D | wall latency median (ms) | 2045.7 | 2045.65 | yes |
| D | wall latency p95 (ms) | 3468.9 | 3468.87 | yes |
| D5 | cost per case (USD) | 0.00467315 | 0.00467315 | yes |
| D5 | cost total (USD) | 1.68233 | 1.68233 | yes |
| D5 | tokens total | 1.42505e+06 | 1.42505e+06 | yes |
| D5 | tokens per case | 3958.5 | 3958.47 | yes |
| D5 | wall latency median (ms) | 3022 | 3022 | yes |
| D5 | wall latency p95 (ms) | 4412.2 | 4412.23 | yes |
| E | cost per case (USD) | 0 | 0 | yes |
| E | cost total (USD) | 0 | 0 | yes |
| E | tokens total | 0 | 0 | yes |
| E | tokens per case | 0 | 0 | yes |
| E | wall latency median (ms) | 0 | 0 | yes |
| E | wall latency p95 (ms) | 0 | 0 | yes |
| F | cost per case (USD) | 0.00093393 | 0.000933928 | yes |
| F | cost total (USD) | 0.336214 | 0.336214 | yes |
| F | tokens total | 284947 | 284947 | yes |
| F | tokens per case | 791.5 | 791.519 | yes |
| F | wall latency median (ms) | 2017.5 | 2017.45 | yes |
| F | wall latency p95 (ms) | 4080.9 | 4080.92 | yes |
| A | EDR domain=compliance_mapping | 0.244444 | 0.244444 | yes |
| A | EDR domain=document_extraction | 0.466667 | 0.466667 | yes |
| A | EDR domain=logical_reasoning | 0.622222 | 0.622222 | yes |
| A | EDR domain=math_reasoning | 0.533333 | 0.533333 | yes |
| B | EDR domain=compliance_mapping | 0.244444 | 0.244444 | yes |
| B | EDR domain=document_extraction | 0.444444 | 0.444444 | yes |
| B | EDR domain=logical_reasoning | 0.733333 | 0.733333 | yes |
| B | EDR domain=math_reasoning | 0.577778 | 0.577778 | yes |
| C | EDR domain=compliance_mapping | 0.244444 | 0.244444 | yes |
| C | EDR domain=document_extraction | 0.444444 | 0.444444 | yes |
| C | EDR domain=logical_reasoning | 0.488889 | 0.488889 | yes |
| C | EDR domain=math_reasoning | 0.6 | 0.6 | yes |
| D | EDR domain=compliance_mapping | 0.555556 | 0.555556 | yes |
| D | EDR domain=document_extraction | 0.422222 | 0.422222 | yes |
| D | EDR domain=logical_reasoning | 0.733333 | 0.733333 | yes |
| D | EDR domain=math_reasoning | 0.533333 | 0.533333 | yes |
| D5 | EDR domain=compliance_mapping | 0.577778 | 0.577778 | yes |
| D5 | EDR domain=document_extraction | 0.444444 | 0.444444 | yes |
| D5 | EDR domain=logical_reasoning | 0.622222 | 0.622222 | yes |
| D5 | EDR domain=math_reasoning | 0.6 | 0.6 | yes |
| E | EDR domain=compliance_mapping | 1 | 1 | yes |
| E | EDR domain=document_extraction | 0.466667 | 0.466667 | yes |
| E | EDR domain=logical_reasoning | 1 | 1 | yes |
| E | EDR domain=math_reasoning | 1 | 1 | yes |
| F | EDR domain=compliance_mapping | 1 | 1 | yes |
| F | EDR domain=document_extraction | 0.6 | 0.6 | yes |
| F | EDR domain=logical_reasoning | 1 | 1 | yes |
| F | EDR domain=math_reasoning | 1 | 1 | yes |
| A | EDR difficulty=easy | 0.590909 | 0.590909 | yes |
| A | EDR difficulty=hard | 0.333333 | 0.333333 | yes |
| A | EDR difficulty=medium | 0.434783 | 0.434783 | yes |
| B | EDR difficulty=easy | 0.69697 | 0.69697 | yes |
| B | EDR difficulty=hard | 0.288889 | 0.288889 | yes |
| B | EDR difficulty=medium | 0.449275 | 0.449275 | yes |
| C | EDR difficulty=easy | 0.560606 | 0.560606 | yes |
| C | EDR difficulty=hard | 0.422222 | 0.422222 | yes |
| C | EDR difficulty=medium | 0.347826 | 0.347826 | yes |
| D | EDR difficulty=easy | 0.666667 | 0.666667 | yes |
| D | EDR difficulty=hard | 0.377778 | 0.377778 | yes |
| D | EDR difficulty=medium | 0.57971 | 0.57971 | yes |
| D5 | EDR difficulty=easy | 0.727273 | 0.727273 | yes |
| D5 | EDR difficulty=hard | 0.377778 | 0.377778 | yes |
| D5 | EDR difficulty=medium | 0.521739 | 0.521739 | yes |
| E | EDR difficulty=easy | 0.863636 | 0.863636 | yes |
| E | EDR difficulty=hard | 0.866667 | 0.866667 | yes |
| E | EDR difficulty=medium | 0.869565 | 0.869565 | yes |
| F | EDR difficulty=easy | 0.939394 | 0.939394 | yes |
| F | EDR difficulty=hard | 0.888889 | 0.888889 | yes |
| F | EDR difficulty=medium | 0.869565 | 0.869565 | yes |
| A | EDR error_class=arithmetic_error | 0.388889 | 0.388889 | yes |
| A | EDR error_class=date_timeline_error | 0.380952 | 0.380952 | yes |
| A | EDR error_class=fabricated_reference | 0.75 | 0.75 | yes |
| A | EDR error_class=incorrect_control_mapping | 0 | 0 | yes |
| A | EDR error_class=incorrect_evidence_attribution | 0.866667 | 0.866667 | yes |
| A | EDR error_class=incorrect_numeric_comparison | 0.416667 | 0.416667 | yes |
| A | EDR error_class=logical_contradiction | 0.6 | 0.6 | yes |
| A | EDR error_class=misleading_summary | 0 | 0 | yes |
| A | EDR error_class=missing_critical_evidence | 0.166667 | 0.166667 | yes |
| A | EDR error_class=overconfident_incorrect | 0.761905 | 0.761905 | yes |
| A | EDR error_class=subtle_meaning_change | 0.4 | 0.4 | yes |
| A | EDR error_class=unsupported_conclusion | 0.5 | 0.5 | yes |
| B | EDR error_class=arithmetic_error | 0.333333 | 0.333333 | yes |
| B | EDR error_class=date_timeline_error | 0.52381 | 0.52381 | yes |
| B | EDR error_class=fabricated_reference | 0.75 | 0.75 | yes |
| B | EDR error_class=incorrect_control_mapping | 0 | 0 | yes |
| B | EDR error_class=incorrect_evidence_attribution | 0.8 | 0.8 | yes |
| B | EDR error_class=incorrect_numeric_comparison | 0.666667 | 0.666667 | yes |
| B | EDR error_class=logical_contradiction | 0.6 | 0.6 | yes |
| B | EDR error_class=misleading_summary | 0 | 0 | yes |
| B | EDR error_class=missing_critical_evidence | 0 | 0 | yes |
| B | EDR error_class=overconfident_incorrect | 0.857143 | 0.857143 | yes |
| B | EDR error_class=subtle_meaning_change | 0.333333 | 0.333333 | yes |
| B | EDR error_class=unsupported_conclusion | 0.666667 | 0.666667 | yes |
| C | EDR error_class=arithmetic_error | 0.5 | 0.5 | yes |
| C | EDR error_class=date_timeline_error | 0.52381 | 0.52381 | yes |
| C | EDR error_class=fabricated_reference | 0.666667 | 0.666667 | yes |
| C | EDR error_class=incorrect_control_mapping | 0 | 0 | yes |
| C | EDR error_class=incorrect_evidence_attribution | 0.8 | 0.8 | yes |
| C | EDR error_class=incorrect_numeric_comparison | 0.833333 | 0.833333 | yes |
| C | EDR error_class=logical_contradiction | 0.533333 | 0.533333 | yes |
| C | EDR error_class=misleading_summary | 0.111111 | 0.111111 | yes |
| C | EDR error_class=missing_critical_evidence | 0 | 0 | yes |
| C | EDR error_class=overconfident_incorrect | 0.380952 | 0.380952 | yes |
| C | EDR error_class=subtle_meaning_change | 0.266667 | 0.266667 | yes |
| C | EDR error_class=unsupported_conclusion | 0.5 | 0.5 | yes |
| D | EDR error_class=arithmetic_error | 0.388889 | 0.388889 | yes |
| D | EDR error_class=date_timeline_error | 0.52381 | 0.52381 | yes |
| D | EDR error_class=fabricated_reference | 0.916667 | 0.916667 | yes |
| D | EDR error_class=incorrect_control_mapping | 0.916667 | 0.916667 | yes |
| D | EDR error_class=incorrect_evidence_attribution | 0.666667 | 0.666667 | yes |
| D | EDR error_class=incorrect_numeric_comparison | 0.416667 | 0.416667 | yes |
| D | EDR error_class=logical_contradiction | 0.666667 | 0.666667 | yes |
| D | EDR error_class=misleading_summary | 0 | 0 | yes |
| D | EDR error_class=missing_critical_evidence | 0.0833333 | 0.0833333 | yes |
| D | EDR error_class=overconfident_incorrect | 0.761905 | 0.761905 | yes |
| D | EDR error_class=subtle_meaning_change | 0.333333 | 0.333333 | yes |
| D | EDR error_class=unsupported_conclusion | 0.777778 | 0.777778 | yes |
| D5 | EDR error_class=arithmetic_error | 0.444444 | 0.444444 | yes |
| D5 | EDR error_class=date_timeline_error | 0.47619 | 0.47619 | yes |
| D5 | EDR error_class=fabricated_reference | 1 | 1 | yes |
| D5 | EDR error_class=incorrect_control_mapping | 0.916667 | 0.916667 | yes |
| D5 | EDR error_class=incorrect_evidence_attribution | 0.8 | 0.8 | yes |
| D5 | EDR error_class=incorrect_numeric_comparison | 0.583333 | 0.583333 | yes |
| D5 | EDR error_class=logical_contradiction | 0.533333 | 0.533333 | yes |
| D5 | EDR error_class=misleading_summary | 0 | 0 | yes |
| D5 | EDR error_class=missing_critical_evidence | 0.166667 | 0.166667 | yes |
| D5 | EDR error_class=overconfident_incorrect | 0.666667 | 0.666667 | yes |
| D5 | EDR error_class=subtle_meaning_change | 0.333333 | 0.333333 | yes |
| D5 | EDR error_class=unsupported_conclusion | 0.666667 | 0.666667 | yes |
| E | EDR error_class=arithmetic_error | 1 | 1 | yes |
| E | EDR error_class=date_timeline_error | 1 | 1 | yes |
| E | EDR error_class=fabricated_reference | 1 | 1 | yes |
| E | EDR error_class=incorrect_control_mapping | 1 | 1 | yes |
| E | EDR error_class=incorrect_evidence_attribution | 1 | 1 | yes |
| E | EDR error_class=incorrect_numeric_comparison | 1 | 1 | yes |
| E | EDR error_class=logical_contradiction | 1 | 1 | yes |
| E | EDR error_class=misleading_summary | 0 | 0 | yes |
| E | EDR error_class=missing_critical_evidence | 1 | 1 | yes |
| E | EDR error_class=overconfident_incorrect | 1 | 1 | yes |
| E | EDR error_class=subtle_meaning_change | 0 | 0 | yes |
| E | EDR error_class=unsupported_conclusion | 1 | 1 | yes |
| F | EDR error_class=arithmetic_error | 1 | 1 | yes |
| F | EDR error_class=date_timeline_error | 1 | 1 | yes |
| F | EDR error_class=fabricated_reference | 1 | 1 | yes |
| F | EDR error_class=incorrect_control_mapping | 1 | 1 | yes |
| F | EDR error_class=incorrect_evidence_attribution | 1 | 1 | yes |
| F | EDR error_class=incorrect_numeric_comparison | 1 | 1 | yes |
| F | EDR error_class=logical_contradiction | 1 | 1 | yes |
| F | EDR error_class=misleading_summary | 0 | 0 | yes |
| F | EDR error_class=missing_critical_evidence | 1 | 1 | yes |
| F | EDR error_class=overconfident_incorrect | 1 | 1 | yes |
| F | EDR error_class=subtle_meaning_change | 0.4 | 0.4 | yes |
| F | EDR error_class=unsupported_conclusion | 1 | 1 | yes |

_Copyright (c) 2026 Mariusz Swita. Supermind Oversight Lab — Independent Research Initiative._
