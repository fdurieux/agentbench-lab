# Amendment 01 to the execution-pattern pre-registration

*2026-12-21. Pre-data: no run of phase 1 has been made and no result exists. This amendment adds to [the pre-registration](execution-pattern-preregistration.md) and does not change its hypotheses, arms, measures, bars or void conditions, except where it says so below.*

## 1. Authorisation for paid model calls

The repository owner's written authorisation, given on 2026-12-21 between 08:30 and 08:43 UTC:

> "Perform a paid model call."

> Chose "Phase 1 run, cap USD 10" (the phase 1 run of this pre-registration, with spend capped at USD 10).

> Chose "Sonnet 5.5" (the model, accepting that a guard stops the run at the cap and that a stopped run is void).

No other paid call is authorised by this amendment.

## 2. Model and endpoint

- Model: `claude-sonnet-5-5`, through the provider's OpenAI-compatible Chat Completions endpoint (`https://api.anthropic.com/v1/chat/completions`). The runner's adapter speaks that format.
- Known limits of that endpoint, as its documentation stated on 2026-12-21: it is meant for testing and comparing models; `strict` on tools is ignored; forcing a tool call can return a 400, and the runner does not force one; thinking is on by default for this model, and its tokens are billed as output.
- Parameters: `max_completion_tokens: 4000`. No other parameters are set.
- Pricing used for the cost estimate, from the provider's pricing page read on 2026-12-21: USD 2 per million input tokens, USD 0.10 per million cache-read tokens, USD 10 per million output tokens.

## 3. Settings fixed now

These replace the placeholders in section 6 of the pre-registration:

- `slo_s: 120`. The pre-registration said `slo_s` would be set from the fixture smoke test; fixture timings do not measure a provider-hosted model, so it is fixed here instead. On-time acceptance stays a secondary measure.
- `request_timeout_s: 180`.
- `min_on_time_rate: 0`, so eligibility depends only on acceptance and critical failures.

| Arm | `workflow` | `repair_attempts` | `max_model_calls` |
|---|---|---|---|
| I0 | `inline` | 0 | 1 |
| I2 | `inline` | 2 | 3 |
| T0 | `tools` | 0 | 3 |
| T2 | `tools` | 2 | 5 |

## 4. How the run is executed

- **One invocation per arm and seed.** Each arm and each seed (1, 2, 3) runs as its own runner invocation, with one variant and `repetitions: 10`. The order is seed 1 (I0, I2, T0, T2), then seed 2, then seed 3. With one variant per invocation, the runner's seeded shuffle of variants has nothing to reorder.
- **A live check first.** One attempt of arm T2 on the public compact workload checks the endpoint, the key and the sandbox. Its result is excluded from every measure and is never reported as evidence.
- **The guard.** [`research/execution-pattern-phase1/run_phase1.py`](../../research/execution-pattern-phase1/run_phase1.py) runs everything above. Before each invocation it adds that invocation's worst case to the spend so far, and it stops if the sum would pass USD 10. The worst case is the invocation's attempts × `max_model_calls` × (8,000 input tokens + 4,000 output tokens at the prices in section 2). The spend so far is the runner's own token-based estimate. If the guard stops, the run is void (section 7 of the pre-registration), and that is reported.
- **Where it runs.** On a sandbox-capable Linux host (a container on the owner's machine is allowed), using the owner's key from the environment variable named in the script. The key, the private workload and all results stay outside the repository.
