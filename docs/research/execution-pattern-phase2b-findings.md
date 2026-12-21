# Execution-pattern study, phase 2b: findings

*2026-12-21. Registered in [amendment 08](execution-pattern-preregistration-amendment-08.md) (PR 17, main dba4098), with the runner fixes of PR 16. Run on the owner's machine in Debian bookworm, with `claude-haiku-5-5` as the main-run model and `claude-sonnet-5-5` for the reference calibrations only. The holdout is private, 96 cases per workload. This note gives aggregates only; no case is shown.*

## Outcome

- The run finished (exit 0) and spent **USD 1.96 of the 10 cap**. No stop rule fired.
- **H4 holds:** R accepted 96/96 on W1, W2 and W3.
- **W1 and W3 were dropped at calibration (ceiling).** With a 16000-token completion cap, Haiku's one-call answer accepted 10/10 on both. So H5 (retrieval), H7 (planning) and H8 (review) are **not tested**: the workloads are at the ceiling for this model.
- **H6 holds again, more strongly:** on W2, output feedback accepted 23/30, against 0/30 for id-only feedback and 0/30 for one call.
- No reply reached the 16000-token cap (`truncated_calls` 0 everywhere), and no reply was rejected for format.

## Calibrations (public workload, I0 × 10; excluded from results)

| Workload | Haiku 5.5 (decides drop) | Sonnet 5.5 (reference) |
|---|---|---|
| W1 | 10/10 (dropped) | 10/10 |
| W2 | 0/10 (kept) | 0/10 |
| W3 | 10/10 (dropped) | 10/10 |

The W2 live check (I2o, one attempt) failed its cases without a harness error, so the run went on as registered.

## Main run: W2 only (accepted of 10 per seed)

| Arm | Seed 1 | Seed 2 | Seed 3 | Total | Cost USD | p95 s (seeds) |
|---|---|---|---|---|---|---|
| I0, one call | 0 | 0 | 0 | 0/30 | 0.053 | 12.5–13.2 |
| I2, repair with failing check names | 0 | 0 | 0 | 0/30 | 0.217 | 49.3–51.2 |
| I2o, repair with expected output shown | 8 | 7 | 8 | **23/30** | 0.191 | 41.8–44.5 |

- **H6 holds.** I2o beats I2 by 76.7 points, in the same direction in all three seeds. I2's gain over I0 is 0.
- I2o passes the 70% floor (76.7%), at a cost per accepted task of about **USD 0.0083**. I0 and I2 are below the floor and are not ranked.
- I2o's failures (7/30) are code that did not run (`candidate_execution_error`); I2's are a mix of wrong answers and code that did not run.

## What phases 2 and 2b say together

1. **The truncation was the W3 result.** In phase 2, W3's one-call answers failed because a 4000-token cap cut them off. With 16000 tokens, the same answers pass 10/10, so phase 2's H8 "evidence" (E2 13/30 vs I2 5/30) came from truncation, not from the review step. It should not be cited as support for a reviewer.
2. **When the whole specification fits in the prompt, Haiku 5.5 and Sonnet 5.5 succeed in one call.** That holds even for a 31-part manual with an errata list, and for a module with four functions. Retrieval, planning and review had nothing to win on these workloads. This repeats phase 1 and phase 1b.
3. **What separates the patterns is information that is not in the prompt.** When a rule is unwritten and only the checks reveal it (W2), repair helps only if the repair message shows the expected output. Naming the failing checks alone gives nothing (0/30 in both phases). Phase 2 gave 15/30 at a 4000-token cap and phase 2b 23/30 at 16000.
4. **The harness fixes are not yet proven live.** W1 and W3 were dropped, so the tools and planner arms never ran in phase 2b. The fixes (16 tool calls per reply, rejection reasons, finish reasons) are proven only by fixture tests.

## Practical reading for agent work

- Prefer giving the whole relevant specification inline when it fits. Do not add tool retrieval, planning or a reviewer by default.
- Make repair loops show the failing input, the expected output and the actual output. Check names alone are not enough.
- Set the completion limit well above the expected answer, and record when an answer is cut off. A silent cap can fake a difference between patterns.

## Limits

- One model family, synthetic workloads built by the drafter, 30 attempts per arm.
- The ceiling on W1 and W3 means this run cannot say whether retrieval, planning or review help on work that does *not* fit one prompt. A test of that needs a workload larger than the context window, or one with information only tools can reach.
