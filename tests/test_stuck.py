"""
tests/test_stuck.py — identical-call streak detection in the loop (arXiv:2609.20804 §A.4):
a reminder once per streak at REMIND_AT, a different reminder when every call failed, and
termination of an identical FAILING streak at STOP_AT. Successful repeats never terminate.
"""

import threading
from types import SimpleNamespace

from agent.governance.stuck import StuckDetector
from agent.loop import AgentLoop


class FakeRegistry:
    def __init__(self, is_error=False):
        self.calls = []
        self.is_error = is_error

    def get_openai_tools(self):
        return []

    def execute(self, name, args, confirm_callback=None):
        self.calls.append((name, args))
        return SimpleNamespace(
            output="boom" if self.is_error else f"ran {name}", is_error=self.is_error
        )


class FakeLLMClient:
    def __init__(self, responses):
        self.responses = list(responses)

    def chat_completion(self, **kwargs):
        if not self.responses:
            return _response(content="done")
        return self.responses.pop(0)


def _tool_call(call_id, name, arguments):
    return SimpleNamespace(id=call_id, function=SimpleNamespace(name=name, arguments=arguments))


def _response(content="", tool_calls=None, finish_reason="stop"):
    msg = SimpleNamespace(content=content, tool_calls=tool_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=msg, finish_reason=finish_reason)])


def _bare_loop(llm_client, registry):
    loop = object.__new__(AgentLoop)
    loop.llm_client = llm_client
    loop.registry = registry
    loop.history = [{"role": "system", "content": "sys"}]
    loop.confirm_callback = lambda prompt: True
    loop.output_callback = lambda msg_type, content: None
    loop.turn_lock = threading.Lock()
    loop.cancel_event = threading.Event()
    return loop


def _no_orphans(messages):
    open_ids = set()
    for m in messages:
        if m.get("role") == "assistant":
            open_ids = {tc["id"] for tc in (m.get("tool_calls") or [])}
        elif m.get("role") == "tool":
            assert m.get("tool_call_id") in open_ids


def _same_call(arguments='{"cmd": "make"}'):
    return _response(tool_calls=[_tool_call("id", "run_command", arguments)])


# --- the pure detector -------------------------------------------------------------------------


def test_detector_reminds_once_per_streak_and_terminates_only_failing_streaks():
    d = StuckDetector(remind_at=3, stop_at=5)
    notes = [d.observe("t", "a", True) for _ in range(5)]
    assert notes[0] == (None, False) and notes[1] == (None, False)
    assert "keeps failing" in notes[2][0] and notes[2][1] is False
    assert notes[3] == (None, False), "one reminder per streak"
    assert notes[4][1] is True and "failed every time" in notes[4][0]

    d = StuckDetector(remind_at=3, stop_at=5)
    notes = [d.observe("t", "a", False) for _ in range(10)]
    assert "not making progress" in notes[2][0]
    assert all(term is False for _, term in notes), "successful repeats never terminate"


def test_detector_failing_tail_resets_on_a_success():
    d = StuckDetector(remind_at=100, stop_at=3)
    d.observe("t", "a", True)
    d.observe("t", "a", True)
    d.observe("t", "a", False)  # success breaks the failing tail
    assert d.observe("t", "a", True) == (None, False)


def test_detector_env_and_reset():
    d = StuckDetector.from_env()
    assert (d.remind_at, d.stop_at) == (5, 8)
    d.observe("t", "a", True)
    d.reset()
    assert d.count == 0 and d.key is None


# --- inside the loop ---------------------------------------------------------------------------


def test_identical_failing_streak_ends_the_turn_before_the_step_cap(monkeypatch):
    monkeypatch.setenv("AGNOSTIC_STUCK_REMIND_AT", "5")
    monkeypatch.setenv("AGNOSTIC_STUCK_STOP_AT", "8")
    registry = FakeRegistry(is_error=True)
    loop = _bare_loop(FakeLLMClient([_same_call() for _ in range(30)]), registry)
    result = loop.run_turn("go", max_steps=30)
    assert "[stuck]" in result and "failed every time" in result
    assert len(registry.calls) == 8, "terminated at the 8th identical failure, not the 30-step cap"
    _no_orphans(loop.history)
    assert loop.history[-1]["role"] == "assistant" and "[stuck]" in loop.history[-1]["content"]
    reminders = [
        m
        for m in loop.history
        if m["role"] == "tool" and "keeps failing the same way" in m["content"]
    ]
    assert len(reminders) == 1, "one reminder per streak, on the 5th call"


def test_identical_successful_streak_reminds_but_never_terminates(monkeypatch):
    monkeypatch.setenv("AGNOSTIC_STUCK_REMIND_AT", "5")
    monkeypatch.setenv("AGNOSTIC_STUCK_STOP_AT", "8")
    registry = FakeRegistry()
    loop = _bare_loop(FakeLLMClient([_same_call() for _ in range(12)]), registry)
    result = loop.run_turn("go", max_steps=12)
    assert "maximum tool call limit" in result, (
        "successful repeats run to the cap (polling is legitimate)"
    )
    assert len(registry.calls) == 12
    reminders = [
        m for m in loop.history if m["role"] == "tool" and "not making progress" in m["content"]
    ]
    assert len(reminders) == 1 and "keeps failing" not in reminders[0]["content"]


def test_a_different_call_breaks_the_streak(monkeypatch):
    monkeypatch.setenv("AGNOSTIC_STUCK_STOP_AT", "3")
    registry = FakeRegistry(is_error=True)
    responses = [_same_call('{"cmd": "a"}' if i % 2 else '{"cmd": "b"}') for i in range(9)]
    loop = _bare_loop(FakeLLMClient(responses), registry)
    result = loop.run_turn("go", max_steps=9)
    assert "[stuck]" not in result
    assert len(registry.calls) == 9


def test_stuck_detector_is_disabled_by_zero(monkeypatch):
    monkeypatch.setenv("AGNOSTIC_STUCK_REMIND_AT", "0")
    monkeypatch.setenv("AGNOSTIC_STUCK_STOP_AT", "0")
    registry = FakeRegistry(is_error=True)
    loop = _bare_loop(FakeLLMClient([_same_call() for _ in range(10)]), registry)
    loop.run_turn("go", max_steps=10)
    assert len(registry.calls) == 10
    assert not any("system-reminder" in m.get("content", "") for m in loop.history)


def test_a_new_user_turn_resets_the_streak(monkeypatch):
    monkeypatch.setenv("AGNOSTIC_STUCK_STOP_AT", "4")
    registry = FakeRegistry(is_error=True)
    script = [_same_call() for _ in range(3)] + [_response(content="done")]
    script += [_same_call() for _ in range(3)] + [_response(content="done")]
    loop = _bare_loop(FakeLLMClient(script), registry)
    assert "[stuck]" not in loop.run_turn("one", max_steps=10)
    assert "[stuck]" not in loop.run_turn("two", max_steps=10)
    assert len(registry.calls) == 6


def test_parallel_batch_reports_a_stuck_streak_too(monkeypatch):
    """Read-only calls run in a parallel batch; the detector still sees each one."""
    monkeypatch.setenv("AGNOSTIC_STUCK_REMIND_AT", "2")
    monkeypatch.setenv("AGNOSTIC_STUCK_STOP_AT", "4")
    registry = FakeRegistry(is_error=True)
    batch = _response(
        tool_calls=[
            _tool_call("a", "read_file", '{"p": "x"}'),
            _tool_call("b", "read_file", '{"p": "x"}'),
        ]
    )
    loop = _bare_loop(FakeLLMClient([batch, batch, batch]), registry)
    result = loop.run_turn("go", max_steps=10)
    assert "[stuck]" in result
    assert len(registry.calls) == 4
    _no_orphans(loop.history)
