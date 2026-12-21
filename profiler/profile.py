"""Run and score matched coding-agent experiments."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, UTC
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import random
import re
import time
from urllib.parse import urlsplit

from .model import ChatEndpoint, Fixture, ModelError, read_spec_tool
from .sandbox import MAX_CODE, Sandbox, SandboxError
from .trace import Trace

SYSTEM = (
    "Implement the requested Python function. Return only the complete Python file as text "
    "or in one Python code fence. Use only the Python standard library. "
    "The spec fragments are authoritative. Your function takes a decoded JSON object."
)
PLANNER = (
    "You plan the implementation of a Python module for other engineers. Split the work into independent parts "
    "that can be written separately. Reply with JSON only: {\"parts\": [{\"name\": str, \"functions\": [str], "
    "\"instructions\": str}]}. Every public function the spec requires belongs to exactly one part."
)
WORKER = (
    "Implement only the functions your part names, in one Python file, using only the Python standard library. "
    "Return only the file as text or in one Python code fence. Prefix every private helper with an underscore "
    "and your part's name, so parts can be joined into one module. The spec fragments are authoritative. "
    "Each public function takes a decoded JSON object."
)
EVALUATOR = (
    "You review a candidate Python file against its specification before it ships. You cannot run it. "
    "Reply with JSON only: {\"approve\": bool, \"issues\": [str]}. Approve unless you find a concrete "
    "deviation from the spec; name each one precisely."
)
SPECS = {"policy": "policy.md", "openapi": "openapi.yaml"}
SPEC_TITLES = {"policy": "Policy", "openapi": "OpenAPI"}
WORKFLOWS = ("inline", "tools", "planner_workers")
MAX_FRAGMENTS = 64
MAX_SPEC_BYTES = 600_000
MAX_TOOL_CALLS = 16  # read_spec calls served from one reply (4 until amendment 08)
FEEDBACK_CASES, FEEDBACK_CHARS = 5, 800
RATES = ("input_per_million", "cached_input_per_million", "output_per_million", "hourly")
FIXTURES = {"fixture-reference", "fixture-short-notice"}


def read_json(path):
    with Path(path).open(encoding="utf-8") as stream:
        return json.load(stream)


def _number(value, name, low, high, *, integer=False):
    if type(value) not in ({int} if integer else {int, float}) or not low <= value <= high:
        raise ValueError(f"{name} must be {'an integer' if integer else 'a number'} in [{low}, {high}]")
    return value


def _label(value, name):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9._-]{1,80}", value):
        raise ValueError(f"{name} must use letters, numbers, dots, underscores, or hyphens")
    return value


def load_config(path):
    config = read_json(path)
    if not isinstance(config, dict) or not isinstance(config.get("variants"), list) or not config["variants"]:
        raise ValueError("config requires a nonempty variants list")
    defaults = {
        "mode": "fixture", "repetitions": 5, "seed": 42, "slo_s": 10, "request_timeout_s": 30,
        "judge_timeout_s": 4, "min_pass_rate": 1, "min_on_time_rate": 0.95,
        "max_critical_failures": 0,
    }
    settings = defaults | config
    for key, low, high in (
        ("slo_s", 0.001, 86400), ("request_timeout_s", 0.1, 3600),
        ("judge_timeout_s", 0.1, 60), ("min_pass_rate", 0, 1), ("min_on_time_rate", 0, 1),
    ):
        _number(settings[key], key, low, high)
    for key, high in (("repetitions", 10_000), ("seed", 2**32), ("max_critical_failures", 10_000_000)):
        _number(settings[key], key, 1 if key == "repetitions" else 0, high, integer=True)
    mode = settings["mode"]
    if mode not in ("fixture", "live"):
        raise ValueError("mode must be fixture or live")
    variants = []
    for entry in settings["variants"]:
        if not isinstance(entry, dict):
            raise ValueError("each variant must be an object")
        variant = {
            "workflow": "inline", "concurrency": 1, "repair_attempts": 0, "transport_retries": 0,
            "max_model_calls": 8, "repair_feedback": "ids", "evaluator_rounds": 0, "workers": 4, "parameters": {}, "hardware": "unspecified", "runtime": "unspecified",
        } | entry
        _label(variant["id"], "variant id")
        if not isinstance(variant["model"], str) or not variant["model"].strip():
            raise ValueError("variant model must be a nonempty string")
        if variant["workflow"] not in WORKFLOWS:
            raise ValueError("workflow must be " + ", ".join(WORKFLOWS))
        if variant["repair_feedback"] not in ("ids", "output"):
            raise ValueError("repair_feedback must be ids or output")
        for key, low, high in (
            ("concurrency", 1, 128), ("repair_attempts", 0, 10),
            ("transport_retries", 0, 10), ("max_model_calls", 1, 60),
            ("evaluator_rounds", 0, 5), ("workers", 1, 16),
        ):
            _number(variant[key], key, low, high, integer=True)
        parameters = variant["parameters"]
        reserved = {"model", "messages", "stream", "n", "tools", "functions", "tool_choice", "function_call"}
        if not isinstance(parameters, dict) or reserved.intersection(parameters):
            raise ValueError("parameters must be an object without reserved chat fields")
        pricing = variant.get("pricing")
        if pricing is None:
            raise ValueError("each variant needs explicit pricing, including zero rates when appropriate")
        if not isinstance(pricing, dict) or set(pricing) - {*RATES, "utilization"}:
            raise ValueError("invalid pricing fields")
        pricing = {key: pricing.get(key, 0) for key in RATES} | {"utilization": pricing.get("utilization", 1)}
        if "cached_input_per_million" not in variant["pricing"]:
            pricing["cached_input_per_million"] = pricing["input_per_million"]
        for key in RATES:
            _number(pricing[key], key, 0, 1_000_000)
        _number(pricing["utilization"], "utilization", 0.0001, 1)
        variant["pricing"] = pricing
        if mode == "fixture":
            if variant["model"] not in FIXTURES:
                raise ValueError("unknown fixture model")
        else:
            endpoint = urlsplit(variant["endpoint"])
            if (endpoint.scheme not in ("http", "https") or not endpoint.hostname or endpoint.username
                    or endpoint.password or endpoint.query or endpoint.fragment):
                raise ValueError("set a Chat Completions HTTP(S) URL without embedded credentials or query")
            if endpoint.scheme == "http" and endpoint.hostname not in ("127.0.0.1", "localhost", "::1"):
                raise ValueError("HTTPS is required for non-loopback endpoints")
            if variant.get("api_key_env"):
                env_name = variant["api_key_env"]
                if not isinstance(env_name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", env_name):
                    raise ValueError("api_key_env must be an environment variable name")
                if not os.environ.get(env_name):
                    raise ValueError(f"set the {env_name} environment variable before running")
        variants.append(variant)
    ids = [variant["id"] for variant in variants]
    if len(ids) != len(set(ids)) or settings.get("baseline") not in ids:
        raise ValueError("variant ids must be unique and baseline must name one variant")
    settings["variants"] = variants
    return settings


class Fragments(dict):
    """The brief and spec fragments, in order; descriptions come from an optional spec.json manifest."""
    descriptions = None


def _manifest(directory):
    path = directory / "spec.json"
    if not path.exists():
        return dict(SPECS), None
    data = read_json(path)
    entries = data.get("fragments") if isinstance(data, dict) else None
    if not isinstance(entries, list) or not 1 <= len(entries) <= MAX_FRAGMENTS:
        raise ValueError(f"spec.json needs 1 to {MAX_FRAGMENTS} fragments")
    files, descriptions = {}, {}
    for entry in entries:
        name = _label(entry.get("name") if isinstance(entry, dict) else None, "fragment name")
        filename = entry.get("file")
        description = entry.get("description", "")
        if (name == "brief" or name in files or not isinstance(filename, str) or not isinstance(description, str)
                or len(description) > 300 or Path(filename).name != filename):
            raise ValueError(f"invalid spec fragment {name}")
        files[name], descriptions[name] = filename, description
    return files, descriptions


def load_workload(directory):
    directory = Path(directory)
    files, descriptions = _manifest(directory)
    paths = {"brief": "README.md", **files}
    parts = Fragments((name, (directory / filename).read_text(encoding="utf-8")) for name, filename in paths.items())
    parts.descriptions = descriptions
    if sum(len(text.encode()) for text in parts.values()) > MAX_SPEC_BYTES:
        raise ValueError("the brief and spec fragments exceed the size limit")
    cases_file = directory / "cases.json"
    cases = read_json(cases_file)
    if not isinstance(cases, list) or not cases:
        raise ValueError("cases.json must contain a nonempty array")
    ids = set()
    for case in cases:
        case_id = _label(case["id"], "case id")
        if (case_id in ids or case["split"] not in ("visible", "holdout")
                or type(case["critical"]) is not bool or not isinstance(case["group"], str)
                or not isinstance(case["input"], dict) or not isinstance(case["expected"], dict)
                or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", case.get("entry", "evaluate"))):
            raise ValueError(f"invalid or duplicate case {case_id}")
        ids.add(case_id)
    if {case["split"] for case in cases} != {"visible", "holdout"}:
        raise ValueError("the workload needs both visible and holdout cases")
    hashes = {name: sha256(text.encode()).hexdigest() for name, text in parts.items()}
    if descriptions is not None:
        hashes["spec_manifest"] = sha256((directory / "spec.json").read_bytes()).hexdigest()
    hashes["cases"] = sha256(cases_file.read_bytes()).hexdigest()
    return parts, cases, hashes


def _model_attributes(attributes, usage):
    if usage:
        attributes.update({
            "gen_ai.usage.input_tokens": usage.input_tokens,
            "gen_ai.usage.output_tokens": usage.output_tokens,
            "gen_ai.usage.cache_read.input_tokens": usage.cached_input_tokens,
        })


def _execute_tools(message, messages, fragments, trace, parent):
    calls = message["tool_calls"]
    if not isinstance(calls, list) or not 1 <= len(calls) <= MAX_TOOL_CALLS:
        count = len(calls) if isinstance(calls, list) else "not_a_list"
        raise ModelError("invalid_tool_calls", detail=f"tool_call_count={count}")
    packed = []
    answers = []
    for call in calls:
        reason = "call_shape"
        try:
            identifier = call["id"]
            function = call["function"]
            arguments = function["arguments"]
            name = function["name"]
            if name != "read_spec":
                reason = "tool_name"
                raise ValueError
            if (not isinstance(identifier, str) or len(identifier) > 256 or not isinstance(arguments, str)
                    or len(arguments) > 1000 or call["type"] != "function"):
                raise ValueError
            packed.append({"id": identifier, "type": "function", "function": function})
            reason = "arguments"
            args = json.loads(arguments)
            key = args["name"]
            if not isinstance(key, str) or set(args) != {"name"}:
                raise ValueError
            if key not in fragments or key == "brief":
                reason = "unknown_fragment"
                raise ValueError
        except (KeyError, TypeError, ValueError, RecursionError) as exc:
            raise ModelError("invalid_tool_calls", detail=reason) from exc
        with trace.span("execute_tool read_spec", "tools", parent, **{
            "gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "read_spec",
            "profiler.spec_fragment": key,
        }):
            answers.append({"role": "tool", "tool_call_id": identifier, "content": fragments[key]})
    messages.append({"role": "assistant", "content": message.get("content"), "tool_calls": packed})
    messages.extend(answers)


def _source(content):
    if not isinstance(content, str) or len(content.encode("utf-8", errors="replace")) > MAX_CODE:
        raise ModelError("missing_or_oversized_code")
    stripped = content.strip()
    fenced = re.fullmatch(r"```(?:python|py)?[ \t]*\r?\n(.*?)\r?\n```[ \t]*", stripped, re.DOTALL | re.I)
    if fenced:
        stripped = fenced[1].strip()
    if not stripped:
        raise ModelError("missing_or_oversized_code")
    try:
        stripped.encode("utf-8")
    except UnicodeError as exc:
        raise ModelError("invalid_code_encoding") from exc
    return stripped


def _inline_spec(fragments):
    """Every spec fragment under a heading, as the inline workflow gives it."""
    return "".join(f"\n\n{SPEC_TITLES.get(name, name)}:\n{text}" for name, text in fragments.items() if name != "brief")


def _json_reply(content):
    """A JSON object from a reply, allowing one code fence."""
    if not isinstance(content, str):
        raise ValueError("no content")
    text = content.strip()
    fenced = re.fullmatch(r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n```[ \t]*", text, re.DOTALL | re.I)
    value = json.loads(fenced[1] if fenced else text)
    if not isinstance(value, dict):
        raise ValueError("not an object")
    return value


def _clip(value):
    text = json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)
    return text if len(text) <= FEEDBACK_CHARS else text[:FEEDBACK_CHARS] + "..."


def _repair_message(variant, results, status, outputs, visible):
    failures = ", ".join(case_id for case_id, passed in results.items() if not passed)
    text = f"Visible checks failed ({failures}). Recheck the rules and return the complete corrected file."
    if variant["repair_feedback"] != "output":
        return text
    lines = []
    for case in [case for case in visible if not results[case["id"]]][:FEEDBACK_CASES]:
        actual = f"<{status}>" if status else _clip(outputs.get(case["id"]))
        lines.append(f"- {case['id']}: input {_clip(case['input'])}; expected {_clip(case['expected'])}; "
                     f"actual {actual}")
    return text + "\n\nFailing visible cases (first " + str(len(lines)) + "):\n" + "\n".join(lines)


class _Session:
    """Model calls for one attempt: one budget, transport retries, one span per call."""

    def __init__(self, client, variant, config, trace, parent, calls, transport):
        self.client, self.variant, self.config = client, variant, config
        self.trace, self.parent, self.calls, self.transport = trace, parent, calls, transport

    def has_budget(self):
        return len(self.calls) < self.variant["max_model_calls"]

    def ask(self, messages, tools, role="generator"):
        variant = self.variant
        while True:
            if not self.has_budget():
                raise ModelError("model_call_limit")
            attributes = {"gen_ai.operation.name": "chat", "gen_ai.request.model": variant["model"]}
            if role != "generator":
                attributes["profiler.role"] = role
            with self.trace.span("chat " + variant["model"], "model", self.parent, **attributes) as span:
                attributes = span["attributes"]
                try:
                    reply = self.client.complete(messages, tools, self.config["request_timeout_s"])
                except ModelError as exc:
                    self.calls.append(exc.usage)
                    _model_attributes(attributes, exc.usage)
                    attributes["error.type"] = exc.code
                    if exc.retryable and self.transport["retries"] < variant["transport_retries"]:
                        self.transport["retries"] += 1
                        continue
                    raise
                self.calls.append(reply.usage)
                roles = self.transport.setdefault("roles", {})
                roles[role] = roles.get(role, 0) + 1
                _model_attributes(attributes, reply.usage)
                attributes["gen_ai.response.model"] = reply.served_model
                if reply.finish_reason is not None:
                    attributes["gen_ai.response.finish_reasons"] = [reply.finish_reason]
                    if reply.finish_reason == "length":
                        self.transport["truncated"] = self.transport.get("truncated", 0) + 1
            return reply.message


def _write_file(session, messages, tools, fragments):
    """Ask until the model returns a file, serving read_spec calls; returns (source, raw content)."""
    while True:
        message = session.ask(messages, tools)
        if message.get("tool_calls"):
            if not tools:
                raise ModelError("unexpected_tool_calls")
            _execute_tools(message, messages, fragments, session.trace, session.parent)
            continue
        return _source(message.get("content")), message["content"]


def _plan_and_build(session, variant, fragments):
    """planner_workers: one planning call, parallel worker calls, then the parts joined into one file."""
    spec = fragments["brief"] + _inline_spec(fragments)
    reply = session.ask([{"role": "system", "content": PLANNER}, {"role": "user", "content": spec}], None, "planner")
    try:
        detail = "plan_unparsed"
        parts = _json_reply(reply.get("content"))["parts"]
        detail = "part_count"
        if not isinstance(parts, list) or not 1 <= len(parts) <= 8:
            raise ValueError("part count")
        detail = "part_shape"
        for part in parts:
            _label(part["name"], "part name")
            if (not isinstance(part["functions"], list) or not part["functions"]
                    or not all(isinstance(f, str) and f.isidentifier() for f in part["functions"])
                    or not isinstance(part["instructions"], str)):
                raise ValueError("part shape")
    except (KeyError, TypeError, ValueError, RecursionError) as exc:
        raise ModelError("invalid_plan", detail=detail) from exc
    if len(session.calls) + len(parts) > variant["max_model_calls"]:
        raise ModelError("plan_exceeds_call_limit")

    def build(part):
        brief = json.dumps({"name": part["name"], "functions": part["functions"],
                            "instructions": part["instructions"][:4000]}, ensure_ascii=False)
        messages = [{"role": "system", "content": WORKER},
                    {"role": "user", "content": spec + "\n\nYour part:\n" + brief}]
        return _source(session.ask(messages, None, "worker").get("content"))

    with ThreadPoolExecutor(max_workers=variant["workers"]) as executor:
        sources = list(executor.map(build, parts))
    joined = "\n\n".join(f"# --- part {part['name']} ---\n{source}" for part, source in zip(parts, sources))
    if len(joined.encode()) > MAX_CODE:
        raise ModelError("missing_or_oversized_code")
    return joined


def _review(session, fragments, source, results):
    """One evaluator call; returns (approved, issues)."""
    passed = sum(results.values())
    summary = f"Visible checks: {passed} of {len(results)} passed."
    if passed < len(results):
        summary += " Failing: " + ", ".join(case_id for case_id, ok in results.items() if not ok) + "."
    content = (fragments["brief"] + _inline_spec(fragments) + "\n\n" + summary
               + "\n\nCandidate file:\n```python\n" + source + "\n```")
    reply = session.ask([{"role": "system", "content": EVALUATOR}, {"role": "user", "content": content}], None,
                        "evaluator")
    try:
        verdict = _json_reply(reply.get("content"))
        issues = [str(item)[:500] for item in verdict.get("issues", [])][:10]
        return bool(verdict["approve"]), issues
    except (KeyError, TypeError, ValueError, RecursionError):
        session.trace.spans[-1]["attributes"]["profiler.evaluator_unparsed"] = True
        return True, []


def _generate(client, variant, config, fragments, visible, sandbox, trace, parent, calls, transport):
    session = _Session(client, variant, config, trace, parent, calls, transport)
    use_tools = variant["workflow"] == "tools"
    names = [name for name in fragments if name != "brief"]
    tools = [read_spec_tool(names, getattr(fragments, "descriptions", None))] if use_tools else None
    prompt = fragments["brief"] if use_tools else fragments["brief"] + _inline_spec(fragments)
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
    if variant["workflow"] == "planner_workers":
        source = _plan_and_build(session, variant, fragments)
        content = source
    else:
        source, content = _write_file(session, messages, tools, fragments)
    repairs, rounds = 0, 0
    if variant["repair_attempts"] == 0 and variant["evaluator_rounds"] == 0:
        return source, repairs
    while True:
        with trace.span("visible_tests", "visible_tests", parent) as check_span:
            results, status, outputs = sandbox.evaluate(source, visible, with_outputs=True)
            if status == "sandbox_error":
                raise SandboxError("the code sandbox stopped working during the run")
            check_span["attributes"]["profiler.checks_passed"] = sum(results.values())
        if not all(results.values()) and repairs < variant["repair_attempts"]:
            if not session.has_budget():
                return source, repairs
            repairs += 1
            transport["repairs"] = repairs
            follow_up = _repair_message(variant, results, status, outputs, visible)
        elif rounds < variant["evaluator_rounds"] and session.has_budget():
            rounds += 1
            transport["reviews"] = rounds
            try:
                approved, issues = _review(session, fragments, source, results)
            except ModelError as exc:
                if exc.code == "model_call_limit":
                    return source, repairs
                raise
            if approved or not issues:
                return source, repairs
            follow_up = ("A reviewer found these issues:\n" + "\n".join(f"- {issue}" for issue in issues)
                         + "\nFix the ones that are real and return the complete corrected file.")
        else:
            return source, repairs
        messages.extend(({"role": "assistant", "content": content}, {"role": "user", "content": follow_up}))
        try:
            source, content = _write_file(session, messages, tools, fragments)
        except ModelError as exc:
            if exc.code == "model_call_limit":
                return source, repairs
            raise


def _token_cost(calls, pricing):
    known = 0.0
    complete = True
    rates = (
        pricing["input_per_million"], pricing["cached_input_per_million"], pricing["output_per_million"],
    )
    if not any(rates):
        return known, complete
    for usage in calls:
        if usage is None:
            complete = False
            continue
        cached = usage.cached_input_tokens
        if cached is None and rates[0] != rates[1]:
            complete = False
            known += (usage.input_tokens * min(rates[:2]) + usage.output_tokens * rates[2]) / 1_000_000
            continue
        cached = cached or 0
        known += ((usage.input_tokens - cached) * rates[0] + cached * rates[1]
                  + usage.output_tokens * rates[2]) / 1_000_000
    return known, complete


def _task(index, variant, config, fragments, visible, sandbox):
    trace = Trace()
    client = Fixture(variant["model"]) if config["mode"] == "fixture" else ChatEndpoint(variant)
    calls = []
    transport = {"retries": 0, "repairs": 0}
    status = None
    candidate = None
    tags = {"profiler.variant": variant["id"], "profiler.attempt": index}
    with trace.span("invoke_agent", "agent", **tags, **{"gen_ai.operation.name": "invoke_agent"}) as parent:
        try:
            candidate, _ = _generate(client, variant, config, fragments, visible, sandbox, trace, parent, calls, transport)
        except ModelError as exc:
            status = exc.code
            parent["attributes"]["error.type"] = status
            if exc.detail:
                parent["attributes"]["profiler.rejection"] = exc.detail
                transport["rejection"] = exc.detail
    latency_ns = parent["duration_ns"]
    cost, cost_complete = _token_cost(calls, variant["pricing"])
    durations = trace.spans_by_category()
    components = {key: durations.get(key, 0) for key in ("model", "tools", "visible_tests")}
    components["other"] = max(0, latency_ns - sum(components.values()))
    outcome = {
        "attempt": index, "trace_id": trace.id, "latency_ms": latency_ns / 1e6,
        "components_ms": {key: nanos / 1e6 for key, nanos in components.items()},
        "status": status, "model_calls": len(calls),
        "transport_retries": transport["retries"], "repairs": transport["repairs"],
        "reviews": transport.get("reviews", 0), "calls_by_role": transport.get("roles", {}),
        "truncated_calls": transport.get("truncated", 0), "rejection": transport.get("rejection"),
        "known_token_cost_usd": cost, "token_cost_complete": cost_complete,
        "reported_input_tokens": sum(item.input_tokens for item in calls if item),
        "reported_output_tokens": sum(item.output_tokens for item in calls if item),
        "calls_with_usage": sum(item is not None for item in calls),
    }
    return outcome, trace, candidate


def _score(run, cases, sandbox, config, variant_id):
    outcome, trace, candidate = run
    checks = {}
    status = outcome["status"]
    acceptance_ms = 0.0
    if candidate is not None:
        with trace.span("acceptance_tests", "acceptance_tests", trace.spans[0], **{
            "profiler.variant": variant_id, "profiler.attempt": outcome["attempt"],
        }) as span:
            checks, status = sandbox.evaluate(candidate, cases)
            if status in {"sandbox_error", "judge_timeout"}:
                if status == "sandbox_error":
                    raise SandboxError("the code sandbox stopped working during the run")
                span["attributes"]["error.type"] = status
            span["attributes"]["profiler.checks_passed"] = sum(checks.values())
            span["attributes"]["profiler.checks_total"] = len(cases)
        acceptance_ms = span["duration_ns"] / 1e6
    accepted = bool(checks) and all(checks.values())
    critical_failures = 0
    if status is None:
        critical_failures = sum(case["critical"] and not checks[case["id"]] for case in cases)
    outcome.update({
        "status": status or ("accepted" if accepted else "acceptance_failed"),
        "accepted": accepted, "on_time_accepted": accepted and outcome["latency_ms"] <= config["slo_s"] * 1000,
        "acceptance_ms": acceptance_ms, "checks": checks, "critical_failures": critical_failures,
    })
    return outcome, trace


def _summarize(variant, config, attempts, cases, elapsed_s):
    total = len(attempts)
    accepted = sum(row["accepted"] for row in attempts)
    on_time = sum(row["on_time_accepted"] for row in attempts)
    critical = sum(row["critical_failures"] for row in attempts)
    pricing = variant["pricing"]
    hardware_cost = elapsed_s * pricing["hourly"] / (3600 * pricing["utilization"])
    known_cost = sum(row["known_token_cost_usd"] for row in attempts) + hardware_cost
    cost_complete = all(row["token_cost_complete"] for row in attempts)
    eligible = (accepted / total >= config["min_pass_rate"] and on_time / total >= config["min_on_time_rate"]
                and critical <= config["max_critical_failures"] and on_time > 0)
    tail = sorted(attempts, key=lambda row: row["latency_ms"])[math.ceil(0.95 * total) - 1]
    groups = {}
    for case in cases:
        group = groups.setdefault(case["group"], {"passed": 0, "total": 0, "failed_checks": []})
        passed = sum(row["checks"].get(case["id"], False) for row in attempts)
        group["passed"] += passed
        group["total"] += total
        if passed < total:
            group["failed_checks"].append(case["id"])
    return {
        "id": variant["id"], "model": variant["model"], "workflow": variant["workflow"],
        "repair_attempts": variant["repair_attempts"], "repair_feedback": variant["repair_feedback"],
        "evaluator_rounds": variant["evaluator_rounds"],
        "runtime": variant["runtime"], "hardware": variant["hardware"], "concurrency": variant["concurrency"],
        "attempts": total, "accepted": accepted, "on_time_accepted": on_time, "critical_failures": critical,
        "p95_ms": tail["latency_ms"], "p95_trace_id": tail["trace_id"], "p95_components_ms": tail["components_ms"],
        "wall_seconds": elapsed_s, "dedicated_cost_usd": hardware_cost, "known_cost_usd": known_cost,
        "cost_complete": cost_complete, "cost_per_on_time_accepted_usd": known_cost / on_time
        if on_time and cost_complete else None, "requirements_met": eligible, "groups": groups,
        "statuses": dict(Counter(row["status"] for row in attempts)),
        "model_calls": sum(row["model_calls"] for row in attempts),
        "transport_retries": sum(row["transport_retries"] for row in attempts),
        "repairs": sum(row["repairs"] for row in attempts),
        "reviews": sum(row.get("reviews", 0) for row in attempts),
    }


def run(config, workload):
    fragments, cases, hashes = workload
    sandbox = Sandbox(config["judge_timeout_s"])
    sandbox.verify()
    visible = [case for case in cases if case["split"] == "visible"]
    summaries = []
    attempts_by_variant = {}
    traces = []
    variants = config["variants"].copy()
    random.Random(config["seed"]).shuffle(variants)
    started = datetime.now(UTC).isoformat()
    for variant in variants:
        print(f"Running {variant['id']} ({config['repetitions']} attempts, concurrency {variant['concurrency']})", flush=True)
        with ThreadPoolExecutor(max_workers=variant["concurrency"]) as executor:
            before = time.perf_counter()
            runs = list(executor.map(
                lambda index: _task(index, variant, config, fragments, visible, sandbox),
                range(1, config["repetitions"] + 1),
            ))
            elapsed = time.perf_counter() - before
            scored = list(executor.map(lambda run: _score(run, cases, sandbox, config, variant["id"]), runs))
        outcomes = [outcome for outcome, _ in scored]
        traces.extend(trace for _, trace in scored)
        attempts_by_variant[variant["id"]] = outcomes
        summaries.append(_summarize(variant, config, outcomes, cases, elapsed))
    ranking = sorted(
        (row for row in summaries if row["requirements_met"] and row["cost_complete"]),
        key=lambda row: (row["cost_per_on_time_accepted_usd"], row["p95_ms"], row["id"]),
    )
    # Endpoint hosts and engine metadata can be meaningful in a private manifest.
    # Persist hashes and the public comparison fields, and avoid echoing request parameters.
    config_digest = sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
    runner_hash = sha256()
    for source in sorted(Path(__file__).parent.glob("*.py")):
        runner_hash.update(source.name.encode() + b"\0" + source.read_bytes() + b"\0")
    metadata = {key: config[key] for key in (
        "mode", "repetitions", "seed", "slo_s", "min_pass_rate", "min_on_time_rate", "max_critical_failures", "baseline",
    )}
    metadata.update({
        "started_at_utc": started, "workload_sha256": hashes, "config_sha256": config_digest,
        "runner_sha256": runner_hash.hexdigest(), "execution_order": [variant["id"] for variant in variants],
    })
    return {"schema_version": 1, "run": metadata, "variants": summaries, "attempts": attempts_by_variant,
            "ranking": [row["id"] for row in ranking]}, traces
