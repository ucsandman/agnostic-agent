"""
tests/test_context_staging.py — staged compaction: elide old tool outputs before distilling.
arXiv:2609.20804 Algorithm 1 (T4) minus the recall store: cheap rule-based elision at the soft
threshold, the lossier distillation only if the history is still near the hard threshold.
"""

from agent.governance.context import ContextManager


def _tool_heavy_history(n_pairs=6, body=2000):
    hist = [{"role": "system", "content": "Harness Prompt"}, {"role": "user", "content": "go"}]
    for i in range(n_pairs):
        hist.append(
            {
                "role": "assistant",
                "content": f"reasoning {i}",
                "tool_calls": [
                    {
                        "id": f"c{i}",
                        "type": "function",
                        "function": {"name": "read_file", "arguments": "{}"},
                    }
                ],
            }
        )
        hist.append(
            {"role": "tool", "tool_call_id": f"c{i}", "content": ("x" * 79 + "\n") * (body // 80)}
        )
    return hist


def test_elision_stubs_old_tool_outputs_and_keeps_reasoning_verbatim():
    hist = _tool_heavy_history()
    # ~3.2k estimated tokens: pick a window that puts the history between 60% and 75%
    cm = ContextManager(max_context_tokens=5_000, compaction_threshold=0.75, elision_threshold=0.6)
    st = cm.get_status(hist)
    assert st["elide"] and not st["near_limit"], f"fixture sits between the two thresholds: {st}"
    out, ok, msg = cm.compact_messages(hist)
    assert ok and "Elided" in msg
    assert len(out) == len(hist), "elision changes bodies, never the message count"
    assert [m.get("content") for m in out if m["role"] == "assistant"] == [
        m.get("content") for m in hist if m["role"] == "assistant"
    ], "assistant reasoning is verbatim"
    old_tools = [m for m in out[1:-3] if m["role"] == "tool"]
    assert old_tools and all(m["content"].startswith("[tool output elided:") for m in old_tools)
    assert "Re-read the file or re-run the command" in old_tools[0]["content"]
    assert out[-1]["content"] == hist[-1]["content"], "the recent window is untouched"
    assert hist[2 + 1]["content"].startswith("xxx"), "the caller's list was not mutated"
    assert cm.estimate_tokens(out) < cm.estimate_tokens(hist)
    # idempotent: a second pass finds nothing left to elide and does not distil
    again, ok2, _ = cm.compact_messages(out)
    assert not ok2 and again is out


def test_elision_never_touches_short_outputs_or_the_recent_window():
    cm = ContextManager(max_context_tokens=10_000, elision_threshold=0.0)
    hist = _tool_heavy_history(n_pairs=3, body=100)
    out, n = cm.elide_tool_outputs(hist)
    assert n == 0 and out is hist


def test_distillation_still_runs_when_elision_is_not_enough():
    hist = _tool_heavy_history(n_pairs=8)
    cm = ContextManager(max_context_tokens=100, compaction_threshold=0.75, elision_threshold=0.6)
    elided, _ = cm.elide_tool_outputs(hist)
    assert cm.get_status(elided)["near_limit"], (
        "fixture: still over the hard threshold after elision"
    )
    out, ok, msg = cm.compact_messages(hist)
    assert ok and "Compacted" in msg and "elided first" in msg
    assert out[0]["role"] == "system" and "Session Distillation" in out[0]["content"]
    assert len(out) < len(hist)


def test_below_the_elision_threshold_nothing_happens():
    cm = ContextManager(max_context_tokens=10_000_000)
    hist = _tool_heavy_history()
    out, ok, _ = cm.compact_messages(hist)
    assert not ok and out is hist


def test_force_still_distils_a_short_clean_history():
    """The pre-existing /compact contract: force runs the full pass."""
    cm = ContextManager(max_context_tokens=10_000_000)
    hist = _tool_heavy_history(n_pairs=4, body=100)
    out, ok, msg = cm.compact_messages(hist, force=True)
    assert ok and "Compacted" in msg and "Session Distillation" in out[0]["content"]
