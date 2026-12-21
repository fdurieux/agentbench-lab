"""Generate the phase 1b workload (early repayment quote, policy v2).

Public mode writes a development workload from fixed public seeds:

    python3 research/execution-pattern-phase1b/generate.py --out out/phase1b-public

Private mode keeps the same visible cases and draws the holdout from a pool seeded by
an HMAC of a local key, so the evaluation cases are never in the repository:

    python3 research/execution-pattern-phase1b/generate.py \
        --private-key "$HOME/.agentbench-private/key-phase1b" \
        --out "$HOME/.agentbench-private/workload-phase1b"

Every candidate is checked by two independent reference implementations (oracle.py and
independent.py); a disagreement stops generation. The holdout must make every mutant in
mutants.py fail at least two cases, or generation stops. Visible cases are chosen for
rule coverage only, never against the mutants; which mutants they happen to catch is
recorded in the manifest.
"""
import argparse
import datetime as dt
import hashlib
import hmac
import importlib.util
import json
import os
import random
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name):
    """Load a sibling module under a unique name, so phase 1's oracle.py never shadows it."""
    spec = importlib.util.spec_from_file_location("phase1b_" + name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


oracle = _load("oracle")
independent = _load("independent")
mutants = _load("mutants")

VISIBLE_SEED = "agentbench-phase1b-visible-v1"
HOLDOUT_SEED = "agentbench-phase1b-public-holdout-v1"
POOL_SIZE = 6000
VISIBLE_COUNT = 32
HOLDOUT_COUNT = 96
HOLDOUT_MIN_SCHEDULED = 48
KILLS_PER_MUTANT = 2
FIRST_DAY = dt.date(2026, 1, 1)
LAST_DAY = dt.date(2028, 12, 31)
BAD_DATES = ("20260601", "2026-6-01", "2026-06-1", "2026-02-30", "2027-02-29", "2026-13-01",
             "2026-00-10", "\uff12\uff10\uff12\uff16-06-01", "2026-06-01T00:00", " 2026-06-01",
             "2026/06/01", "", None, 20260601)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def rank(seed, value):
    if isinstance(seed, bytes):
        return hmac.new(seed, canonical(value).encode(), hashlib.sha256).hexdigest()
    return hashlib.sha256(canonical([seed, value]).encode()).hexdigest()


def _day(rng):
    return FIRST_DAY + dt.timedelta(days=rng.randrange((LAST_DAY - FIRST_DAY).days))


def _notice_target(rng, start, need):
    """A requested settlement date whose adjusted notice is need-1, need or need+1."""
    target = need + rng.choice((-1, 0, 0, 1))
    day = start
    while True:
        day += dt.timedelta(days=1)
        adjusted = oracle.adjust(day)
        if oracle.business_days_between(start, adjusted) >= target:
            # Sometimes ask for the weekend or holiday just before the business day found.
            if rng.random() < 0.4:
                back = day - dt.timedelta(days=1)
                while back > start and not oracle.business_day(back):
                    if rng.random() < 0.5:
                        return back
                    back -= dt.timedelta(days=1)
            return day


def _calendar_trap(rng):
    """A weekend or holiday near a month end, or a holiday itself."""
    year = rng.choice((2026, 2027, 2028))
    month = rng.randrange(1, 13)
    candidates = []
    for offset in range(-6, 4):
        first_next = dt.date(year + (month == 12), month % 12 + 1, 1)
        candidates.append(first_next + dt.timedelta(days=offset))
    holidays = [dt.date(year, 1, 1), dt.date(year, 5, 1), dt.date(year, 12, 25), dt.date(year, 12, 26)]
    for m, days in ((5, range(22, 32)), (8, range(1, 8))):
        holidays += [dt.date(year, m, d) for d in days if dt.date(year, m, d).weekday() == 0]
    return rng.choice([c for c in candidates if not oracle.business_day(c)] + holidays)


def candidate(rng):
    status = rng.choices(("ACTIVE", "SUSPENDED", "CLOSED", "active", "PENDING"), (88, 4, 4, 2, 2))[0]
    outstanding = rng.randrange(600_000, 40_000_000)
    original = outstanding + rng.randrange(0, 30_000_000)
    if rng.random() < 0.3:
        original = original // 10 * 10 + rng.randrange(5, 10)  # allowance rounding differs
    mode = rng.choices(("partial", "full", "min-equal", "min-below", "tiny-left", "over", "zero",
                        "negative", "true", "false", "float-whole", "float-frac", "string", "tie", "cap"),
                       (30, 14, 4, 4, 2, 2, 1, 1, 2, 1, 2, 1, 1, 10, 5))[0]
    prepaid = rng.choice((0, 0, rng.randrange(0, 2_000_000), original // 10, original // 10 + rng.randrange(1, 1000)))
    if mode == "partial":
        amount = rng.randrange(1, outstanding - 500_000 + 1)
    elif mode == "full":
        amount = outstanding
    elif mode == "min-equal":
        amount = outstanding - 500_000
    elif mode == "min-below":
        amount = outstanding - 499_999
    elif mode == "tiny-left":
        amount = outstanding - rng.randrange(1, 1000)
    elif mode == "over":
        amount = outstanding + 1
    elif mode == "zero":
        amount = 0
    elif mode == "negative":
        amount = -rng.randrange(1, 100_000)
    elif mode in ("true", "false"):
        amount = mode == "true"
    elif mode == "float-whole":
        amount = float(rng.randrange(1, outstanding - 500_000 + 1))
    elif mode == "float-frac":
        amount = rng.randrange(1, outstanding - 500_000) + 0.5
    elif mode == "string":
        amount = str(rng.randrange(1, outstanding - 500_000 + 1))
    elif mode == "tie":  # the fee lands exactly on half a cent
        prepaid = original // 10 + rng.randrange(0, 1000)  # no allowance left
        hundreds = rng.randrange(10_000, 120_000)
        amount = hundreds * 100 + 50
        if rng.random() < 0.3:
            amount, prepaid = outstanding, 0
            outstanding = amount
            original = max(original, outstanding)
        outstanding = max(outstanding, amount + 500_000) if amount != outstanding else outstanding
    else:  # cap: a fee well above 250000
        outstanding = rng.randrange(15_000_000, 60_000_000)
        original = outstanding + rng.randrange(0, 10_000_000)
        amount = rng.choice((outstanding, outstanding - 500_000, rng.randrange(13_000_000, outstanding - 500_000)))
        prepaid = original // 10
    full = amount == outstanding
    request_day = _day(rng)
    date_mode = rng.choices(("notice", "trap", "spread", "before"), (45, 30, 20, 5))[0]
    if date_mode == "notice":
        wanted = _notice_target(rng, request_day, 20 if full else 10)
    elif date_mode == "trap":
        wanted = _calendar_trap(rng)
        request_day = wanted - dt.timedelta(days=rng.randrange(10, 45))
    elif date_mode == "spread":
        wanted = request_day + dt.timedelta(days=rng.randrange(10, 120))
    else:
        wanted = request_day - dt.timedelta(days=rng.randrange(0, 5))
    settled = oracle.adjust(wanted)
    end_mode = rng.choices(("before", "equal", "365", "366", "364", "near", "far", "equal-wanted"),
                           (8, 6, 10, 10, 4, 25, 30, 7))[0]
    fixed_end = {
        "before": settled - dt.timedelta(days=rng.randrange(1, 400)),
        "equal": settled,
        "365": settled + dt.timedelta(days=365),
        "366": settled + dt.timedelta(days=366),
        "364": settled + dt.timedelta(days=364),
        "near": settled + dt.timedelta(days=rng.randrange(1, 365)),
        "far": settled + dt.timedelta(days=rng.randrange(367, 2000)),
        "equal-wanted": wanted + dt.timedelta(days=rng.choice((0, 365, 366))),
    }[end_mode]
    request = {
        "loan_status": status,
        "requested_principal_cents": amount,
        "outstanding_principal_cents": outstanding,
        "original_principal_cents": original,
        "prepaid_this_year_cents": prepaid,
        "request_date": request_day.isoformat(),
        "requested_settlement_date": wanted.isoformat(),
        "fixed_rate_end_date": fixed_end.isoformat(),
    }
    if rng.random() < 0.06:
        request[rng.choice(("request_date", "requested_settlement_date", "fixed_rate_end_date"))] = rng.choice(BAD_DATES)
    return request


def tags(request, expected):
    """Coverage labels, from the reference implementation's intermediate values."""
    out = {"reason:" + str(expected["reason"])}
    amount = request["requested_principal_cents"]
    if type(amount) is not int and expected["reason"] == "INVALID_AMOUNT":
        out.add("amount-type:" + type(amount).__name__)
    if expected["status"] != "SCHEDULED":
        return out
    wanted = dt.date.fromisoformat(request["requested_settlement_date"])
    settled = dt.date.fromisoformat(expected["settlement_date"])
    fixed_end = dt.date.fromisoformat(request["fixed_rate_end_date"])
    full = expected["remaining_principal_cents"] == 0
    out.add("full" if full else "partial")
    if settled > wanted:
        out.add("moved-forward")
    if settled < wanted:
        out.add("moved-back")
    if wanted.weekday() < 5 and not oracle.business_day(wanted):
        out.add("weekday-holiday")
    need = 20 if full else 10
    if oracle.business_days_between(dt.date.fromisoformat(request["request_date"]), settled) == need:
        out.add("notice-exact")
    if settled >= fixed_end:
        out.add("no-fee-ended" if settled > fixed_end else "no-fee-equal")
    else:
        days = (fixed_end - settled).days
        out.add("rate-1" if days <= 365 else "rate-2")
        if days in (365, 366):
            out.add("rate-boundary")
        if expected["fee_cents"] == 250000:
            out.add("fee-cap")
        if expected["fee_cents"] == 0:
            out.add("fee-zero-allowance")
        allowance = 0 if full else max(0, request["original_principal_cents"] // 10 - request["prepaid_this_year_cents"])
        base = max(0, amount - allowance) * (1 if days <= 365 else 2)
        if base % 100 == 50:
            out.add("fee-tie")
    return out


def pool(seed, size, exclude=()):
    rng = random.Random(seed if isinstance(seed, str) else seed.hex())
    seen, rows = {canonical(x) for x in exclude}, []
    while len(rows) < size:
        request = candidate(rng)
        key = canonical(request)
        if key in seen:
            continue
        seen.add(key)
        expected = oracle.evaluate(dict(request))
        if expected != independent.evaluate(dict(request)):
            raise SystemExit(f"the two reference implementations disagree on {key}")
        rows.append((request, expected))
    return rows


def kills(request, expected):
    caught = set()
    for name, fn in mutants.implementations():
        try:
            wrong = fn(dict(request)) != expected
        except Exception:
            wrong = True
        if wrong:
            caught.add(name)
    return caught


def select_visible(rows, seed):
    """Rule coverage only: cover every tag once, then fill by rank. No mutant gating."""
    order = sorted(rows, key=lambda row: rank(seed, row[0]))
    chosen, covered = [], set()
    while len(chosen) < VISIBLE_COUNT:
        best = max(order, key=lambda row: len(tags(*row) - covered))
        if not tags(*best) - covered:
            best = order[0]
        chosen.append(best)
        covered |= tags(*best)
        order.remove(best)
    return chosen


def select_holdout(rows, seed):
    order = sorted(rows, key=lambda row: rank(seed, row[0]))
    caught_by = {id(row): kills(*row) for row in order}
    counts = {name: 0 for name in mutants.DEFECTS}
    chosen, covered, scheduled = [], set(), 0
    while len(chosen) < HOLDOUT_COUNT:
        need_sched = scheduled < HOLDOUT_MIN_SCHEDULED and (HOLDOUT_COUNT - len(chosen)) <= (HOLDOUT_MIN_SCHEDULED - scheduled)

        def score(row):
            short = sum(1 for name in caught_by[id(row)] if counts[name] < KILLS_PER_MUTANT)
            return (short, len(tags(*row) - covered))

        options = [row for row in order if not need_sched or row[1]["status"] == "SCHEDULED"]
        best = max(options, key=score)  # max keeps the first (lowest rank) among equals
        if score(best) == (0, 0):
            sched_options = [row for row in options if row[1]["status"] == "SCHEDULED"]
            best = sched_options[0] if scheduled < HOLDOUT_MIN_SCHEDULED and sched_options else options[0]
        chosen.append(best)
        for name in caught_by[id(best)]:
            counts[name] += 1
        covered |= tags(*best)
        scheduled += best[1]["status"] == "SCHEDULED"
        order.remove(best)
    weak = sorted(name for name, n in counts.items() if n < KILLS_PER_MUTANT)
    if weak:
        raise SystemExit(f"holdout fails fewer than {KILLS_PER_MUTANT} cases for mutants: {weak}")
    if scheduled < HOLDOUT_MIN_SCHEDULED:
        raise SystemExit("holdout lacks scheduled outcomes")
    return chosen, counts


def build(out, key=None):
    visible_rows = select_visible(pool(VISIBLE_SEED, 1500), VISIBLE_SEED)
    holdout_seed = HOLDOUT_SEED if key is None else hmac.new(key, b"phase1b-holdout-pool", hashlib.sha256).digest()
    holdout_rows, counts = select_holdout(pool(holdout_seed, POOL_SIZE, [r for r, _ in visible_rows]), holdout_seed)
    cases = []
    for n, (request, expected) in enumerate(visible_rows, 1):
        label = sorted(t.split(":", 1)[-1].lower().replace("_", "-") for t in tags(request, expected)
                       if not t.startswith("reason:None"))
        cases.append({"id": f"visible-{n:02d}-" + "-".join(label)[:68].rstrip("-"), "split": "visible",
                      "group": expected["reason"] or "scheduled", "critical": False,
                      "input": request, "expected": expected})
    for n, (request, expected) in enumerate(holdout_rows, 1):
        cases.append({"id": f"holdout-{n:03d}", "split": "holdout", "group": expected["reason"] or "scheduled",
                      "critical": False, "input": request, "expected": expected})
    visible_kills = set().union(*(kills(r, e) for r, e in visible_rows))
    out.mkdir(parents=True, exist_ok=False)
    if key is not None:
        os.chmod(out, 0o700)
    for name in ("README.md", "policy.md", "openapi.yaml"):
        shutil.copyfile(HERE / "spec" / name, out / name)
    (out / "cases.json").write_text(json.dumps(cases, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    manifest = {
        "workload": "phase1b early repayment quote (policy v2)",
        "mode": "private" if key is not None else "public",
        "visible": len(visible_rows), "holdout": len(holdout_rows),
        "holdout_scheduled": sum(e["status"] == "SCHEDULED" for _, e in holdout_rows),
        "mutants": len(mutants.DEFECTS),
        "mutants_failing_visible": len(visible_kills),
        "mutants_not_failing_visible": sorted(set(mutants.DEFECTS) - visible_kills),
        "holdout_min_failures_per_mutant": min(counts.values()),
        "sha256": {name: hashlib.sha256((out / name).read_bytes()).hexdigest()
                   for name in ("README.md", "policy.md", "openapi.yaml", "cases.json")},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--private-key", type=Path)
    args = parser.parse_args()
    repo = HERE.parents[1]
    key = None
    if args.private_key:
        if args.private_key.resolve().is_relative_to(repo) or args.out.resolve().is_relative_to(repo):
            sys.exit("the private key and the private workload must be outside the repository")
        key = args.private_key.read_bytes()
        if len(key) < 32:
            sys.exit("the private key must hold at least 32 random bytes")
    manifest = build(args.out, key)
    print(json.dumps({k: v for k, v in manifest.items() if k != "sha256"}, indent=2))


if __name__ == "__main__":
    main()
