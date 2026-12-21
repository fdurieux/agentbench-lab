"""Run phase 2 of the execution-pattern pre-registration (amendment 06) under a hard spend cap.

Phase 2b (amendment 08) reruns it with the runner fixes of PR 16, a 16000-token completion
cap, and a stop on any runner, format or truncation error in a calibration or live check.

CAP_USD, the main-run model and the reference-calibration model are set by amendment 07,
which quotes the repository owner's written authorisation. Steps, each a stop point:

1. Score arm R on each private workload's holdout. Exit 4 if any workload fails a case (H4).
2. For each workload: calibration, arm I0 x 10 on the public workload with the main-run
   model. 9 or more accepted drops the workload. Then the reference calibration with the
   second model, for the record only.
3. Live check: one attempt of the workload's most complex arm on the public workload.
   A runner or sandbox error stops the run (exit 6) and the run is void.
4. Main run: seeds 1, 2, 3; workloads W1, W2, W3 still in; arms in amendment 06's order;
   10 attempts each, on the private workloads.

Before each invocation the guard adds that invocation's worst case to what has been spent
so far and stops (exit 3) if the sum would pass the cap. A stopped run is void. If every
workload is dropped, the script exits 5 after step 2.

    python3 research/execution-pattern-phase2/run_phase2.py \
        --public out/phase2-public --private "$HOME/.agentbench-private/phase2" \
        --out "$HOME/.agentbench-private/phase2-run"

`--public` and `--private` each hold w1/, w2/ and w3/ from generate.py. The API key is read
by the runner from the variable named in API_KEY_ENV; this script never reads or prints it.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]

CAP_USD = 10.0  # amendment 08: the owner's choice "Fix, then rerun (cap USD 10)", 2026-12-21 20:44 UTC
MAIN_MODEL = "claude-haiku-5-5"
REFERENCE_MODEL = "claude-sonnet-5-5"  # calibration for the record only (amendment 06, section 5.3)
PRICING = {
    "claude-haiku-5-5": {"input_per_million": 0.1, "cached_input_per_million": 0.1, "output_per_million": 0.5},
    "claude-sonnet-5-5": {"input_per_million": 2.0, "cached_input_per_million": 2.0, "output_per_million": 10.0},
}
ENDPOINT = "https://api.anthropic.com/v1/chat/completions"
API_KEY_ENV = "ANTHROPIC_API_KEY"
MAX_COMPLETION_TOKENS = 16000  # amendment 08 (4000 under amendment 07)
MAX_INPUT_TOKENS_PER_CALL = 80000  # bound used only for the guard's worst case
SEEDS = (1, 2, 3)
REPETITIONS = 10
WORKLOADS = ("w1", "w2", "w3")
REFERENCES = {"w1": REPO / "research" / "execution-pattern-phase1b" / "oracle.py",
              "w2": REPO / "research" / "execution-pattern-phase1b" / "oracle.py",
              "w3": HERE / "w3_oracle.py"}
ARMS = {  # id, workflow, repair_attempts, repair_feedback, evaluator_rounds, max_model_calls
    "w1": (("I0", "inline", 0, "ids", 0, 1), ("T0", "tools", 0, "ids", 0, 8), ("T2", "tools", 2, "ids", 0, 12)),
    "w2": (("I0", "inline", 0, "ids", 0, 1), ("I2", "inline", 2, "ids", 0, 3), ("I2o", "inline", 2, "output", 0, 3)),
    "w3": (("I0", "inline", 0, "ids", 0, 1), ("I2", "inline", 2, "ids", 0, 3),
           ("P2", "planner_workers", 2, "ids", 0, 11), ("E2", "inline", 2, "ids", 1, 5)),
}
CHECK_ARM = {"w1": "T2", "w2": "I2o", "w3": "P2"}
CALIBRATION_ARM, CALIBRATION_REPETITIONS, CEILING_ACCEPTED = "I0", 10, 9
WORKERS = 4
SETTINGS = {
    "mode": "live", "slo_s": 120, "request_timeout_s": 180, "judge_timeout_s": 4,
    "min_pass_rate": 0.7, "min_on_time_rate": 0, "max_critical_failures": 0,
}


def worst_per_call(model):
    rates = PRICING[model]
    return (MAX_INPUT_TOKENS_PER_CALL * rates["input_per_million"]
            + MAX_COMPLETION_TOKENS * rates["output_per_million"]) / 1_000_000


def variant(arm, model):
    arm_id, workflow, repairs, feedback, rounds, calls = arm
    return {
        "id": arm_id, "model": model, "workflow": workflow, "endpoint": ENDPOINT,
        "api_key_env": API_KEY_ENV, "runtime": "Anthropic API, OpenAI-compatible endpoint",
        "hardware": "provider-hosted", "concurrency": 1, "repair_attempts": repairs,
        "repair_feedback": feedback, "evaluator_rounds": rounds, "workers": WORKERS,
        "max_model_calls": calls, "parameters": {"max_completion_tokens": MAX_COMPLETION_TOKENS},
        "pricing": PRICING[model],
    }


class Ledger:
    def __init__(self, out):
        self.out, self.total, self.steps = out, 0.0, []

    def save(self, **extra):
        (self.out / "spend.json").write_text(json.dumps(
            {"total_usd": self.total, "cap_usd": CAP_USD, "main_model": MAIN_MODEL, "steps": self.steps} | extra,
            indent=2))

    def invoke(self, arm, model, seed, repetitions, workload, label, check=False):
        worst = repetitions * arm[5] * worst_per_call(model)
        if self.total + worst > CAP_USD:
            self.save(stopped="guard")
            print(f"STOP before {label}: spent {self.total:.2f} + worst case {worst:.2f} > cap {CAP_USD:.2f}. "
                  "The run is void.", flush=True)
            sys.exit(3)
        run_dir = self.out / label
        config_path = self.out / f"{label}.config.json"
        config = SETTINGS | {"baseline": arm[0], "repetitions": repetitions, "seed": seed,
                             "variants": [variant(arm, model)]}
        config_path.write_text(json.dumps(config, indent=2))
        done = subprocess.run([sys.executable, "-m", "profiler", "run", "--config", str(config_path),
                               "--workload", str(workload), "--out", str(run_dir)], cwd=REPO)
        if done.returncode != 0 or not (run_dir / "results.json").exists():
            self.save(stopped=f"runner error at {label}")
            print(f"STOP: the runner failed at {label} (exit {done.returncode}). The run is void.", flush=True)
            sys.exit(6)
        row = json.loads((run_dir / "results.json").read_text())["variants"][0]
        self.total += row["known_cost_usd"]
        self.steps.append({"label": label, "model": model, "accepted": row["accepted"],
                           "attempts": row["attempts"], "cost_usd": row["known_cost_usd"]})
        self.save()
        print(f"{label}: accepted {row['accepted']}/{row['attempts']}, cost {row['known_cost_usd']:.4f} USD, "
              f"cumulative {self.total:.4f} USD", flush=True)
        return row


RUNNER_ERRORS = ("model_transport_error", "invalid_model_response")  # and every http_<code>
FORMAT_ERRORS = ("invalid_tool_calls", "invalid_plan", "missing_or_oversized_code", "unexpected_tool_calls")


def runner_errors(run_dir, strict=False):
    """Attempt problems that point at the endpoint or the harness rather than the candidate.

    Amendment 07: transport and HTTP errors. Amendment 08 (strict, used on calibrations and live
    checks): also the arm's format errors and any reply cut off at the completion cap.
    """
    results = json.loads((run_dir / "results.json").read_text())
    rows = [row for rows in results["attempts"].values() for row in rows]
    found = [row["status"] for row in rows
             if row["status"] in RUNNER_ERRORS or str(row["status"]).startswith("http_")]
    if strict:
        found += [f"{row['status']}:{row.get('rejection')}" for row in rows if row["status"] in FORMAT_ERRORS]
        found += [f"truncated:{row['truncated_calls']}" for row in rows if row.get("truncated_calls")]
    return found


def score_reference(kind, workload):
    sys.path.insert(0, str(REPO))
    from profiler.profile import load_workload
    from profiler.sandbox import Sandbox
    _, cases, hashes = load_workload(workload)
    holdout = [case for case in cases if case["split"] == "holdout"]
    sandbox = Sandbox(SETTINGS["judge_timeout_s"])
    sandbox.verify()
    results, status = sandbox.evaluate(REFERENCES[kind].read_text(encoding="utf-8"), holdout)
    passed = sum(results.values())
    return {"workload": kind, "arm": "R", "holdout_cases": len(holdout), "passed": passed,
            "sandbox_status": status, "h4_holds": status is None and passed == len(holdout),
            "workload_cases_sha256": hashes["cases"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--public", type=Path, required=True, help="directory with public w1/, w2/, w3/")
    parser.add_argument("--private", type=Path, required=True, help="directory with private w1/, w2/, w3/")
    parser.add_argument("--out", type=Path, required=True, help="new directory outside the repository")
    args = parser.parse_args()
    if CAP_USD is None:
        sys.exit("No paid call is authorised for phase 2. An authorisation amendment must set CAP_USD first.")
    if args.out.resolve().is_relative_to(REPO) or args.private.resolve().is_relative_to(REPO):
        sys.exit("private workloads and results must be outside the repository")
    cases = set()
    for kind in WORKLOADS:
        public = json.loads((args.public / kind / "manifest.json").read_text())
        private = json.loads((args.private / kind / "manifest.json").read_text())
        if public.get("mode") != "public" or private.get("mode") != "private":
            sys.exit(f"{kind}: --public must hold public builds and --private private builds")
        if public.get("workload") != f"phase2 {kind}" or private.get("workload") != f"phase2 {kind}":
            sys.exit(f"{kind}: the manifest names another workload")
        cases.add(private["sha256"]["cases.json"])
    if len(cases) != len(WORKLOADS):
        sys.exit("two private workloads have the same cases")
    args.out.mkdir(parents=True, exist_ok=False)
    ledger = Ledger(args.out)

    references = [score_reference(kind, args.private / kind) for kind in WORKLOADS]
    (args.out / "reference.json").write_text(json.dumps(references, indent=2))
    failing = [row["workload"] for row in references if not row["h4_holds"]]
    if failing:
        ledger.save(stopped="h4")
        print(f"STOP: the reference fails the holdout of {failing} (H4). Examine the workload.", flush=True)
        sys.exit(4)

    kept = []
    for kind in WORKLOADS:
        calibration = dict((arm[0], arm) for arm in ARMS[kind])[CALIBRATION_ARM]
        row = ledger.invoke(calibration, MAIN_MODEL, 0, CALIBRATION_REPETITIONS, args.public / kind,
                            f"{kind}-calibration")
        ledger.invoke(calibration, REFERENCE_MODEL, 0, CALIBRATION_REPETITIONS, args.public / kind,
                      f"{kind}-calibration-reference")
        for label in (f"{kind}-calibration", f"{kind}-calibration-reference"):
            errors = runner_errors(args.out / label, strict=True)
            if errors:
                ledger.save(stopped=f"{label}: {errors}")
                print(f"STOP: {label} ended in {errors}. The run is void.", flush=True)
                sys.exit(6)
        if row["accepted"] >= CEILING_ACCEPTED:
            print(f"{kind}: dropped, calibration accepted {row['accepted']}/{row['attempts']} (ceiling).", flush=True)
        else:
            kept.append(kind)
    ledger.save(kept=kept)
    if not kept:
        ledger.save(kept=kept, stopped="ceiling")
        print("STOP: every workload is at the ceiling; the main run is not started.", flush=True)
        sys.exit(5)

    for kind in kept:
        arm = dict((arm[0], arm) for arm in ARMS[kind])[CHECK_ARM[kind]]
        label = f"{kind}-check"
        ledger.invoke(arm, MAIN_MODEL, 0, 1, args.public / kind, label)
        errors = runner_errors(args.out / label, strict=True)
        if errors:
            ledger.save(kept=kept, stopped=f"live check {kind}: {errors}")
            print(f"STOP: the live check on {kind} ended in {errors}. The run is void.", flush=True)
            sys.exit(6)

    for seed in SEEDS:
        for kind in kept:
            for arm in ARMS[kind]:
                ledger.invoke(arm, MAIN_MODEL, seed, REPETITIONS, args.private / kind, f"seed{seed}-{kind}-{arm[0]}")
    ledger.save(kept=kept, finished=True)
    print(f"Done. Total estimated spend {ledger.total:.4f} USD of {CAP_USD:.2f}.", flush=True)


if __name__ == "__main__":
    main()
