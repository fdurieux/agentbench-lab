# Execution-pattern study, phase 2: findings

*2026-12-21. Registered in amendments [06](execution-pattern-preregistration-amendment-06.md) and [07](execution-pattern-preregistration-amendment-07.md) (PRs 12 and 13, main 796b997). Run on the owner's machine in Debian bookworm, with model `claude-haiku-5-5`. Every count is over the private holdout of 96 cases, at 10 attempts × 3 seeds per arm. This note gives aggregates only; no case is shown.*

## Outcome

- The run finished (exit 0) and spent **USD 2.84 of the 10 cap**.
- **H4 holds.** R accepted 96/96 on W1, W2 and W3.
- Two hypotheses hold as registered (H6, H8). Two cannot be tested because the harness failed (H5, H7).
- A post-data diagnosis found that a **4000-token completion cap truncated most W3 answers**. This confounds H8 and every W3 comparison.

## Calibrations (public workload, I0 × 10; excluded from results)

| Workload | Haiku 5.5 (decides drop) | Sonnet 5.5 (reference) |
|---|---|---|
| W1 | 7/10 (kept) | 10/10 |
| W2 | 0/10 (kept) | 0/10 |
| W3 | 0/10 (kept) | 10/10 |

The three live checks failed (0/1 each). None of them failed on transport, so amendment 07's live-check rule did not stop the run. That rule was too narrow (see Lessons).

## Main run (accepted of 30)

| Workload | Arm | Seed 1 | Seed 2 | Seed 3 | Total | Cost USD |
|---|---|---|---|---|---|---|
| W1 | I0 inline | 7 | 10 | 8 | **25** | 0.127 |
| W1 | T0 tools | 0 | 0 | 0 | 0 | 0.011 |
| W1 | T2 tools + repair | 0 | 0 | 0 | 0 | 0.011 |
| W2 | I0 | 0 | 0 | 0 | 0 | 0.053 |
| W2 | I2 ids feedback | 0 | 0 | 0 | 0 | 0.192 |
| W2 | I2o output feedback | 6 | 4 | 5 | **15** | 0.196 |
| W3 | I0 | 0 | 0 | 0 | 0 | 0.073 |
| W3 | I2 | 2 | 0 | 3 | 5 | 0.229 |
| W3 | P2 planner + workers | 1 | 0 | 0 | 1 | 0.109 |
| W3 | E2 repair + evaluator | 6 | 4 | 3 | **13** | 0.347 |

The calibrations and checks cost USD 1.50 of the 2.84.

## Hypotheses

- **H5 (W1: retrieval beats inline at lower cost): not tested, harness fault.**
  - All 60 T0/T2 attempts and the T2 live check ended `invalid_tool_calls` on the first reply. Each reply was about 400 output tokens, and no tool ever ran.
  - The runner refuses a reply that asks for more than 4 tool calls at once. With 31 fragments, Haiku very likely asked for more. This is inferred, not proven: the trace records neither the count nor the rejection reason.
  - Repairs never applied, so T2 behaved like T0.
- **H6 (W2: output feedback beats id-only feedback by ≥10 points, and id-only gains less over I0): holds.**
  - I2o accepted 15/30 and I2 0/30, a 50-point difference in the same direction in all 3 seeds.
  - I2's gain over I0 was 0.
  - I2o is below the 70% floor, so it is not ranked on cost.
- **H7 (W3: planner–workers matches I2 with lower p95): not tested, harness fault.**
  - 27 of 30 P2 attempts ended `invalid_plan`. Every one of those planner replies hit exactly 4000 output tokens, so the JSON plan was cut off.
- **H8 (W3: E2 beats I2 by ≥10 points): holds as registered, but confounded.**
  - E2 accepted 13/30 and I2 5/30, 26.7 points. E2 led in seeds 1 and 2; seed 3 was a tie.
  - Diagnosis afterwards: every W3 I0 answer, and every failed I2 call, stopped at exactly 4000 output tokens, so the file was truncated and could not run. I2's passing attempts were the ones whose output stayed under the cap.
  - E2 makes more calls, so it has more chances at a complete file. Its advantage may come from surviving truncation rather than from the review itself. This finding does not support "a reviewer helps" in general.

## Lessons for the harness (made after this note, under amendment 08)

1. **The completion cap.** `max_completion_tokens: 4000` fits one function but not W3's four. A rerun needs about 16000.
2. **The tool-call limit.** Allowing at most 4 tool calls per reply suits 2 fragments, not 31. Either raise it, for example to 16, or serve the first N calls and tell the model about the rest.
3. **Recording rejections.** `invalid_tool_calls` and `invalid_plan` should record which check failed and the reply's stop reason in the span.
4. **The live check.** It should also stop on the arm's own format errors (`invalid_tool_calls`, `invalid_plan`, `missing_or_oversized_code`) and on a reply at the completion cap, not only on transport errors.
5. **Feedback still matters.** W2 shows that a repair message naming failed checks is worth nothing when the rule is unwritten, while showing the expected output is worth a lot. That result does not depend on the faults above.

## What a rerun (phase 2b) would take

- A new amendment, labelled post-data, with fixes 1–4. The code fixes would come in their own PR, with fixture tests.
- New private keys.
- The same arms, hypotheses and bars.
- Estimated spend: about USD 3–5 on Haiku, inside a USD 10 cap. A rerun is a new paid run and needs its own authorisation.
