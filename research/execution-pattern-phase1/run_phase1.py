"""Run phase 1 of the execution-pattern pre-registration under a hard spend cap.

Amendment 01 (docs/research/execution-pattern-preregistration-amendment-01.md) fixes
every value below. Each arm and seed is a separate runner invocation with one variant.
Before each invocation the guard adds that invocation's worst-case cost to what has
been spent so far, and stops if the sum would pass the cap. A stopped run is void.

Usage (from the repository root, on a sandbox-capable Linux host):

    python3 research/execution-pattern-phase1/run_phase1.py \
        --public-workload out/compact-public \
        --private-workload "$HOME/.agentbench-private/workload-v1" \
        --out "$HOME/.agentbench-private/phase1"

The API key is read by the runner from the variable named in API_KEY_ENV.
This script never reads or prints it.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

CAP_USD = 10.0
MODEL = "claude-sonnet-5-5"
ENDPOINT = "https://api.anthropic.com/v1/chat/completions"
API_KEY_ENV = "ANTHROPIC_API_KEY"
# Amendment 02: cached input priced at the full input rate, so a missing cached count is
# a complete (upper-bound) cost and the guard counts the upper bound as spent.
PRICING = {"input_per_million": 2.0, "cached_input_per_million": 2.0, "output_per_million": 10.0}
MAX_COMPLETION_TOKENS = 4000
MAX_INPUT_TOKENS_PER_CALL = 8000  # bound used only for the guard's worst case
SEEDS = (1, 2, 3)
REPETITIONS = 10
ARMS = (  # id, workflow, repair_attempts, max_model_calls
    ("I0", "inline", 0, 1),
    ("I2", "inline", 2, 3),
    ("T0", "tools", 0, 3),
    ("T2", "tools", 2, 5),
)
CHECK_ARM = "T2"  # the live check: one attempt on the public workload, excluded from results
SETTINGS = {
    "mode": "live", "slo_s": 120, "request_timeout_s": 180, "judge_timeout_s": 4,
    "min_pass_rate": 0.7, "min_on_time_rate": 0, "max_critical_failures": 0,
}
WORST_PER_CALL = (MAX_INPUT_TOKENS_PER_CALL * PRICING["input_per_million"]
                  + MAX_COMPLETION_TOKENS * PRICING["output_per_million"]) / 1_000_000


def variant(arm):
    arm_id, workflow, repairs, calls = arm
    return {
        "id": arm_id, "model": MODEL, "workflow": workflow, "endpoint": ENDPOINT,
        "api_key_env": API_KEY_ENV, "runtime": "Anthropic API, OpenAI-compatible endpoint",
        "hardware": "provider-hosted", "concurrency": 1, "repair_attempts": repairs,
        "max_model_calls": calls, "parameters": {"max_completion_tokens": MAX_COMPLETION_TOKENS},
        "pricing": PRICING,
    }


def worst_case(arm, repetitions):
    return repetitions * arm[3] * WORST_PER_CALL


def spent(results_path):
    data = json.loads(results_path.read_text())
    return sum(row["known_cost_usd"] for row in data["variants"])


def invoke(arm, seed, repetitions, workload, out_root, label, total):
    worst = worst_case(arm, repetitions)
    if total + worst > CAP_USD:
        print(f"STOP before {label}: spent {total:.2f} + worst case {worst:.2f} > cap {CAP_USD:.2f}. "
              "The run is void.", flush=True)
        sys.exit(3)
    run_dir = out_root / label
    config_path = out_root / f"{label}.config.json"
    config = SETTINGS | {"baseline": arm[0], "repetitions": repetitions, "seed": seed, "variants": [variant(arm)]}
    config_path.write_text(json.dumps(config, indent=2))
    subprocess.run([sys.executable, "-m", "profiler", "run", "--config", str(config_path),
                    "--workload", str(workload), "--out", str(run_dir)], check=True)
    cost = spent(run_dir / "results.json")
    print(f"{label}: cost {cost:.4f} USD, cumulative {total + cost:.4f} USD", flush=True)
    return total + cost


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--public-workload", type=Path, required=True)
    parser.add_argument("--private-workload", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="new directory outside the repository")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    if args.out.resolve().is_relative_to(repo) or args.private_workload.resolve().is_relative_to(repo):
        sys.exit("private workload and results must be outside the repository")
    args.out.mkdir(parents=True, exist_ok=False)
    # Amendment 02: score arm R (H4) before any paid call; stop if it fails.
    reference = subprocess.run([sys.executable, str(Path(__file__).with_name("score_reference.py")),
                                "--workload", str(args.private_workload)],
                               check=True, capture_output=True, text=True).stdout
    (args.out / "reference.json").write_text(reference)
    if not json.loads(reference)["h4_holds"]:
        print("STOP: the reference implementation fails the holdout (H4). Examine the workload.", flush=True)
        sys.exit(4)
    total = 0.0
    check = next(arm for arm in ARMS if arm[0] == CHECK_ARM)
    total = invoke(check, 0, 1, args.public_workload, args.out, "check-public", total)
    for seed in SEEDS:
        for arm in ARMS:
            total = invoke(arm, seed, REPETITIONS, args.private_workload, args.out, f"seed{seed}-{arm[0]}", total)
    (args.out / "spend.json").write_text(json.dumps({"total_usd": total, "cap_usd": CAP_USD}))
    print(f"Done. Total estimated spend {total:.4f} USD of {CAP_USD:.2f}.", flush=True)


if __name__ == "__main__":
    main()
