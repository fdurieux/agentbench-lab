# Phase 1b: a harder workload for the execution-pattern comparison

Pre-registered in [amendment 03](../../docs/research/execution-pattern-preregistration-amendment-03.md). Synthetic data only.

| File | Purpose |
|---|---|
| `spec/` | The brief, policy v2 and OpenAPI contract given to the model |
| `oracle.py` | Reference implementation A (`datetime`), arm R |
| `independent.py` | Reference implementation B, written apart (day numbers, integer rounding) |
| `mutants.py` | 25 single-defect wrong implementations used to gate the holdout |
| `generate.py` | Builds a workload: 32 visible cases (coverage only) and 96 holdout cases (every mutant fails at least two) |
| `run_phase1b.py` | Runs phase 1b under a spend cap; refuses until an authorisation amendment sets `CAP_USD` |

```sh
# Public development workload (calibration, live check, harness checks)
python3 research/execution-pattern-phase1b/generate.py --out out/phase1b-public

# Private evaluation workload, with a new key that was never used before
umask 077
python3 -c 'import secrets, pathlib; p=pathlib.Path.home()/".agentbench-private"/"key-phase1b"; p.open("xb").write(secrets.token_bytes(32))'
python3 research/execution-pattern-phase1b/generate.py \
    --private-key "$HOME/.agentbench-private/key-phase1b" \
    --out "$HOME/.agentbench-private/workload-phase1b"

# Checks (no sandbox, no model call)
python3 -m unittest tests.test_phase1b -v
```
