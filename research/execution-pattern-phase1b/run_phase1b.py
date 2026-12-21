"""Run phase 1b of the execution-pattern pre-registration (amendment 03) under a hard spend cap.

Phase 1b repeats phase 1's arms, model settings and bars on the harder policy v2 workload.
It refuses to run until an authorisation amendment has quoted the repository owner's
written authorisation and set CAP_USD below. Order of steps, each a stop point:

1. Score arm R (oracle.py) on the private holdout with the runner's sandbox. Exit 4 if
   it fails any case (H4).
2. Calibration: arm I0, 10 attempts, on the public workload. Exit 5 if 9 or more are
   accepted: the workload is at the ceiling again and the main run is not started.
3. Live check: arm T2, one attempt, on the public workload.
4. Main run: arms I0, I2, T0, T2 under seeds 1, 2 and 3, 10 attempts each, on the
   private workload.

Before each invocation the guard adds that invocation's worst case to what has been
spent so far and stops (exit 3) if the sum would pass the cap. A stopped run is void.

    python3 research/execution-pattern-phase1b/run_phase1b.py \
        --public-workload out/phase1b-public \
        --private-workload "$HOME/.agentbench-private/workload-phase1b" \
        --out "$HOME/.agentbench-private/phase1b"

The API key is read by the runner from the variable named in API_KEY_ENV. This script
never reads or prints it.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]

CAP_USD = 10.0  # amendment 04: the owner's written authorisation, 2026-12-21 14:48 UTC
MODEL = "claude-sonnet-5-5"
# Amendment 05: Haiku 5.5 may run the calibration step only (--model claude-haiku-5-5 --calibration-only).
CALIBRATION_ONLY_MODELS = {"claude-haiku-5-5": {"input_per_million": 0.1, "cached_input_per_million": 0.1,
                                                "output_per_million": 0.5}}
ENDPOINT = "https://api.anthropic.com/v1/chat/completions"
API_KEY_ENV = "ANTHROPIC_API_KEY"
PRICING = {"input_per_million": 2.0, "cached_input_per_million": 2.0, "output_per_million": 10.0}
MAX_COMPLETION_TOKENS = 4000
MAX_INPUT_TOKENS_PER_CALL = 12000  # bound used only for the guard's worst case
SEEDS = (1, 2, 3)
REPETITIONS = 10
ARMS = (  # id, workflow, repair_attempts, max_model_calls
    ("I0", "inline", 0, 1),
    ("I2", "inline", 2, 3),
    ("T0", "tools", 0, 3),
    ("T2", "tools", 2, 5),
)
CALIBRATION_ARM, CALIBRATION_REPETITIONS, CEILING_ACCEPTED = "I0", 10, 9
CHECK_ARM = "T2"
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


def use_model(model, pricing):
    global MODEL, PRICING, WORST_PER_CALL
    MODEL, PRICING = model, pricing
    WORST_PER_CALL = (MAX_INPUT_TOKENS_PER_CALL * PRICING["input_per_million"]
                      + MAX_COMPLETION_TOKENS * PRICING["output_per_million"]) / 1_000_000


def worst_case(arm, repetitions):
    return repetitions * arm[3] * WORST_PER_CALL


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
                    "--workload", str(workload), "--out", str(run_dir)], check=True, cwd=REPO)
    row = json.loads((run_dir / "results.json").read_text())["variants"][0]
    total += row["known_cost_usd"]
    print(f"{label}: accepted {row['accepted']}/{row['attempts']}, cost {row['known_cost_usd']:.4f} USD, "
          f"cumulative {total:.4f} USD", flush=True)
    return total, row


def score_reference(workload):
    sys.path.insert(0, str(REPO))
    from profiler.profile import load_workload
    from profiler.sandbox import Sandbox
    _, cases, hashes = load_workload(workload)
    holdout = [case for case in cases if case["split"] == "holdout"]
    sandbox = Sandbox(SETTINGS["judge_timeout_s"])
    sandbox.verify()
    results, status = sandbox.evaluate((HERE / "oracle.py").read_text(encoding="utf-8"), holdout)
    passed = sum(results.values())
    return {"arm": "R", "holdout_cases": len(holdout), "passed": passed, "sandbox_status": status,
            "h4_holds": status is None and passed == len(holdout), "workload_cases_sha256": hashes["cases"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--public-workload", type=Path, required=True)
    parser.add_argument("--private-workload", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="new directory outside the repository")
    parser.add_argument("--model", default=MODEL, choices=[MODEL, *CALIBRATION_ONLY_MODELS])
    parser.add_argument("--calibration-only", action="store_true",
                        help="score R and run the calibration step only, then stop")
    args = parser.parse_args()
    if args.model != MODEL:
        if not args.calibration_only:
            sys.exit(f"{args.model} is authorised for the calibration step only (amendment 05)")
        use_model(args.model, CALIBRATION_ONLY_MODELS[args.model])
    if CAP_USD is None:
        sys.exit("No paid call is authorised for phase 1b. An authorisation amendment must set CAP_USD first.")
    if args.out.resolve().is_relative_to(REPO) or args.private_workload.resolve().is_relative_to(REPO):
        sys.exit("private workload and results must be outside the repository")
    manifest = json.loads((args.private_workload / "manifest.json").read_text())
    if manifest.get("mode") != "private":
        sys.exit("the evaluation workload must be generated in private mode")
    args.out.mkdir(parents=True, exist_ok=False)
    reference = score_reference(args.private_workload)
    (args.out / "reference.json").write_text(json.dumps(reference))
    if not reference["h4_holds"]:
        print("STOP: the reference implementation fails the holdout (H4). Examine the workload.", flush=True)
        sys.exit(4)
    arms = {arm[0]: arm for arm in ARMS}
    total, row = invoke(arms[CALIBRATION_ARM], 0, CALIBRATION_REPETITIONS, args.public_workload, args.out,
                        "calibration-public", 0.0)
    if row["accepted"] >= CEILING_ACCEPTED:
        (args.out / "spend.json").write_text(json.dumps({"total_usd": total, "cap_usd": CAP_USD, "stopped": "ceiling", "model": MODEL}))
        print(f"STOP: calibration accepted {row['accepted']}/{row['attempts']}, at or above "
              f"{CEILING_ACCEPTED}. The workload is at the ceiling; the main run is not started.", flush=True)
        sys.exit(5)
    if args.calibration_only:
        (args.out / "spend.json").write_text(json.dumps({"total_usd": total, "cap_usd": CAP_USD,
                                                         "stopped": "calibration-only", "model": MODEL}))
        print(f"Calibration only ({MODEL}): accepted {row['accepted']}/{row['attempts']}, below the ceiling. "
              "The main run needs its own authorisation.", flush=True)
        return
    total, _ = invoke(arms[CHECK_ARM], 0, 1, args.public_workload, args.out, "check-public", total)
    for seed in SEEDS:
        for arm in ARMS:
            total, _ = invoke(arm, seed, REPETITIONS, args.private_workload, args.out, f"seed{seed}-{arm[0]}", total)
    (args.out / "spend.json").write_text(json.dumps({"total_usd": total, "cap_usd": CAP_USD}))
    print(f"Done. Total estimated spend {total:.4f} USD of {CAP_USD:.2f}.", flush=True)


if __name__ == "__main__":
    main()
