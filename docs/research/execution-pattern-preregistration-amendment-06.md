# Amendment 06 to the execution-pattern pre-registration: phase 2

*2026-12-21. **Pre-data for phase 2.** No phase 2 case has been shown to a model and no phase 2 call has been made. **Post-data with respect to phases 1 and 1b:** the reason for phase 2 is their result (section 1). Their results, hypotheses and bars stay as they are. The arms, hypotheses and bars below are fixed now, before any phase 2 run, and are never chosen after seeing a phase 2 result. **No paid model call is authorised by this amendment.** Section 9 of the pre-registration left phase 2 unregistered; this amendment registers it.*

## 1. Why phase 2

Phase 1 (amendments 01 and 02) and phase 1b (amendments 03 to 05) reached the ceiling. Every phase 1 arm accepted 30 of 30. In phase 1b, one inline answer passed 10 of 10 calibration attempts on both `claude-sonnet-5-5` and `claude-haiku-5-5`. When the whole specification fits in one prompt and states every rule, one call already succeeds, so a more difficult rule set does not separate the execution patterns.

Repair, retrieval, planning and review can only pay off where one prompt is not enough. Phase 2 therefore changes the kind of work. Each workload is built so that one pattern has something to gain:

- context that is large and scattered (W1);
- behaviour that only the checks reveal (W2);
- work that splits into parts (W3).

## 2. Workloads

Everything is in [`research/execution-pattern-phase2/`](../../research/execution-pattern-phase2/), merged in PR 11 (`a21c771`). Its README describes the workloads. In brief:

| Workload | Specification | Reference (arm R) | Mutants |
|---|---|---|---|
| W1 | Phase 1b's quote policy split over 31 fragments, about 58 KB. Most fragments describe other operations. An errata register overrides two values in the quote fragments: the fee cap and the first Monday of August as a holiday. | phase 1b `oracle.py` | 27 |
| W2 | Phase 1b's policy with three of the desk's conventions left out: the minimum remaining balance, the fee cap and the rounding. Every wrong value of them in the mutant set fails at least one visible case. | phase 1b `oracle.py` | 28 |
| W3 | One module with four functions: `evaluate`, `earliest_settlement`, `payoff` and `statement_line`. Each has 8 visible and 24 holdout cases. | `w3_oracle.py` | 20 |

Each workload has the following:

- two reference implementations that agree on every candidate;
- single-defect mutants, each failing at least 2 holdout cases;
- 32 visible cases and 96 holdout cases.

The **evaluation set** is the 96 holdout cases of a private workload, generated with `--private-key` from a key that was never used before. Each workload gets its own key. The public workloads are used only for the calibrations, the live checks and harness checks.

The plan expected W1 to be about 60K tokens and W3 to have six operations. As built, W1 is about 58 KB (about 15K tokens) and W3 has four functions. The workloads as merged are what is registered.

## 3. Arms

Every arm uses the runner from PR 10 (`3f5569f`), unchanged since.

| Workload | Arm | `workflow` | `repair_attempts` | `repair_feedback` | `evaluator_rounds` | `max_model_calls` |
|---|---|---|---|---|---|---|
| W1 | I0 | inline | 0 | ids | 0 | 1 |
| W1 | T0 | tools | 0 | ids | 0 | 8 |
| W1 | T2 | tools | 2 | ids | 0 | 12 |
| W2 | I0 | inline | 0 | ids | 0 | 1 |
| W2 | I2 | inline | 2 | ids | 0 | 3 |
| W2 | I2o | inline | 2 | output | 0 | 3 |
| W3 | I0 | inline | 0 | ids | 0 | 1 |
| W3 | I2 | inline | 2 | ids | 0 | 3 |
| W3 | P2 | planner_workers (`workers: 4`) | 2 | ids | 0 | 11 |
| W3 | E2 | inline | 2 | ids | 1 | 5 |

These settings are common to every arm:

- `concurrency: 1`;
- `max_completion_tokens: 4000`;
- `slo_s: 120`, `request_timeout_s: 180`, `judge_timeout_s: 4`;
- `min_pass_rate: 0.7`, `max_critical_failures: 0`, `min_on_time_rate: 0`;
- the endpoint of amendment 01;
- cached input priced at the full input rate (amendment 02).

No case is marked critical.

`max_model_calls` gives T0 room to read the six relevant W1 fragments, at up to four per call, plus a final answer. P2 has one planning call, up to eight workers and two repairs. E2 has one call to write, two repairs, one review and one revision.

The main-run model and the cap are set by the authorisation amendment (07), not here.

## 4. Hypotheses and bars

The bars are those of section 6 of the pre-registration:

- 10 attempts per arm under each of seeds 1, 2 and 3, so 30 per arm;
- a "difference" is at least 10 percentage points of holdout acceptance over the 30 attempts, in the same direction under at least 2 of the 3 seeds;
- "matches" means the two arms differ by less than 10 points over the 30 attempts;
- an arm below 70% holdout acceptance is not ranked on cost.

Cost per accepted task is the runner's known cost divided by accepted attempts, at the rates of amendment 07.

- **H5 (W1, retrieval):** T0 matches or beats I0 on acceptance, and costs less per accepted task. T2 is reported against T0 as H1 was in phase 1.
- **H6 (W2, readable test output):** I2o beats I2 by at least 10 points, and the gain of I2 over I0 is smaller than the gain of I2o over I2.
- **H7 (W3, planning):** P2 matches I2 on acceptance, and P2's p95 latency is lower than I2's under at least 2 of the 3 seeds.
- **H8 (W3, review):** E2 beats I2 by at least 10 points.
- **H4 (each workload):** R accepts all 96 holdout cases of the private workload. If it does not, that workload stops before any paid call.

A hypothesis whose workload was dropped at calibration (section 5) is reported as "not tested: ceiling at calibration", with the count.

## 5. Calibration stop and live check

The steps for each workload, after R is scored:

1. **Calibration.** Arm I0 makes 10 attempts on the public workload, with the main-run model.
2. **Ceiling stop.** If 9 or more are accepted, the workload is dropped: its main run is not started, and its hypothesis is not tested.
3. **Reference calibration.** If amendment 07 names a second model for calibration, that model's I0 also makes 10 attempts on each public workload. This is reported for reference only and never drops a workload.
4. **Live check.** Each workload that is not dropped gets one attempt on the public workload with its most complex arm: T2 for W1, I2o for W2, P2 for W3. A live check that fails with a runner or sandbox error stops the run before the main run, and the run is void. A live check that only fails cases does not stop it.

Calibrations and live checks are excluded from every result.

## 6. Order of the main run

For seed 1, then 2, then 3, each workload still in runs in the order W1, W2, W3. Within a workload, the arms run in the order of the table in section 3. A stop by the spend guard voids the whole phase 2 run, as in phase 1b.

## 7. Void conditions

The void conditions in section 7 of the pre-registration apply. A phase 2 run is also void if any of the following happens:

- a private workload was generated with a key used before, or two workloads share a key;
- any file in `research/execution-pattern-phase2/`, in `research/execution-pattern-phase1b/oracle.py`, or in `profiler/` changed after the first phase 2 call;
- the calibration rule or the live-check rule was not applied as written;
- the spend guard stopped the run.

## 8. Outputs

Outputs are as in section 8 of the pre-registration and section 8 of amendment 03:

- results, reports, traces and private workloads stay outside the repository;
- a findings note with aggregate counts only, and no private case, may be added later in a pull request that names this file.

## 9. Limits

- **Drafter's choices.** Each workload is built for one pattern: the errata, the hidden conventions, and the four-function split. The mutants are the drafter's guesses at likely mistakes. A result says whether a pattern helps on this workload, not in general.
- **W1's checks.** W1's visible cases fail the superseded fee cap but not the missing August holiday. A repair arm can recover the cap from failing checks. It can recover the holiday only by reading the errata.
- **W2 needs a repair.** W2's conventions cannot be found in the specification, so I0 can only guess them. Its expected acceptance is low by design. H6 compares the two kinds of feedback, not repair against no repair.
- **Size.** Thirty attempts per arm can detect only large differences.
