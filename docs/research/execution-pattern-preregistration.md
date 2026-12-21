# Pre-registration: does a simpler execution pattern give the lowest cost per accepted task?

*Status: proposed. Nothing in it has been run. Written against `c8ea596`. Once this file is merged it is never edited. Any change is a dated amendment file beside it, and the amendment is labelled post-data if any result already exists. The bars in section 6 are fixed before any run and are never chosen after seeing a result. No paid model call is made unless the repository owner's written authorisation is first quoted in an amendment.*

## 1. Question

For a bounded code-generation task, does each added execution step (spec retrieval through tools, a repair loop on visible checks, and later a separate planner or evaluator) raise holdout acceptance by more than it raises cost per accepted task? Or does a simpler pattern do as well?

The wider question is whether the characteristics of a unit of work can predict which pattern is best. This file pre-registers only phase 1, which the runner supports today. Phase 2 needs runner work first (section 9).

## 2. Hypotheses (phase 1)

- **H1. Repair loop.** On the holdout split, a variant with `repair_attempts: 2` has a higher acceptance rate than the same variant with `repair_attempts: 0`.
- **H2. Cost of the loop.** H1's gain in acceptance is larger, in relative terms, than its increase in estimated cost per accepted task.
- **H3. Retrieval.** `workflow: tools` and `workflow: inline` do not differ in holdout acceptance by more than the margin in section 6. The spec is small enough to give up front.
- **H4. Deterministic reference.** The reference implementation (`research/deterministic-workload-generation/oracle.py`) accepts every case at zero model cost. No agent arm beats it on cost per accepted task, so the agent arms are compared with each other and not with it.

## 3. Arms (phase 1)

The same model, endpoint, model revision, prompt templates, `concurrency: 1` and pricing table are used in every arm, and all of them are recorded in the run manifest before the first call.

| Arm | `workflow` | `repair_attempts` |
|---|---|---|
| I0 | `inline` | 0 |
| I2 | `inline` | 2 |
| T0 | `tools` | 0 |
| T2 | `tools` | 2 |
| R | the reference implementation, scored by the same scorer | none |

## 4. Workload

- **Development:** the public compact workload (`python -m workload_tools.compact --out out/compact-public`): 48 visible and 96 holdout cases. It is used only for the fixture smoke test and for checking the harness.
- **Evaluation:** a private compact workload made with a new key, kept outside the repository as `workload_tools/README.md` says. Its 96 holdout cases are the evaluation set. No arm, and nobody who changes a prompt or a setting, sees them before the run. If a candidate sees any private case, the pool is void (section 7).
- Before the first call, a checksum of the manifest and of every spec file is saved outside the repository with the run.
- This workload is one policy domain with sequential rule ordering. Phase 1 therefore says nothing about decomposable or parallelisable work. That is phase 2.

## 5. Measures

- **Primary:** holdout acceptance rate per arm. An attempt is accepted only if it passes every holdout check, scored by the independent final scoring and never by the agent.
- **Cost per accepted task:** the runner's estimated cost (including failed attempts) divided by the number of accepted attempts. Arms are ranked on cost only where usage is complete.
- **Secondary:** critical failures, on-time acceptance against `slo_s`, delivery time p95, and repairs used per attempt.
- **Descriptive only:** accuracy by difficulty from `workload_tools.calibrate`. Cases are correlated, so it is not reported as a confidence interval.

## 6. Bars (fixed now)

- **Repetitions:** `repetitions: 10` per arm, run under three seeds (1, 2 and 3), which gives 30 attempts per arm. Each seed uses a fresh output directory.
- **H1 holds** only if I2 beats I0 and T2 beats T0 on holdout acceptance by at least 10 percentage points over the 30 attempts, and in the same direction under at least 2 of the 3 seeds.
- **H2 holds** only if, for each pair in H1, the relative gain in acceptance is larger than the relative increase in cost per accepted task.
- **H3 holds** only if I0 and T0, and also I2 and T2, differ in holdout acceptance by less than 10 percentage points.
- **H4 holds** if R accepts all 96 holdout cases. If it does not, the run stops and the workload is examined before anything else is reported.
- **Quality floor:** an arm below 70% holdout acceptance is not ranked on cost.
- **Eligibility settings in the config:** `min_pass_rate: 0.7`, `max_critical_failures: 0`, counted over all attempts of an arm. `slo_s` is set from the fixture smoke test and recorded in the manifest before the first model call.

## 7. Void conditions

A run is void if any of the following happens:

- the holdout set, its oracle, a prompt or a setting changed after the first model call;
- any arm saw a private case;
- the model or its revision differed between arms;
- the fixture smoke test or the sandbox check failed.

A void run is reported as void. It is replaced only by a new run under a new amendment.

## 8. Outputs

The following stay outside the public repository:

- each seed's `results.json`, `report.md` and `traces.otlp.json`;
- the calibration report;
- a short findings note that says which hypotheses held, with the counts behind every rate.

Only the findings note, with aggregate counts and no private cases, may be added to the repository afterwards, in a pull request that names this file.

## 9. Phase 2 (not pre-registered here)

Planner-and-worker and separate-evaluator arms need multi-agent support in the runner, which is outside this release. Workloads with independent, decomposable subtasks and with missing context are also needed. Each one needs its own pull request and its own pre-registration amendment, before any phase 2 run.
