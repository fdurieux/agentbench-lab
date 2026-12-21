"""Skip sandbox tests where the Linux sandbox is missing, except where it is required.

The scorer's sandbox needs Linux with bubblewrap, prlimit and /usr/bin/python3. Elsewhere
(macOS, a container without bubblewrap) the tests that run candidate code skip with the
reason. CI sets AGENTBENCH_REQUIRE_SANDBOX=1, so a missing sandbox fails there instead of
skipping silently.
"""
import functools
import os
import unittest

from profiler.sandbox import Sandbox, SandboxError


@functools.lru_cache(maxsize=1)
def sandbox_problem():
    """None if the sandbox works here, else the reason it does not."""
    try:
        Sandbox(4).verify()
    except SandboxError as exc:
        return str(exc)
    return None


def require_sandbox():
    """Raise SkipTest (or fail under AGENTBENCH_REQUIRE_SANDBOX=1) without a working sandbox."""
    problem = sandbox_problem()
    if problem is None:
        return
    if os.environ.get("AGENTBENCH_REQUIRE_SANDBOX") == "1":
        raise AssertionError(f"the sandbox is required here but unavailable: {problem}")
    raise unittest.SkipTest(f"sandbox unavailable: {problem}")


def needs_sandbox(test):
    @functools.wraps(test)
    def wrapper(*args, **kwargs):
        require_sandbox()
        return test(*args, **kwargs)
    return wrapper
