# Amendment 07 to the execution-pattern pre-registration: phase 2 authorisation

*2026-12-21. **Pre-data for phase 2.** No phase 2 call has been made. This amendment sets what amendment 06 left to an authorisation: the model, the prices, the cap and the run script. It changes no arm, hypothesis, bar or void condition of amendment 06.*

## 1. Authorisation

The repository owner's written authorisation, given on 2026-12-21 at 15:24 UTC:

> "you can perform another paid run, capped at $10"

At 15:25 UTC, the owner chose this answer to the question of which model the main run uses:

> "Haiku 5.5, Sonnet calibrates"

## 2. What it sets

- **Main-run model:** `claude-haiku-5-5`. It runs every calibration that can drop a workload, the live checks and the main run.
- **Reference calibration model:** `claude-sonnet-5-5`. It runs I0 × 10 on each public workload, for the record only, as in amendment 06, section 5.3.
  - Reading the owner's choice: "Sonnet calibrates" could also mean that Sonnet's calibration decides whether a workload is dropped. It does not decide this here. A ceiling on Sonnet would say nothing about Haiku, the model being measured.
- **Endpoint and parameters:** those of amendment 01, with `max_completion_tokens: 4000`.
- **Prices, in USD per million tokens:**
  - Haiku 5.5: 0.10 input, 0.50 output. These are the rates for prompts up to 100K tokens, and phase 2 prompts stay well below that.
  - Sonnet 5.5: 2.00 input, 10.00 output.
  - Cached input is priced at the full input rate, as in amendment 02.
- **Cap:** USD 10 for all of phase 2. This covers R, the calibrations, the live checks and the main run.
- **Guard:**
  - Before each invocation, the guard adds that invocation's worst case to the spend so far. If the sum would pass the cap, it stops with exit 3, and the run is void.
  - The worst case assumes 40000 input tokens and 4000 output tokens per call. This bound only estimates spend and changes nothing the model sees.
  - The largest single reservation is W1's T2: 10 attempts × 12 calls on Haiku, about USD 0.72.
- **Live-check rule:** an attempt status of `model_transport_error`, `invalid_model_response` or any `http_<code>` counts as a runner error under amendment 06, section 5.4. So does a runner exit other than 0. Any of these stops the run before the main run, with exit 6. Every other failure counts as a failed case.

## 3. Script and workloads

[`research/execution-pattern-phase2/run_phase2.py`](../../research/execution-pattern-phase2/run_phase2.py) runs the steps of amendment 06 in order, with the arms of its section 3:

1. R on each private workload; any failure is exit 4.
2. For each workload: the Haiku calibration, then the Sonnet reference calibration. A workload is dropped when Haiku accepts 9 or more. If every workload is dropped, the script exits 5.
3. The live checks.
4. The main run.

`tests/test_phase2_workloads.py` holds the following:

- the arms are equal to the table in amendment 06;
- every arm passes the runner's config validation;
- the cap is set;
- the script refuses private paths inside the repository.

A fixture-model dry run of the whole script, with one attempt per step, finished on 2026-12-21. Its spend was USD 0.016 in fixture prices, with no paid call.

Before the run, three private workloads are generated with one new key, kept outside the repository:

```bash
for w in w1 w2 w3; do
  python3 research/execution-pattern-phase2/generate.py --workload $w --out out/phase2-public/$w
  python3 research/execution-pattern-phase2/generate.py --workload $w \
      --private-key "$HOME/.agentbench-private/key-phase2" --out "$HOME/.agentbench-private/phase2/$w"
done
```

The key was never used before. Each workload's holdout pool is seeded by an HMAC of that key and the workload's name, so no two workloads share a pool. The script refuses to run if two private workloads have the same cases.

## 4. Expected spend

This estimate is not a bar and has not been measured.

- **Haiku main run.** Phase 1b's Haiku calibration cost about USD 0.002 per inline call. W1's inline prompt is about four times longer, and the repair, tool, planner and evaluator arms make more calls. The main run is about 300 attempts and at most 1440 calls, so it should be about USD 1 to 3.
- **Sonnet reference calibrations.** 30 inline calls, about USD 1 to 2.
