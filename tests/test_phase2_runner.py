"""Runner additions for phase 2: spec manifest, repair feedback, entry points, evaluator, planner and workers.

Fixture models only; no network, no paid call. Needs the same Linux sandbox as test_profiler.
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from profiler.model import Fixture, TOOL, read_spec_tool
from profiler.profile import _generate, load_workload
from profiler.sandbox import Sandbox
from profiler.trace import Trace
from sandbox_support import require_sandbox

ROOT = Path(__file__).resolve().parents[1]
LEGACY_TOOL = {
    "type": "function",
    "function": {
        "name": "read_spec",
        "description": "Read one normative specification fragment.",
        "parameters": {
            "type": "object",
            "properties": {"name": {"type": "string", "enum": ["policy", "openapi"]}},
            "required": ["name"],
            "additionalProperties": False,
        },
    },
}


class Recording(Fixture):
    def __init__(self, model):
        super().__init__(model)
        self.requests = []

    def complete(self, messages, tools, timeout):
        self.requests.append((json.loads(json.dumps(messages)), tools))
        return super().complete(messages, tools, timeout)


def variant(**changes):
    return {"id": "v", "model": "fixture-reference", "workflow": "inline", "concurrency": 1, "repair_attempts": 0,
            "transport_retries": 0, "max_model_calls": 8, "repair_feedback": "ids", "evaluator_rounds": 0,
            "workers": 2, "parameters": {}} | changes


def generate(fragments, visible, **changes):
    v = variant(**changes)
    client = Recording(v["model"])
    trace, calls, transport = Trace(), [], {"retries": 0, "repairs": 0}
    with trace.span("invoke_agent", "agent") as parent:
        source, repairs = _generate(client, v, {"request_timeout_s": 5}, fragments, visible, SANDBOX, trace,
                                    parent, calls, transport)
    return source, repairs, client, transport, trace


def setUpModule():
    global SANDBOX
    require_sandbox()
    SANDBOX = Sandbox(4)
    SANDBOX.verify()


class Phase2Runner(unittest.TestCase):
    def setUp(self):
        self.fragments, cases, _ = load_workload(ROOT / "workload")
        self.visible = [case for case in cases if case["split"] == "visible"]
        self.holdout = [case for case in cases if case["split"] == "holdout"]
        self.boundary = self.visible + [{
            "id": "visible-thirteen-days", "split": "visible", "group": "notice", "critical": False,
            "input": {"loan_status": "ACTIVE", "requested_principal_cents": 10000,
                      "outstanding_principal_cents": 100000, "request_date": "2026-06-01",
                      "requested_settlement_date": "2026-06-14"},
            "expected": {"status": "REJECTED", "reason": "NOTICE_TOO_SHORT", "settlement_date": None}}]

    def test_default_tool_is_unchanged(self):
        self.assertEqual(TOOL, LEGACY_TOOL)
        self.assertEqual(read_spec_tool(("policy", "openapi")), LEGACY_TOOL)
        _, _, client, _, _ = generate(self.fragments, self.visible, workflow="tools")
        self.assertEqual(client.requests[0][1], [LEGACY_TOOL])

    def test_spec_manifest_serves_every_fragment(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ("README.md", "policy.md", "openapi.yaml", "cases.json"):
                shutil.copyfile(ROOT / "workload" / name, folder / name)
            (folder / "notes.md").write_text("Unrelated release notes.", encoding="utf-8")
            (folder / "spec.json").write_text(json.dumps({"fragments": [
                {"name": "policy", "file": "policy.md", "description": "the rules"},
                {"name": "openapi", "file": "openapi.yaml", "description": "the contract"},
                {"name": "notes", "file": "notes.md", "description": "release notes"}]}), encoding="utf-8")
            fragments, _, hashes = load_workload(folder)
            self.assertIn("spec_manifest", hashes)
            source, _, client, _, _ = generate(fragments, self.visible, workflow="tools")
            tool = client.requests[0][1][0]["function"]
            self.assertEqual(tool["parameters"]["properties"]["name"]["enum"], ["policy", "openapi", "notes"])
            self.assertIn("- notes: release notes", tool["description"])
            self.assertEqual(sum(m["role"] == "tool" for m in client.requests[-1][0]), 3)
            inline = generate(fragments, self.visible)[2].requests[0][0][1]["content"]
            self.assertIn("\n\nnotes:\nUnrelated release notes.", inline)
            self.assertTrue(all(SANDBOX.evaluate(source, self.holdout)[0].values()))

    def test_output_feedback_shows_failing_visible_cases_only(self):
        _, repairs, client, _, _ = generate(self.fragments, self.boundary, model="fixture-short-notice",
                                            repair_attempts=1, repair_feedback="output")
        self.assertEqual(repairs, 1)
        feedback = client.requests[1][0][-1]["content"]
        self.assertIn("Failing visible cases", feedback)
        self.assertIn("expected {", feedback)
        self.assertNotIn("holdout-", json.dumps(client.requests))
        self.assertIn("- visible-thirteen-days: input", feedback)
        _, _, plain, _, _ = generate(self.fragments, self.boundary, model="fixture-short-notice", repair_attempts=1)
        self.assertNotIn("Failing visible cases", plain.requests[1][0][-1]["content"])

    def test_evaluator_round_fixes_a_flaw_it_finds(self):
        source, _, client, transport, trace = generate(self.fragments, self.visible, model="fixture-short-notice",
                                                       evaluator_rounds=1)
        self.assertEqual(transport["reviews"], 1)
        self.assertEqual(transport["roles"], {"generator": 2, "evaluator": 1})
        self.assertTrue(all(SANDBOX.evaluate(source, self.holdout)[0].values()))
        roles = [span["attributes"].get("profiler.role") for span in trace.spans if span["category"] == "model"]
        self.assertEqual(roles, [None, "evaluator", None])

    def test_planner_and_workers(self):
        source, _, client, transport, _ = generate(self.fragments, self.visible, workflow="planner_workers")
        self.assertEqual(transport["roles"], {"planner": 1, "worker": 1})
        self.assertIn("# --- part core ---", source)
        self.assertTrue(all(SANDBOX.evaluate(source, self.holdout)[0].values()))

    def test_entry_points(self):
        source = "def evaluate(x):\n    return {'a': x['n']}\n\ndef double(x):\n    return {'a': 2 * x['n']}\n"
        cases = [{"id": "one", "input": {"n": 2}, "expected": {"a": 2}},
                 {"id": "two", "entry": "double", "input": {"n": 2}, "expected": {"a": 4}}]
        self.assertEqual(SANDBOX.evaluate(source, cases), ({"one": True, "two": True}, None))

    def test_fixture_run_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"mode": "fixture", "baseline": "pw", "repetitions": 2, "slo_s": 30, "variants": [
                {"id": "pw", "model": "fixture-reference", "workflow": "planner_workers", "pricing": {}},
                {"id": "ev", "model": "fixture-short-notice", "evaluator_rounds": 1, "pricing": {}}]}
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps(config), encoding="utf-8")
            out = Path(tmp) / "out"
            process = subprocess.run([sys.executable, "-m", "profiler", "run", "--config", str(path), "--out", str(out)],
                                     cwd=ROOT, capture_output=True, text=True, timeout=60)
            self.assertEqual(process.returncode, 0, process.stderr)
            rows = {row["id"]: row for row in json.loads((out / "results.json").read_text())["variants"]}
            self.assertEqual((rows["pw"]["accepted"], rows["ev"]["accepted"]), (2, 2))
            self.assertEqual((rows["pw"]["model_calls"], rows["ev"]["reviews"]), (4, 2))


if __name__ == "__main__":
    unittest.main()
