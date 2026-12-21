# Amendment 05 to the execution-pattern pre-registration: Haiku 5.5 calibration

*2026-12-21. **Post-data for phase 1b.** The phase 1b run under amendment 04 has finished. It stopped at the calibration ceiling: I0 on `claude-sonnet-5-5` accepted 10 of 10 on the public workload, R accepted 96 of 96 on the private holdout, and the spend was USD 0.24. The main run did not start. That run is complete, and this amendment changes nothing about it. It adds one step: the same calibration on a smaller model.*

## 1. Authorisation

The repository owner's written authorisation, given on 2026-12-21 at 15:05 UTC, in answer to the proposal "the same 10-attempt check on Haiku 5.5, for a few cents":

> "go"

This authorises the calibration step only. A main run on this model needs its own authorisation amendment.

## 2. What it sets

- **Model:** `claude-haiku-5-5`, through the same endpoint and with the same parameters as amendment 01 (`max_completion_tokens: 4000`).
- **Pricing:** USD 0.10 per million input tokens and USD 0.50 per million output tokens, the provider's rates for prompts up to 100K tokens. Cached input is priced at the full input rate, as in amendment 02.
- **The step itself:** the calibration of amendment 03, section 5, is unchanged. Arm I0 makes 10 attempts on the public phase 1b workload, after R is scored on the private holdout of amendment 04. The private workload and key are reused, and no model sees them.
- **Commands:** `run_phase1b.py --model claude-haiku-5-5 --calibration-only` runs R and the calibration, then stops. With this model, the script refuses to run without `--calibration-only`.
- **Spend:** the cap stays at USD 10. The guard's worst case for the 10 calls is about USD 0.03.

## 3. How the result is read

- If 9 or more of the 10 attempts are accepted, the workload is at the ceiling for this model too.
- If fewer are accepted, the main run on this model is informative. It may then be proposed under a new authorisation amendment, with amendment 03's arms, bars, stop rules and void conditions unchanged.

Either way, the calibration is excluded from every phase 1b result.
