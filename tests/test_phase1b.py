"""Phase 1b workload: reference agreement, hand-checked examples, mutant gate, runner refusal."""
import calendar
import importlib.util
import datetime as dt
import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "research" / "execution-pattern-phase1b"
_spec = importlib.util.spec_from_file_location("phase1b_generate", HERE / "generate.py")
generate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(generate)
oracle, independent, mutants = generate.oracle, generate.independent, generate.mutants


def request(**changes):
    base = {"loan_status": "ACTIVE", "requested_principal_cents": 2_000_000,
            "outstanding_principal_cents": 10_000_000, "original_principal_cents": 12_000_000,
            "prepaid_this_year_cents": 500_000, "request_date": "2026-05-01",
            "requested_settlement_date": "2026-05-31", "fixed_rate_end_date": "2027-03-01"}
    return base | changes


def both(r):
    a, b = oracle.evaluate(dict(r)), independent.evaluate(dict(r))
    assert a == b, (r, a, b)
    return a


class Calendar(unittest.TestCase):
    def test_movable_holidays_match_the_calendar_module(self):
        for year in range(2026, 2031):
            may = [d for d in range(1, 32) if calendar.weekday(year, 5, d) == 0][-1]
            august = [d for d in range(1, 8) if calendar.weekday(year, 8, d) == 0][0]
            for day in (dt.date(year, 5, may), dt.date(year, 8, august)):
                self.assertFalse(oracle.business_day(day), day)

    def test_weekend_holiday_is_not_moved(self):
        # 25 December 2027 is a Saturday: Monday 27 December stays a business day.
        self.assertEqual(dt.date(2027, 12, 25).weekday(), 5)
        self.assertTrue(oracle.business_day(dt.date(2027, 12, 27)))


class WorkedExamples(unittest.TestCase):
    def test_month_end_rolls_back(self):
        # Sunday 31 May 2026: Monday 1 June is in the next month, so Friday 29 May.
        # Notice: 19 business days (25 May is a holiday). Allowance 1200000 - 500000 = 700000,
        # chargeable 1300000, 276 days to the end date, so 1%: 13000.
        self.assertEqual(both(request()), {"status": "SCHEDULED", "reason": None, "settlement_date": "2026-05-29",
                                           "fee_cents": 13000, "remaining_principal_cents": 8_000_000})

    def test_fee_ties_round_to_even(self):
        r = request(requested_principal_cents=1_234_450, prepaid_this_year_cents=2_000_000,
                    requested_settlement_date="2026-06-15")
        self.assertEqual(both(r)["fee_cents"], 12344)

    def test_full_repayment_needs_twenty_days_and_has_no_allowance(self):
        r = request(requested_principal_cents=10_000_000, requested_settlement_date="2026-05-29")
        self.assertEqual(both(r)["reason"], "NOTICE_TOO_SHORT")  # 19 business days
        r = request(requested_principal_cents=10_000_000, requested_settlement_date="2026-06-01",
                    fixed_rate_end_date="2028-01-01")
        self.assertEqual(both(r)["fee_cents"], 200_000)  # 2% of 10000000, under the cap

    def test_cap(self):
        r = request(requested_principal_cents=20_000_000, outstanding_principal_cents=20_000_000,
                    requested_settlement_date="2026-06-01", fixed_rate_end_date="2028-01-01")
        self.assertEqual(both(r)["fee_cents"], 250_000)

    def test_rejections(self):
        cases = [
            (dict(loan_status="SUSPENDED"), "LOAN_SUSPENDED"), (dict(loan_status="active"), "LOAN_NOT_ACTIVE"),
            (dict(requested_principal_cents=True), "INVALID_AMOUNT"),
            (dict(requested_principal_cents=1_000_000.0), "INVALID_AMOUNT"),
            (dict(request_date="20260501"), "INVALID_DATE"), (dict(fixed_rate_end_date="2027-02-29"), "INVALID_DATE"),
            (dict(requested_principal_cents=9_500_001), "REMAINING_BELOW_MINIMUM"),
            (dict(requested_settlement_date="2026-05-14"), "NOTICE_TOO_SHORT"),
        ]
        for changes, reason in cases:
            out = both(request(**changes))
            self.assertEqual(out, {"status": "REJECTED", "reason": reason, "settlement_date": None,
                                   "fee_cents": None, "remaining_principal_cents": None}, changes)
        self.assertEqual(both(request(requested_principal_cents=9_500_000))["remaining_principal_cents"], 500_000)


class Generation(unittest.TestCase):
    def test_references_agree_on_random_candidates(self):
        rng = random.Random("phase1b-test")
        for _ in range(3000):
            both(generate.candidate(rng))

    def test_public_workload_is_deterministic_and_gated(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = generate.build(Path(tmp) / "a")
            second = generate.build(Path(tmp) / "b")
            self.assertEqual(first["sha256"], second["sha256"])
            self.assertEqual((first["visible"], first["holdout"]), (32, 96))
            self.assertGreaterEqual(first["holdout_min_failures_per_mutant"], 2)
            cases = json.loads((Path(tmp) / "a" / "cases.json").read_text())
            inputs = {split: {generate.canonical(c["input"]) for c in cases if c["split"] == split}
                      for split in ("visible", "holdout")}
            self.assertFalse(inputs["visible"] & inputs["holdout"])
            for case in cases:
                self.assertEqual(both(case["input"]), case["expected"])

    def test_every_mutant_differs_from_the_reference(self):
        rng = random.Random("phase1b-mutants")
        rows = [generate.candidate(rng) for _ in range(3000)]
        for name, fn in mutants.implementations():
            self.assertTrue(any(fn(dict(r)) != oracle.evaluate(dict(r)) for r in rows), name)


class Runner(unittest.TestCase):
    def test_cap_is_the_authorised_one_and_private_paths_stay_outside(self):
        self.assertIn("CAP_USD = 10.0  # amendment 04", (HERE / "run_phase1b.py").read_text())
        out = subprocess.run([sys.executable, str(HERE / "run_phase1b.py"), "--public-workload", "x",
                              "--private-workload", "y", "--out", "z"], capture_output=True, text=True, cwd=ROOT)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("must be outside the repository", out.stderr)

    def test_haiku_is_calibration_only(self):
        out = subprocess.run([sys.executable, str(HERE / "run_phase1b.py"), "--public-workload", "x",
                              "--private-workload", "y", "--out", "z", "--model", "claude-haiku-5-5"],
                             capture_output=True, text=True, cwd=ROOT)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("calibration step only", out.stderr)


if __name__ == "__main__":
    unittest.main()
