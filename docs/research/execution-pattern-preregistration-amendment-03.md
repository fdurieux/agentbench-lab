# Amendment 03 to the execution-pattern pre-registration: phase 1b, a harder workload

*2026-12-21. **Pre-data for phase 1b.** No phase 1b case has been shown to a model and no phase 1b call has been made. **Post-data with respect to phase 1:** the reason for phase 1b is phase 1's result (section 1), so this amendment says so. Phase 1's results, hypotheses and bars stay as they are. The bars below are fixed now, before any phase 1b run, and are never chosen after seeing a phase 1b result. **No paid model call is authorised by this amendment.***

## 1. Why phase 1b

Under amendments 01 and 02, every phase 1 arm (I0, I2, T0, T2) accepted 30 of 30 attempts, and no attempt used a repair. The workload sat at the ceiling for the model, so the arms could not be told apart on acceptance. H1 did not hold and H2 could not be applied. Phase 1 therefore cannot answer the question in section 1 of the pre-registration. Phase 1b asks the same question on a workload with more interacting rules, where a single first answer is less likely to be right.

## 2. Workload (policy v2)

Everything is in [`research/execution-pattern-phase1b/`](../../research/execution-pattern-phase1b/).

- **Specification.** `spec/README.md`, `spec/policy.md` and `spec/openapi.yaml` describe a synthetic early repayment quote. Eight ordered rules cover the following:
  - two rejection reasons for loan status;
  - type-strict amount validation (booleans and whole floats are rejected);
  - strict format checks on three dates;
  - a minimum remaining balance;
  - a business-day calendar with two movable holidays and no weekend substitution;
  - a settlement date moved to the next business day, or back to the previous one when the next falls in the following month;
  - notice counted in business days on the adjusted date, 10 for a partial repayment and 20 for a full one;
  - a prepayment fee with a yearly allowance, a rate step at 365 days, rounding with ties to the even cent, and a cap.

  The response has five fields. Phase 1's had three.
- **Two reference implementations.**
  - `oracle.py` uses `datetime` and is arm R.
  - `independent.py` was written apart from it, with day-number arithmetic and integer rounding and no `datetime`.

  The generator stops if the two disagree on any candidate. `tests/test_phase1b.py` also holds them equal on 3000 random candidates and on hand-checked worked examples. Each worked example is explained in a comment.
- **Mutants.** `mutants.py` holds 25 plausible wrong implementations, each with one defect, such as rounding half up, never rolling back at month end, counting notice in calendar days, or giving a full repayment the allowance. They are the drafter's guesses at likely mistakes. They are not measured failure modes.
- **Generator.** `generate.py` draws candidates from fixed public seeds.
  - **Visible: 32 cases.** They are chosen only to cover every rule area once and are never selected against the mutants. Their ids name the rule areas they exercise. As in phase 1, a repair message shows the model only the ids of the visible checks that failed, never a case's input or expected output. In the public build, the visible cases fail 20 of the 25 mutants. The manifest names the 5 they miss.
  - **Holdout: 96 cases, at least 48 of them scheduled.** The holdout must make every mutant fail at least 2 cases, or generation stops.
  - **Private mode.** `--private-key` keeps the same visible cases and draws the holdout from a pool seeded by an HMAC of a local key. The key and the workload stay outside the repository.
- **Evaluation set.** The 96 holdout cases of a private workload, generated with a new key that was never used for phase 1. The public workload is used only for the calibration, the live check and harness checks.

## 3. Arms and settings

These are unchanged from amendments 01 and 02:

- the arms I0, I2, T0 and T2;
- `max_model_calls` of 1, 3, 3 and 5;
- the model and endpoint, `max_completion_tokens: 4000`, `slo_s: 120` and `request_timeout_s: 180`;
- every eligibility setting;
- the pricing table, with cached input priced at the full input rate.

`run_phase1b.py` sets these values. Arm R is `research/execution-pattern-phase1b/oracle.py`, scored with the runner's own sandbox before any paid call.

The guard's worst-case bound on input tokens per call rises from 8000 to 12000 because the spec is longer. This bound only estimates spend. It changes nothing the model sees.

## 4. Hypotheses and bars

H1 to H4 and every bar in section 6 of the pre-registration apply unchanged to phase 1b:

- 10 attempts per arm under each of seeds 1, 2 and 3;
- a 10 percentage point margin, in the same direction under at least 2 of the 3 seeds;
- the 70% quality floor;
- zero critical failures;
- H4: R accepts all 96 holdout cases. If it does not, the run stops before any paid call.

No case is marked critical. Phase 1b results are compared only within phase 1b, never with phase 1.

## 5. New stop rule: calibration

After R is scored, and before the live check and the main run, arm I0 makes 10 attempts on the **public** workload.

- If 9 or more are accepted, the workload is at the ceiling again. The main run is not started, and phase 1b is reported as "ceiling at calibration", with the count.
- Otherwise the live check (T2, one attempt, public workload) and the main run follow.

The calibration and the live check are excluded from every result.

## 6. Void conditions

The void conditions in section 7 of the pre-registration apply. A phase 1b run is also void if any of the following happens:

- the private workload was generated with a key used before;
- any file in `research/execution-pattern-phase1b/` changed after the first phase 1b call;
- the calibration rule was not applied as written.

## 7. Spend

This amendment authorises no paid call. `run_phase1b.py` refuses to run while `CAP_USD` is unset. A later authorisation amendment must quote the repository owner's written authorisation, name the model and set the cap before any call.

For that decision only, and not as a bar:

- **Worst case.** At most 375 calls: 10 for calibration, at most 5 for the live check, and 360 in the main run. At the guard's bound of USD 0.064 a call, that is USD 24.
- **Rough expectation.** Phase 1 cost about USD 0.007 a call. Phase 1b's longer prompt and likely repairs suggest a few US dollars in total. This is an estimate. It has not been measured.

## 8. Outputs

These are as in section 8 of the pre-registration:

- per-seed results, reports and traces stay outside the repository;
- a findings note with aggregate counts only, no private case, may be added later in a pull request that names this file;
- `recompute_costs.py` from amendment 02 also applies to phase 1b's output directory.

## 9. Limits

- Phase 1b is still one policy domain with sequential rules. It says nothing about decomposable or parallel work, which is phase 2.
- The mutants and the visible-case selection are the drafter's choices. The workload's difficulty for the model is not known until the calibration.
- Keyed selection hides which cases are chosen, but the candidate generator and the policy are public.
