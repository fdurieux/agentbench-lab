"""Amendment 08 harness fixes: tool-call limit, rejection reasons, finish reasons. No sandbox needed."""
import json
import unittest

from profiler.model import ModelError, Reply, Usage
from profiler.profile import MAX_TOOL_CALLS, _execute_tools, _plan_and_build, _Session
from profiler.trace import Trace

FRAGMENTS = {"brief": "Implement evaluate.", **{f"f{n}": f"fragment {n}" for n in range(20)}}


def tool_message(names, name="read_spec"):
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": f"c{n}", "type": "function", "function": {"name": name, "arguments": json.dumps({"name": key})}}
        for n, key in enumerate(names)]}


class Scripted:
    def __init__(self, *replies):
        self.replies = list(replies)

    def complete(self, messages, tools, timeout):
        return self.replies.pop(0)


def session(client, **changes):
    variant = {"id": "v", "model": "m", "max_model_calls": 10, "transport_retries": 0, "workers": 2} | changes
    trace = Trace()
    transport = {"retries": 0, "repairs": 0}
    with trace.span("invoke_agent", "agent") as parent:
        pass
    return _Session(client, variant, {"request_timeout_s": 5}, trace, parent, [], transport), trace, transport


class ToolCalls(unittest.TestCase):
    def run_tools(self, message):
        trace = Trace()
        with trace.span("invoke_agent", "agent") as parent:
            messages = []
            _execute_tools(message, messages, FRAGMENTS, trace, parent)
        return messages

    def test_more_than_four_calls_are_served(self):
        messages = self.run_tools(tool_message([f"f{n}" for n in range(6)]))
        self.assertEqual(sum(m["role"] == "tool" for m in messages), 6)

    def test_limit_and_reasons(self):
        cases = [
            (tool_message([f"f{n % 20}" for n in range(MAX_TOOL_CALLS + 1)]), f"tool_call_count={MAX_TOOL_CALLS + 1}"),
            (tool_message(["missing"]), "unknown_fragment"),
            (tool_message(["brief"]), "unknown_fragment"),
            (tool_message(["f1"], name="search"), "tool_name"),
            ({"tool_calls": [{"id": "c", "type": "function", "function": {"name": "read_spec",
                                                                         "arguments": "{bad"}}]}, "arguments"),
        ]
        for message, reason in cases:
            with self.subTest(reason=reason), self.assertRaises(ModelError) as caught:
                self.run_tools(message)
            self.assertEqual((caught.exception.code, caught.exception.detail), ("invalid_tool_calls", reason))


class PlansAndTruncation(unittest.TestCase):
    def test_unparsed_plan_names_its_reason(self):
        client = Scripted(Reply({"role": "assistant", "content": "Here is the plan: {\"parts\": []}"},
                                Usage(10, 10, 0), "m", "stop"))
        s, _, _ = session(client)
        with self.assertRaises(ModelError) as caught:
            _plan_and_build(s, s.variant, {"brief": "b", "policy": "p"})
        self.assertEqual((caught.exception.code, caught.exception.detail), ("invalid_plan", "plan_unparsed"))

    def test_too_many_parts_names_its_reason(self):
        plan = {"parts": [{"name": f"p{n}", "functions": [f"f{n}"], "instructions": ""} for n in range(9)]}
        client = Scripted(Reply({"role": "assistant", "content": json.dumps(plan)}, Usage(10, 10, 0), "m"))
        s, _, _ = session(client)
        with self.assertRaises(ModelError) as caught:
            _plan_and_build(s, s.variant, {"brief": "b", "policy": "p"})
        self.assertEqual(caught.exception.detail, "part_count")

    def test_length_finish_is_counted_and_traced(self):
        client = Scripted(Reply({"role": "assistant", "content": "x"}, Usage(10, 10, 0), "m", "length"),
                          Reply({"role": "assistant", "content": "y"}, Usage(10, 10, 0), "m", "stop"),
                          Reply({"role": "assistant", "content": "z"}, Usage(10, 10, 0), "m"))
        s, trace, transport = session(client)
        for _ in range(3):
            s.ask([{"role": "user", "content": "q"}], None)
        reasons = [span["attributes"].get("gen_ai.response.finish_reasons") for span in trace.spans
                   if span["name"].startswith("chat")]
        self.assertEqual(reasons, [["length"], ["stop"], None])
        self.assertEqual(transport["truncated"], 1)


if __name__ == "__main__":
    unittest.main()
