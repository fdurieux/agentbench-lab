# Execution pattern, phase 2 workloads

Phase 1 and phase 1b reached the ceiling: every arm passed every case on policy-type tasks, so rule difficulty did not separate the execution patterns. Phase 2 changes the kind of work instead. All three workloads are synthetic.

| Workload | What changes | Reference implementations | Mutants |
|---|---|---|---|
| W1 | Phase 1b's quote policy split over 31 fragments (~58 KB). Most fragments describe neighbouring operations, and an errata register overrides two values in the quote fragments: the fee cap and the first Monday of August as a holiday. Read through `spec.json` and the `read_spec` tool, or inline. | phase 1b `oracle.py`, `independent.py` | phase 1b's 25 + 2 superseded values |
| W2 | Phase 1b's policy with three of the desk's conventions left out: the minimum remaining balance, the fee cap and the fee rounding. The visible checks define them, and each wrong value of them fails at least one visible case. | phase 1b `oracle.py`, `independent.py` | phase 1b's 25 + 3 wrong values |
| W3 | One module with four functions: the quote, `earliest_settlement`, `payoff` and `statement_line`, 8 visible and 24 holdout cases each. | `w3_oracle.py`, `w3_independent.py` | 6 quote + 14 new |

`generate.py` builds each workload. It stops if the two reference implementations disagree on any candidate, or if any mutant fails fewer than two holdout cases. Private mode draws the holdout from a pool seeded by an HMAC of a local key, and refuses a key or an output directory inside the repository:

```bash
python3 research/execution-pattern-phase2/generate.py --workload w1 --out out/phase2-w1
python3 research/execution-pattern-phase2/generate.py --workload w3 \
    --private-key "$HOME/.agentbench-private/key-phase2" --out "$HOME/.agentbench-private/phase2-w3"
```

Arm R, the reference, is phase 1b's `oracle.py` for W1 and W2 and `w3_oracle.py` for W3. Each passes all 128 cases in the sandbox (`tests/test_phase2_workloads.py`). The visible cases are public, so no workload claims they are unseen. The pre-registration of the phase 2 run is a separate amendment, written before any paid call.

`run_phase2.py` runs phase 2 as registered in amendments 06 and 07, and phase 2b under amendment 08, each under a USD 10 cap: R, calibrations, live checks and the main run, with a spend guard before each invocation.
