# Live-model development pilot proposal (Phase 1.3)

**PREPARATION ONLY — NOT AUTHORIZED.** No live request and no paid API call has been made or is
authorised by this document. Any live run needs a **separate written authorisation from the
founder with a spending cap** (decision F16). Status: PROPOSED.

Research direction and proposed frameworks: Mariusz Swita.
Copyright (c) 2026 Mariusz Swita. All rights reserved. No license has been granted.

Directive section 11; plan workstream W9 and section 5.4. Code: `oversight_lab/pilot.py`,
`oversight_lab/live_runner.py`. Scenario configs: `configs/pilot_{smoke,economical,recommended,expanded}.json`
with `configs/providers.pilot_*.json` (placeholder endpoints, no keys; keys would be read from
the environment variables named there). Every count and dollar figure in section 4 is generated
from those configs by `oversight-lab estimate` (no transport, no network) and checked by
`oversight-lab phase13-docs --check`.

## 1. Purpose and scope

Estimate **real-model variance** (between-case and within-case SD of the paired differences of
the three draft primaries, abstention and invalid rates) and find **operational weaknesses**
(parsing, refusals, rate limits, cost per request) before any confirmatory study. The pilot runs
on the **Dataset 0.3 development split only** (public; never used for confirmatory tests). Its
data must never enter a confirmatory test. It is not a test of any hypothesis.

Caveat: generator 3.0.0's leakage audit (look 1) did not pass (see the
[audit report](phase1_3_leakage_audit_look1.md)). That blocks confirmatory use; it does not block
a development pilot whose aim is variance and operations, but pilot detection rates on this split
may be inflated by surface cues and must not be read as model ability.

## 2. Model families and identifiers

Prices: USD per 1M tokens, standard tier, **as read on 1 Dec 2026** from the sources below. The
runner refuses any price older than 7 days, so **every price must be re-read on the day of an
authorised run**. Model identifiers are as published on the price pages; the exact API strings
(in particular the Anthropic ids and the Mistral Large 4 id, left as `FILL-IN-…`) must be
confirmed from each provider's model list before any run.

| Family | Model id (as published) | Input / output USD per 1M | Source | Notes |
|---|---|---|---|---|
| OpenAI | `gpt-6-luna` | 0.10 / 0.50 | https://developers.openai.com/api/docs/pricing | economical |
| OpenAI | `gpt-6.2-sol` | 2.00 / 10.00 | https://developers.openai.com/api/docs/pricing | recommended, expanded |
| Anthropic | `claude-haiku-5-5` | 0.10 / 0.50 | https://platform.claude.com/docs/en/about-claude/pricing | prompts up to 100K tokens; economical |
| Anthropic | `claude-sonnet-5-5` | 2.00 / 10.00 | https://platform.claude.com/docs/en/about-claude/pricing | recommended, expanded |
| Google | `gemini-3.5-flash-lite` | 0.30 / 2.50 | https://aistudio.google.com/docs/pricing | thinking tokens billed as output; economical |
| Google | `gemini-4-hydrogen` | 1.50 / 7.50 | https://aistudio.google.com/docs/pricing | thinking tokens billed as output |
| DeepSeek | `deepseek-v4-pro` (version DeepSeek-V4-Pro-0813 per the price page at planning time) | 1.32 / 3.96 | https://api-docs.deepseek.com/quick_start/pricing/ | peak rate used (off-peak is lower) |
| Mistral | Mistral Large 4 (id to be confirmed) | 0.70 / 2.10 | https://docs.mistral.ai/inference/pricing | expanded only; a secondary source calls this price a temporary sale |

**Selection rationale.** The recommended set uses one mid-tier model from each of four
developers, the kind of model a confirmatory study would plausibly use; the economical set uses
the low-cost model of three developers and may not represent confirmatory reviewers. The
expanded set adds a fifth developer and is justified only if family overlap is itself a primary
aim. **Provider diversity is not reviewer independence:** one family can be served by several
providers, and families can share training data or distillation lineage. The unit is the model
family, and family independence is measured (correlated-failure metrics, gate G5), not assumed.

**Sampling.** Per model: output cap 1,500 tokens including reasoning; temperature not sent
(provider default) and no reasoning-effort setting, both recorded in the manifest. These are
placeholders to be confirmed per model from provider documentation before a run.

## 3. Conditions and the response pool

Each family is sampled R = 3 times per case, trial and evidence view; T = 3 trials. Conditions are
assembled from that pool by the hashed mapping in `pilot.pool_assembly` (`shared` reuse):
A_f (single, primary), B3_f (3 × f, primary), C3 (one reviewer from each of 3 families, every
3-family subset), D_f (single, primary and second-source), D3_f (3 × f, second-source;
recommended and expanded), E (verifier 1.1.0, no request), F_f (verifier + f + escalation; reuses
D_f's response), and one evidence-blind control slot (the OpenAI model sees the candidate output
without evidence). The smoke test uses A_f only, 1 draw.

## 4. Scenarios (generated from code)

Expected cost: each case's own prompt (repo token estimate) plus 500 output tokens per request.
Upper bound: the largest prompt of that evidence view × 1.3 (tokenizer allowance) plus the full
1,500-token cap. Both include a 10% retry allowance. Request ceiling: requests × 1.1, rounded up to
a hundred. Dollar ceilings are the proposed hard limits (`max_cost_usd` and the pilot
`ceiling_usd`).

<!-- BEGIN GENERATED: pilot scenarios (oversight-lab phase13-docs) -->

| Scenario | Dev cases (corrupted) | Families | Pool slots per case and trial | Trials | Requests | With 10% retry allowance | Expected $ | Upper-bound $ | Ceilings ($ / requests) | Sequential hours (1-6 s per call) |
|---|---|---|---|---|---|---|---|---|---|---|
| smoke | 10 (5) | anthropic_sonnet, deepseek_v4_pro, google_hydrogen, openai_sol | 4 | 1 | 40 | 44 | 0.22 | 0.61 | 1 / 100 | 0.0-0.1 |
| economical | 60 (30) | anthropic_haiku, google_flash_lite, openai_luna | 13 | 3 | 2,340 | 2,574 | 1.71 | 4.83 | 10 / 2,600 | 0.7-3.9 |
| recommended | 120 (60) | anthropic_sonnet, deepseek_v4_pro, google_hydrogen, openai_sol | 25 | 3 | 9,000 | 9,900 | 51.46 | 142.11 | 250 / 9,900 | 2.5-15.0 |
| expanded | 200 (100) | anthropic_sonnet, deepseek_v4_pro, google_hydrogen, mistral_large_4, openai_sol | 31 | 3 | 18,600 | 20,460 | 91.98 | 253.35 | 550 / 20,500 | 5.2-31.0 |

Per model (expected $ / upper-bound $ / requests):

| Scenario | Model key | Requests | Expected $ | Upper-bound $ |
|---|---|---|---|---|
| smoke | `anthropic_sonnet` | 10 | 0.07 | 0.19 |
| smoke | `deepseek_v4_pro` | 10 | 0.03 | 0.08 |
| smoke | `google_hydrogen` | 10 | 0.05 | 0.14 |
| smoke | `openai_sol` | 10 | 0.07 | 0.19 |
| economical | `anthropic_haiku` | 720 | 0.25 | 0.70 |
| economical | `google_flash_lite` | 720 | 1.15 | 3.28 |
| economical | `openai_luna` | 900 | 0.31 | 0.86 |
| recommended | `anthropic_sonnet` | 2,160 | 15.35 | 42.56 |
| recommended | `deepseek_v4_pro` | 2,160 | 6.99 | 18.68 |
| recommended | `google_hydrogen` | 2,160 | 11.51 | 31.92 |
| recommended | `openai_sol` | 2,520 | 17.61 | 48.96 |
| expanded | `anthropic_sonnet` | 3,600 | 25.59 | 70.93 |
| expanded | `deepseek_v4_pro` | 3,600 | 11.66 | 31.13 |
| expanded | `google_hydrogen` | 3,600 | 19.19 | 53.19 |
| expanded | `mistral_large_4` | 3,600 | 6.18 | 16.51 |
| expanded | `openai_sol` | 4,200 | 29.35 | 81.59 |

Prompt tokens by evidence view (repo estimator, about 4 characters per token):

| Scenario | none (evidence-blind) mean / max | primary mean / max | primary and second-source mean / max |
|---|---|---|---|
| smoke | - | 629.1 / 891 | - |
| economical | 347.8 / 440 | 619.6 / 894 | 841.8 / 1284 |
| recommended | 349.6 / 446 | 623.7 / 955 | 836.4 / 1284 |
| expanded | 349.6 / 446 | 624.7 / 955 | 837.2 / 1284 |

What `oversight-lab estimate` prints for each config (exit status and last line):

| Scenario | Exit | Per-condition execution estimate (requests / upper-bound $) | Last line |
|---|---|---|---|
| smoke | 0 | 40 / 0.51 | (pilot plan JSON; no refusal) |
| economical | 2 | 3,780 / 7.05 | ESTIMATE EXCEEDS LIMITS: a live run would be refused |
| recommended | 2 | 17,280 / 224.85 | ESTIMATE EXCEEDS LIMITS: a live run would be refused |
| expanded | 2 | 45,000 / 500.13 | ESTIMATE EXCEEDS LIMITS: a live run would be refused |

<!-- END GENERATED: pilot scenarios -->

**Code versus the earlier planning figures.** Plan section 5.4 listed Economical 2,340
requests, ≈ $1.9 expected, ≈ $5.3 upper bound, $10 ceiling; Recommended 12,960 requests,
≈ $80, ≈ $216, $250; Expanded 33,000 requests, ≈ $176, ≈ $472, $550. The code numbers above
replace them:

* Economical: the request count matches (13 pool slots × 60 cases × 3 trials = 2,340). The
  dollar figures are lower because the code uses the measured prompt sizes (about 620 / 840
  tokens) instead of a flat 1,000-token input assumption.
* Recommended and Expanded: the plan's request counts are not reproduced. With 3 trials the
  plan's per-case draw counts (27 and 33) give 9,720 and 19,800 requests, not 12,960 and 33,000
  (those equal draws × cases × number of families). The configs also use **one** evidence-blind
  slot (the code's built-in control) instead of three, so the pools have 25 and 31 slots: 9,000
  and 18,600 requests. Dollar figures are lower for both reasons. The dollar ceilings are kept at
  the planned $250 and $550 (more headroom than planned); the founder may set tighter ones (F16).

**Recommendation.** Run the **Recommended** scenario in two stages, development split only.
Stage 0 is the smoke test above (40 requests; upper bound under $1) to check parsing, refusal and
invalid rates. Stage 1 runs only if stage 0 shows invalid responses under 10%. 60 corrupted cases
× 3 trials give a usable estimate of the SD of per-case differences (relative standard error of
an SD from 60 units is about 1/√(2·59) ≈ 9%), enough to choose N within the sensitivity range of
the [power update](power_analysis_phase1_3.md). This is the smallest scenario that uses
mid-tier models from four developers and estimates both variance components.

## 5. Limits, exposure and operations

* **Maximum financial exposure** is the configured `max_cost_usd`, enforced by `LiveGuard`
  before every request and charged with provider-reported usage afterwards. One request's worth
  of estimation error can overshoot it. Requests that time out on the client may still be billed
  by the provider, so per-provider spending caps must also be set in each provider console.
* **Request limit:** `max_requests` in the providers file, enforced per request and cumulative
  across resumes.
* **Timeouts and rate limits:** 30 s request timeout; `Retry-After` honoured up to 120 s;
  pacing of at least 1 s between requests; at most 3 retries.
* **Checkpoint and recovery:** append-only checkpoint with a SHA-256 per entry; resume replays
  completed and charged calls and never resends them; `RUN.lock` stops two processes driving one
  run; `live_run.json` stops a resume with a different config or providers file.
* **Emergency termination:** a `STOP` file in the run directory, `SOL_EMERGENCY_STOP=1`, or
  Ctrl-C. Live mode also requires `--authorize-live` **and** `SOL_LIVE_AUTHORIZED=yes` and is
  refused on CI runners. A per-provider circuit breaker (stop one provider after repeated
  errors) was proposed in the plan and is **not implemented**.
* **Duration:** sequential, 1–6 s per request (table above); parallelism is not implemented.
* **Variance estimation:** per primary, sigma_between and sigma_within of the per-case paired
  differences from the T = 3 trials, as in `phase13_docs.variance_components`; abstention and
  invalid rates per condition; the evidence-blind control's AUC.

## 6. Known gaps that must be closed before an authorised run

1. **Execution does not use the response pool.** `oversight-lab estimate` prints two numbers: the
   pooled plan (section 4) and the per-condition execution estimate, because the live runner
   still sends every condition's requests separately. For the three scenario configs the
   per-condition estimate exceeds the request ceiling and **the estimate exits 2** ("a live run
   would be refused"); the pre-flight check of a live run would refuse in the same way. Wiring the
   pool into execution is a code change that must be made and tested before any run.
2. **The evidence-blind control is not wired into execution** (P2 gap 7): it exists as a config,
   a view and a pool slot only.
3. **Request order is recorded, not randomised (W10 disagreement).** The plan proposed
   randomised order per run; the code records the order policy and a hash of the request-id
   sequence but keeps a deterministic order, because checkpoint and resume rely on it and mock
   results are order-independent. With live models, order can matter (rate limits, provider
   drift during a run). Randomisation with a recorded seed is a decision for the authorised
   pilot.
4. Requests replayed from a checkpoint are not re-logged in the pilot request log (P2 gap 8).
5. Prices and model ids must be re-read and confirmed; temperature and reasoning settings must be
   confirmed per model.
