# Amendment 08 to the execution-pattern pre-registration: phase 2b, a rerun with the harness fixed

*2026-12-21. **Post-data.** The phase 2 run under amendments 06 and 07 is finished, and its results are in [the phase 2 findings](execution-pattern-phase2-findings.md). Phase 2b is a new run, because its reason is phase 2's result: the harness, not the model, failed two arms, and a completion cap truncated W3. The workloads, arms, hypotheses, bars, order and void conditions of amendment 06 apply unchanged. Only the items in section 2 change. Phase 2's results stand as reported. Phase 2b results are compared only within phase 2b.*

## 1. Authorisation

The findings were reported, with the four fixes and an estimated spend of USD 3–5. The repository owner was then asked: "Fix the harness and rerun phase 2 on Haiku, under a new USD 10 cap?" On 2026-12-21 at 20:44 UTC, the owner chose this answer:

> "Fix, then rerun (cap USD 10)"

The cap is USD 10 for phase 2b alone. It covers R, the calibrations, the live checks and the main run. Phase 2's USD 2.84 does not count against it.

## 2. What changes

1. **Runner (PR 16, `905d9cc`).**
   - Up to 16 `read_spec` calls are served from one reply. The limit was 4.
   - A rejected reply names the check that failed (`rejection`).
   - Each reply's finish reason is recorded. Replies cut off at the cap are counted as `truncated_calls`.
2. **Completion cap.** `max_completion_tokens` rises from 4000 to 16000 for every arm and model. The guard's worst-case bound rises to 80000 input tokens per call. This bound only estimates spend.
3. **Stop on harness errors.** After each calibration (main-run and reference) and each live check, the run stops with exit 6, and is void, if any attempt ends in any of these:
   - a transport or HTTP error;
   - an arm format error: `invalid_tool_calls`, `invalid_plan`, `missing_or_oversized_code` or `unexpected_tool_calls`;
   - a reply cut off at the completion cap.

   Amendment 07 stopped only on transport errors, and only at the live checks. This is the fix for the live checks that let phase 2 continue with broken arms.
4. **Keys.** The private workloads are generated again with a new key, `key-phase2b`, never used before. The public workloads are generated again from the same public seeds.
5. **Script.** `run_phase2.py` carries these settings. Its cap comment names this amendment. Its arms, order, calibration stop and guard are otherwise unchanged.

Everything else from amendments 06 and 07 stays:
- the model `claude-haiku-5-5` for the main run, with `claude-sonnet-5-5` for reference calibrations only;
- the prices;
- the arms, H4 to H8, the bars, the calibration stop at 9 of 10 on the main-run model, and the void conditions.

The freeze of amendment 06, section 7, applies again from phase 2b's first call. It covers `profiler/`, `research/execution-pattern-phase2/` and `research/execution-pattern-phase1b/oracle.py`.

## 3. Not checked

- **Haiku 5.5's output limit.** That `claude-haiku-5-5` accepts `max_completion_tokens: 16000` has not been checked against the provider's documentation from here. If the endpoint refuses it, the first calibration ends in HTTP errors, and the run stops at no more than that calibration's cost.
- **The finish reason.** That the endpoint reports a capped reply as `finish_reason: "length"` is the OpenAI-compatible convention, and is not verified here. If it reports something else, truncation is not counted, and the findings will say so.

## 4. Expected spend

This estimate is not a bar.

- Phase 2 cost USD 2.84, with many W3 answers cut off at 4000 tokens.
- Longer answers and working tool and planner arms raise the cost. The estimate is USD 4–6, of which the Sonnet reference calibrations are about USD 1.5–2.5.
- The guard stops the run before it can pass USD 10.
