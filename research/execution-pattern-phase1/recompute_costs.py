"""Recompute phase 1 costs at the full input rate from the tokens the runner recorded.

Amendment 02 (post-data). The endpoint reported no cached-token count, so the runner
priced all input at the cache-read rate and marked cost incomplete. This prices every
reported input token at the full input rate: an upper bound, complete where every call
reported usage. Prints aggregates per arm only.

    python3 research/execution-pattern-phase1/recompute_costs.py --runs DIR
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

INPUT_PER_MILLION = 2.0
OUTPUT_PER_MILLION = 10.0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, required=True, help="the phase 1 output directory")
    args = parser.parse_args()
    arms = defaultdict(lambda: {"attempts": 0, "accepted": 0, "input": 0, "output": 0, "complete": True})
    for results in sorted(args.runs.glob("seed*-*/results.json")):
        data = json.loads(results.read_text())
        for arm, attempts in data["attempts"].items():
            row = arms[arm]
            for attempt in attempts:
                row["attempts"] += 1
                row["accepted"] += bool(attempt["accepted"])
                row["input"] += attempt["reported_input_tokens"]
                row["output"] += attempt["reported_output_tokens"]
                row["complete"] &= attempt["calls_with_usage"] == attempt["model_calls"]
    out = {}
    for arm, row in sorted(arms.items()):
        cost = (row["input"] * INPUT_PER_MILLION + row["output"] * OUTPUT_PER_MILLION) / 1_000_000
        out[arm] = row | {"cost_usd_upper_bound": round(cost, 6),
                          "cost_per_accepted_usd": round(cost / row["accepted"], 6) if row["accepted"] else None}
    out["total_usd_upper_bound"] = round(sum(v["cost_usd_upper_bound"] for v in out.values()), 6)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
