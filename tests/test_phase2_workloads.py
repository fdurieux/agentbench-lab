"""Phase 2 workloads: reference agreement, hand-checked examples, spec shape, mutant gate."""
import importlib.util
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "research" / "execution-pattern-phase2"
_spec = importlib.util.spec_from_file_location("phase2_generate", HERE / "generate.py")
generate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(generate)
A, B, M = generate.W3A, generate.W3B, generate.W3M

from profiler.profile import load_workload  # noqa: E402
from profiler.sandbox import Sandbox  # noqa: E402
from sandbox_support import require_sandbox  # noqa: E402


def both(entry, request):
    a, b = getattr(A, entry)(dict(request)), getattr(B, entry)(dict(request))
    assert a == b, (entry, request, a, b)
    return a


class W3References(unittest.TestCase):
    def test_earliest_settlement(self):
        # 2026-05-01 is a holiday (Friday); 10 business days after it end on 15 May.
        self.assertEqual(both("earliest_settlement", {"request_date": "2026-05-01", "repayment": "PARTIAL"}),
                         {"status": "OK", "reason": None, "date": "2026-05-15"})
        full = both("earliest_settlement", {"request_date": "2026-05-01", "repayment": "FULL"})
        self.assertEqual(full["date"], "2026-06-01")  # 25 May is the last Monday of May
        self.assertEqual(both("earliest_settlement", {"request_date": "2026-05-01", "repayment": "partial"})["reason"],
                         "INVALID_REPAYMENT")
        self.assertEqual(both("earliest_settlement", {"request_date": "2026-02-30", "repayment": "FULL"})["reason"],
                         "INVALID_DATE")

    def test_payoff(self):
        request = {"principal_cents": 10_000_000, "annual_rate_bp": 350, "fee_cents": 1000,
                   "last_payment_date": "2026-01-01", "settlement_date": "2026-01-29"}
        # 10_000_000 * 350 * 28 / 3_650_000 = 26849.3...
        self.assertEqual(both("payoff", request),
                         {"status": "OK", "reason": None, "interest_cents": 26849, "total_cents": 10_027_849})
        tie = both("payoff", request | {"principal_cents": 5000, "annual_rate_bp": 365, "settlement_date": "2026-01-02"})
        self.assertEqual(tie["interest_cents"], 0)  # 0.5 rounds to even
        tie = both("payoff", request | {"principal_cents": 15000, "annual_rate_bp": 365, "settlement_date": "2026-01-02"})
        self.assertEqual(tie["interest_cents"], 2)  # 1.5 rounds to even
        self.assertEqual(both("payoff", request | {"settlement_date": "2025-12-31"})["reason"], "INVALID_PERIOD")
        self.assertEqual(both("payoff", request | {"annual_rate_bp": 2001})["reason"], "INVALID_AMOUNT")
        self.assertEqual(both("payoff", request | {"fee_cents": True})["reason"], "INVALID_AMOUNT")

    def test_statement_line(self):
        line = both("statement_line", {"date": "2026-03-04", "amount_cents": -123456789,
                                       "label": "Statement balance carried forward"})
        self.assertEqual(line["line"], "04.03.2026  Statement balance carrie   -1.234.567,89")
        self.assertEqual(len(line["line"]), 10 + 2 + 24 + 2 + 14)
        self.assertEqual(both("statement_line", {"date": "2026-03-04", "amount_cents": 5, "label": "Fee"})["line"],
                         "04.03.2026  Fee                                 0,05")
        self.assertEqual(both("statement_line", {"date": "2026-03-04", "amount_cents": 12.5, "label": "Fee"})["reason"],
                         "INVALID_AMOUNT")
        self.assertEqual(both("statement_line", {"date": "2026-03-04", "amount_cents": 1, "label": None})["reason"],
                         "INVALID_LABEL")

    def test_references_agree_on_random_candidates(self):
        rng = random.Random("phase2-w3-test")
        for _ in range(4000):
            both(*generate.w3_candidate(rng))

    def test_every_w3_mutant_differs_from_the_reference(self):
        rng = random.Random("phase2-w3-mutants")
        rows = [generate.w3_candidate(rng) for _ in range(4000)]
        for entry, mutants in M.MUTANTS.items():
            for name, fn in mutants.items():
                self.assertTrue(any(fn(dict(r)) != getattr(A, e)(dict(r)) for e, r in rows if e == entry), name)

    def test_quote_matches_phase1b(self):
        rng = random.Random("phase2-w3-quote")
        for _ in range(2000):
            request = generate.P1B.candidate(rng)
            self.assertEqual(A.evaluate(dict(request)), generate.P1B.oracle.evaluate(dict(request)))


class Specs(unittest.TestCase):
    def test_w1_errata_supersede_two_values_and_fragments_are_shuffled(self):
        fragments = generate.W1_TEXT.fragments()
        self.assertEqual(fragments, generate.W1_TEXT.fragments())
        self.assertLessEqual(len(fragments), 63)
        self.assertIn("at most 200000", fragments["quote_fee"][1])
        self.assertNotIn("first Monday of August", fragments["calendar"][1])
        errata = fragments["errata"][1]
        self.assertIn('"at most 250000"', errata)
        self.assertIn("first Monday of August", errata)
        names = list(fragments)
        self.assertNotEqual(names[:6], sorted(["calendar", "quote_scope", "quote_settlement", "quote_fee",
                                               "errata", "contract"]))
        size = sum(len(text.encode()) for _, text in fragments.values())
        self.assertGreater(size, 50_000)

    def test_w2_leaves_the_three_conventions_out(self):
        policy = (HERE / "spec" / "w2" / "policy.md").read_text()
        for value in ("500000", "250000", "even"):
            self.assertNotIn(value, policy)

    def test_no_names_outside_the_synthetic_domain(self):
        for path in sorted((HERE / "spec").rglob("*")) + [HERE / "w1_spec.py"]:
            if path.is_file():
                text = path.read_text().lower()
                for word in ("ar²", "ar2", "bank"):
                    self.assertNotIn(word, text, path)


class Workloads(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.manifests = {kind: generate.build(kind, Path(cls.tmp.name) / kind) for kind in ("w1", "w2", "w3")}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_gated_and_loadable(self):
        for kind, manifest in self.manifests.items():
            with self.subTest(kind=kind):
                self.assertEqual((manifest["visible"], manifest["holdout"]), (32, 96))
                self.assertGreaterEqual(manifest["holdout_min_failures_per_mutant"], 2)
                parts, cases, _ = load_workload(Path(self.tmp.name) / kind)
                inputs = {split: {generate.canonical([c.get("entry", "evaluate"), c["input"]])
                                  for c in cases if c["split"] == split} for split in ("visible", "holdout")}
                self.assertFalse(inputs["visible"] & inputs["holdout"])
        self.assertGreater(len(load_workload(Path(self.tmp.name) / "w1")[0]), 30)

    def test_w2_visible_cases_reveal_every_hidden_convention(self):
        self.assertFalse(set(generate.W2_HIDDEN) & set(self.manifests["w2"]["mutants_not_failing_visible"]))

    def test_w3_has_each_entry_in_both_splits(self):
        cases = json.loads((Path(self.tmp.name) / "w3" / "cases.json").read_text())
        for split, per in (("visible", 8), ("holdout", 24)):
            for entry in ("evaluate", "earliest_settlement", "payoff", "statement_line"):
                self.assertEqual(sum(1 for c in cases if c["split"] == split
                                     and c.get("entry", "evaluate") == entry), per)

    def test_reference_passes_every_case_in_the_sandbox(self):
        require_sandbox()
        sandbox = Sandbox(20)
        refs = {"w1": ROOT / "research" / "execution-pattern-phase1b" / "oracle.py",
                "w2": ROOT / "research" / "execution-pattern-phase1b" / "oracle.py",
                "w3": HERE / "w3_oracle.py"}
        for kind, ref in refs.items():
            with self.subTest(kind=kind):
                _, cases, _ = load_workload(Path(self.tmp.name) / kind)
                checks, status = sandbox.evaluate(ref.read_text(), cases)
                self.assertIsNone(status)
                self.assertTrue(all(checks.values()))


class Runner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("phase2_run", HERE / "run_phase2.py")
        cls.script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.script)

    def test_cap_and_models_are_the_authorised_ones(self):
        text = (HERE / "run_phase2.py").read_text()
        self.assertIn("CAP_USD = 10.0  # amendment 08", text)
        self.assertEqual(self.script.MAX_COMPLETION_TOKENS, 16000)
        self.assertEqual((self.script.MAIN_MODEL, self.script.REFERENCE_MODEL), ("claude-haiku-5-5", "claude-sonnet-5-5"))

    def test_arms_are_amendment_06s(self):
        amendment = (ROOT / "docs" / "research" / "execution-pattern-preregistration-amendment-06.md").read_text()
        for kind, arms in self.script.ARMS.items():
            for arm_id, workflow, repairs, feedback, rounds, calls in arms:
                shown = "planner_workers (`workers: 4`)" if workflow == "planner_workers" else workflow
                row = f"| {kind.upper()} | {arm_id} | {shown} | {repairs} | {feedback} | {rounds} | {calls} |"
                self.assertIn(row, amendment)

    def test_variants_pass_the_runner_validation(self):
        from profiler.profile import load_config
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "placeholder"}):
            for kind, arms in self.script.ARMS.items():
                for arm in arms:
                    config = self.script.SETTINGS | {"baseline": arm[0], "repetitions": 10, "seed": 1,
                                                  "variants": [self.script.variant(arm, self.script.MAIN_MODEL)]}
                    path = Path(tmp) / f"{kind}-{arm[0]}.json"
                    path.write_text(json.dumps(config))
                    self.assertEqual(load_config(path)["variants"][0]["max_model_calls"], arm[5])

    def test_strict_check_catches_format_errors_and_truncation(self):
        rows = [{"status": "accepted", "truncated_calls": 0},
                {"status": "invalid_tool_calls", "rejection": "tool_call_count=20", "truncated_calls": 0},
                {"status": "candidate_execution_error", "truncated_calls": 2},
                {"status": "http_400", "truncated_calls": 0}]
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "results.json").write_text(json.dumps({"attempts": {"I0": rows}}))
            self.assertEqual(self.script.runner_errors(Path(tmp)), ["http_400"])
            self.assertEqual(self.script.runner_errors(Path(tmp), strict=True),
                             ["http_400", "invalid_tool_calls:tool_call_count=20", "truncated:2"])

    def test_private_paths_stay_outside(self):
        out = subprocess.run([sys.executable, str(HERE / "run_phase2.py"), "--public", "x", "--private", "y",
                              "--out", "z"], capture_output=True, text=True, cwd=ROOT)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("must be outside the repository", out.stderr)


if __name__ == "__main__":
    unittest.main()
