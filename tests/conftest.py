"""Shared pytest setup.

Python 3.9's ``asyncio.Lock()`` grabs ``get_event_loop()`` at construction time, and
every Textual widget builds one in ``Widget.__init__``. ``asyncio.run()`` clears the
thread's loop when it finishes, so any test that constructs a widget outside a running
app (``PromptArea()``, ``MemoryPickerScreen(...)``) blew up with "There is no current
event loop" as soon as a pilot test had run before it. Hand every test a current loop.
No-op on 3.10+, where ``Lock()`` no longer touches the policy.

Also isolates the environment variables and the home-directory file that decide which
system prompt and which safety policy a session loads.
"""

import asyncio

import pytest

import agent.loop


@pytest.fixture(autouse=True)
def _isolated_agnostic_env(monkeypatch, tmp_path_factory):
    """Never let the developer's own configuration decide a test outcome.

    The prompt and policy lookups read the real environment and the real home
    directory, so a machine with AGNOSTIC_HARNESS_ROOT exported or a
    ~/.agnostic/system_prompt.md on disk would silently change what the suite asserts.
    """
    for var in ("AGNOSTIC_SYSTEM_PROMPT", "AGNOSTIC_HARNESS_ROOT", "AGNOSTIC_GUARDS_JSON"):
        monkeypatch.delenv(var, raising=False)
    empty_home = tmp_path_factory.mktemp("agnostic-home")
    monkeypatch.setattr(agent.loop, "USER_PROMPT_FILE", empty_home / "system_prompt.md")


@pytest.fixture(autouse=True)
def _current_event_loop():
    try:
        asyncio.get_event_loop_policy().get_event_loop()
        opened = None
    except RuntimeError:
        opened = asyncio.new_event_loop()
        asyncio.set_event_loop(opened)
    try:
        yield
    finally:
        if opened is not None:
            asyncio.set_event_loop(None)
            opened.close()
