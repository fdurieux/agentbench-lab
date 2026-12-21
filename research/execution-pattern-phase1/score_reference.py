"""Score arm R (H4): the reference implementation on a workload's holdout, no model call.

Amendment 02. Uses the runner's own sandbox scorer (profiler.sandbox.Sandbox.evaluate),
the same one that scores agent arms. Prints counts only, never a case.

    python3 research/execution-pattern-phase1/score_reference.py --workload DIR
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from profiler.profile import load_workload
from profiler.sandbox import Sandbox

ORACLE = Path(__file__).resolve().parents[1] / "deterministic-workload-generation" / "oracle.py"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workload", type=Path, required=True)
    parser.add_argument("--judge-timeout-s", type=float, default=4)
    args = parser.parse_args()
    _, cases, hashes = load_workload(args.workload)
    holdout = [case for case in cases if case["split"] == "holdout"]
    sandbox = Sandbox(args.judge_timeout_s)
    sandbox.verify()
    results, status = sandbox.evaluate(ORACLE.read_text(encoding="utf-8"), holdout)
    passed = sum(results.values())
    print(json.dumps({"arm": "R", "holdout_cases": len(holdout), "passed": passed, "sandbox_status": status,
                      "h4_holds": status is None and passed == len(holdout),
                      "workload_cases_sha256": hashes["cases"]}))


if __name__ == "__main__":
    main()
