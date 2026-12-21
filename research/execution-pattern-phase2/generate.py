"""Generate the phase 2 workloads W1, W2 and W3.

    python3 research/execution-pattern-phase2/generate.py --workload w1 --out out/phase2-w1
    python3 research/execution-pattern-phase2/generate.py --workload w2 \
        --private-key "$HOME/.agentbench-private/key-phase2" --out "$HOME/.agentbench-private/phase2-w2"

- W1: phase 1b's policy v2, scattered over many spec fragments with irrelevant ones, and two
  values that an errata fragment overrides. Oracles: phase 1b's.
- W2: phase 1b's policy v2 with three servicing conventions left out of the spec. The visible
  cases must show each one (a visible case fails each convention mutant). Oracles: phase 1b's.
- W3: one module with four operations (the quote and three new ones). Oracles: w3_oracle.py
  and w3_independent.py.

Every candidate must give the same answer under both reference implementations, and every
mutant must fail at least two holdout cases, or generation stops. Private mode draws the
holdout from a pool seeded by an HMAC of a local key; the visible cases stay public.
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
PHASE1B = HERE.parent / "execution-pattern-phase1b"
VISIBLE, HOLDOUT, KILLS = 32, 96, 2


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


P1B = load(PHASE1B / "generate.py", "phase2_p1b_generate")  # candidate(), tags(), oracles, mutants
W3A = load(HERE / "w3_oracle.py", "phase2_w3_oracle")
W3B = load(HERE / "w3_independent.py", "phase2_w3_independent")
W3M = load(HERE / "w3_mutants.py", "phase2_w3_mutants")
W1_TEXT = load(HERE / "w1_spec.py", "phase2_w1_spec")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def rank(seed, value):
    if isinstance(seed, bytes):
        return hmac.new(seed, canonical(value).encode(), hashlib.sha256).hexdigest()
    return hashlib.sha256(canonical([seed, value]).encode()).hexdigest()


def variant_oracle(tag, **globals_):
    """A copy of phase 1b's oracle with module constants replaced: one wrong convention each."""
    module = load(PHASE1B / "oracle.py", f"phase2_variant_{tag}")
    for key, value in globals_.items():
        setattr(module, key, value)
    return module.evaluate


def _no_august(module_tag):
    module = load(PHASE1B / "oracle.py", f"phase2_variant_{module_tag}")
    original = module._holiday

    def holiday(day):
        if day.month == 8 and day.weekday() == 0 and day.day <= 7:
            return False
        return original(day)

    module._holiday = holiday
    return module.evaluate


def quote_mutants():
    """Phase 1b's 25 mutants plus wrong values for the conventions W1 overrides and W2 hides."""
    out = {name: fn for name, fn in P1B.mutants.implementations()}
    out |= {
        "w1_superseded_cap_200000": variant_oracle("cap200", FEE_CAP=200000),
        "w1_no_august_holiday": _no_august("noaug"),
        "w2_minimum_100000": variant_oracle("min100k", MINIMUM_REMAINING=100000),
        "w2_minimum_1000000": variant_oracle("min1m", MINIMUM_REMAINING=1000000),
        "w2_cap_500000": variant_oracle("cap500", FEE_CAP=500000),
    }
    return out


W2_HIDDEN = ("w2_minimum_100000", "w2_minimum_1000000", "minimum_inclusive", "w2_cap_500000", "no_fee_cap",
             "half_up_rounding", "truncate_fee")


# ---------------------------------------------------------------- W3 candidates

def _day(rng):
    return dt.date(2026, 1, 1) + dt.timedelta(days=rng.randrange(1095))


def _bad_or(rng, value, rate=0.08):
    return rng.choice(P1B.BAD_DATES) if rng.random() < rate else value


def w3_candidate(rng):
    entry = rng.choice(("evaluate", "earliest_settlement", "payoff", "statement_line"))
    if entry == "evaluate":
        return entry, P1B.candidate(rng)
    if entry == "earliest_settlement":
        start = P1B._calendar_trap(rng) - dt.timedelta(days=rng.randrange(0, 30)) if rng.random() < 0.6 else _day(rng)
        repayment = rng.choices(("PARTIAL", "FULL", "partial", "BOTH"), (45, 45, 5, 5))[0]
        return entry, {"request_date": _bad_or(rng, start.isoformat()), "repayment": repayment}
    if entry == "payoff":
        last = _day(rng)
        days = rng.choice((0, 1, 1, 28, 30, 31, 92, 365, 366, rng.randrange(1, 400), -rng.randrange(1, 30)))
        principal = rng.randrange(0, 50_000_000)
        rate = rng.choice((0, 199, 250, 365, 730, 1999, 2000, 2001, rng.randrange(1, 2000)))
        if rng.random() < 0.25:  # an exact half cent
            rate, days = rng.choice((365, 730)), 1
            principal = rng.randrange(0, 5000) * 10000 + 5000 if rate == 365 else rng.randrange(0, 5000) * 5000 + 2500
        fee = rng.choice((0, 0, rng.randrange(0, 250001)))
        request = {"principal_cents": principal, "annual_rate_bp": rate, "fee_cents": fee,
                   "last_payment_date": last.isoformat(),
                   "settlement_date": (last + dt.timedelta(days=days)).isoformat()}
        if rng.random() < 0.05:
            request[rng.choice(("principal_cents", "fee_cents"))] = rng.choice((True, -1, 10.0))
        if rng.random() < 0.06:
            request[rng.choice(("last_payment_date", "settlement_date"))] = rng.choice(P1B.BAD_DATES)
        return entry, request
    amount = rng.choice((0, 5, 99, 100, 1234, 99999, 100000, 123456789, 100000000000, rng.randrange(1, 10**9)))
    if rng.random() < 0.4:
        amount = -amount
    if rng.random() < 0.04:
        amount = rng.choice((True, 12.5))
    words = ("Early repayment", "Fee", "Interest adjustment", "Prepayment charge for fixed period",
             "Reversal", "Statement balance carried forward", "X" * 24, "Y" * 25)
    label = rng.choice(words)
    if rng.random() < 0.03:
        label = None
    return entry, {"date": _bad_or(rng, _day(rng).isoformat(), 0.06), "amount_cents": amount, "label": label}


def w3_tags(entry, request, expected):
    out = {"entry:" + entry, f"{entry}:{expected.get('reason')}"}
    if entry == "evaluate":
        out |= {f"{entry}:{tag}" for tag in P1B.tags(request, expected)}
    elif entry == "earliest_settlement":
        out.add(f"{entry}:{request['repayment']}")
    elif entry == "payoff" and expected["status"] == "OK" and expected["interest_cents"] is not None:
        out.add(f"{entry}:zero-days" if request["settlement_date"] == request["last_payment_date"] else f"{entry}:days")
    elif entry == "statement_line" and expected["line"]:
        out.add(f"{entry}:{'negative' if request['amount_cents'] < 0 else 'positive'}")
        out.add(f"{entry}:long-label" if len(request["label"]) > 24 else f"{entry}:short-label")
    return out


# ---------------------------------------------------------------- pools and selection

def build_pool(kind, seed, size, exclude=()):
    rng = random.Random(seed if isinstance(seed, str) else seed.hex())
    seen, rows = set(exclude), []
    while len(rows) < size:
        if kind == "w3":
            entry, request = w3_candidate(rng)
            a = getattr(W3A, entry)(dict(request))
            b = getattr(W3B, entry)(dict(request))
        else:
            entry, request = "evaluate", P1B.candidate(rng)
            a, b = P1B.oracle.evaluate(dict(request)), P1B.independent.evaluate(dict(request))
        key = canonical([entry, request])
        if key in seen:
            continue
        seen.add(key)
        if a != b:
            raise SystemExit(f"the two reference implementations disagree on {key}")
        rows.append((entry, request, a))
    return rows


def mutant_table(kind):
    if kind == "w3":
        table = {f"quote:{name}": ("evaluate", fn) for name, fn in P1B.mutants.implementations()
                 if name in ("plain_following", "notice_calendar_days", "half_up_rounding", "allowance_for_full",
                             "suspended_as_not_active", "bool_is_int")}
        for entry, mutants in W3M.MUTANTS.items():
            table |= {name: (entry, fn) for name, fn in mutants.items()}
        return table
    names = quote_mutants()
    if kind == "w1":
        names = {k: v for k, v in names.items() if not k.startswith("w2_")}
    else:
        names = {k: v for k, v in names.items() if not k.startswith("w1_")}
    return {name: ("evaluate", fn) for name, fn in names.items()}


def kills(row, table):
    entry, request, expected = row
    caught = set()
    for name, (target, fn) in table.items():
        if target != entry:
            continue
        try:
            wrong = fn(dict(request)) != expected
        except Exception:
            wrong = True
        if wrong:
            caught.add(name)
    return caught


def tags(kind, row):
    entry, request, expected = row
    return w3_tags(entry, request, expected) if kind == "w3" else P1B.tags(request, expected)


def quotas(kind, total):
    if kind == "w3":
        return {entry: total // 4 for entry in ("evaluate", "earliest_settlement", "payoff", "statement_line")}
    return {"evaluate": total}


def select(kind, rows, seed, count, table, required=(), min_kills=0):
    """Greedy: required mutant witnesses first (min_kills each), then new tags, then rank."""
    order = sorted(rows, key=lambda row: rank(seed, [row[0], row[1]]))
    caught = {id(row): kills(row, table) for row in order} if (required or min_kills) else {}
    counts = {name: 0 for name in (required or (table if min_kills else ()))}
    need = min_kills or 1
    left = quotas(kind, count)
    chosen, covered = [], set()
    while len(chosen) < count:
        options = [row for row in order if left[row[0]] > 0]

        def score(row):
            short = sum(1 for name in caught.get(id(row), ()) if name in counts and counts[name] < need)
            return (short, len(tags(kind, row) - covered))

        best = max(options, key=score)
        if score(best) == (0, 0):
            best = options[0]
        chosen.append(best)
        for name in caught.get(id(best), ()):
            if name in counts:
                counts[name] += 1
        covered |= tags(kind, best)
        left[best[0]] -= 1
        order.remove(best)
    weak = sorted(name for name, n in counts.items() if n < need)
    if weak:
        raise SystemExit(f"selection leaves mutants under {need} failing cases: {weak}")
    return chosen, counts


# ---------------------------------------------------------------- output

def write_spec(kind, out):
    if kind == "w1":
        fragments = W1_TEXT.fragments()
        for name, (description, text) in fragments.items():
            (out / f"{name}.md").write_text(text, encoding="utf-8")
        (out / "spec.json").write_text(json.dumps({"fragments": [
            {"name": name, "file": f"{name}.md", "description": description}
            for name, (description, _) in fragments.items()]}, indent=2) + "\n", encoding="utf-8")
        shutil.copyfile(HERE / "spec" / "w1" / "README.md", out / "README.md")
        return
    for path in sorted((HERE / "spec" / kind).iterdir()):
        shutil.copyfile(path, out / path.name)


def build(kind, out, key=None):
    table = mutant_table(kind)
    visible_seed = f"agentbench-phase2-{kind}-visible-v1"
    visible_pool = build_pool(kind, visible_seed, 2500 if kind == "w3" else 1500)
    hidden = [name for name in W2_HIDDEN if name in table] if kind == "w2" else ()
    visible, _ = select(kind, visible_pool, visible_seed, VISIBLE, table, required=hidden)
    holdout_seed = (f"agentbench-phase2-{kind}-holdout-v1" if key is None
                    else hmac.new(key, f"phase2-{kind}-holdout-pool".encode(), hashlib.sha256).digest())
    pool = build_pool(kind, holdout_seed, 6000, exclude={canonical([e, r]) for e, r, _ in visible})
    holdout, counts = select(kind, pool, holdout_seed, HOLDOUT, table, min_kills=KILLS)
    cases = []
    for split, rows in (("visible", visible), ("holdout", holdout)):
        for n, (entry, request, expected) in enumerate(rows, 1):
            case = {"id": f"{split}-{n:03d}", "split": split, "group": entry, "critical": False,
                    "input": request, "expected": expected}
            if entry != "evaluate":
                case["entry"] = entry
            cases.append(case)
    visible_kills = set().union(*(kills(row, table) for row in visible))
    out.mkdir(parents=True, exist_ok=False)
    if key is not None:
        os.chmod(out, 0o700)
    write_spec(kind, out)
    (out / "cases.json").write_text(json.dumps(cases, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    manifest = {
        "workload": f"phase2 {kind}", "mode": "private" if key is not None else "public",
        "visible": len(visible), "holdout": len(holdout), "mutants": len(table),
        "mutants_failing_visible": len(visible_kills),
        "mutants_not_failing_visible": sorted(set(table) - visible_kills),
        "holdout_min_failures_per_mutant": min(counts.values()),
        "spec_bytes": sum(p.stat().st_size for p in out.iterdir() if p.suffix in (".md", ".yaml")),
        "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.iterdir())},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workload", choices=("w1", "w2", "w3"), required=True)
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
    manifest = build(args.workload, args.out, key)
    print(json.dumps({k: v for k, v in manifest.items() if k != "sha256"}, indent=2))


if __name__ == "__main__":
    main()
