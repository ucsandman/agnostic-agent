"""
agent/governance/stuck.py — Identical-call streak detection.

A turn-based agent can spin: re-issuing the same tool call with the same arguments
until it exhausts its step budget, each round trip adding nothing. Weaker and local
models do this most, which is exactly where this agent runs. The rule is the one
arXiv:2609.20804 held fixed across every ablation (§2.4, §A.4): a streak is the run
of most recent calls sharing tool name and byte-identical arguments; at ``remind_at``
a one-time reminder is appended to the tool result (a different text when every
call in the streak failed); when an identical FAILING streak reaches ``stop_at`` the
turn ends rather than grinding to the step cap. Successful repeats never terminate:
polling and deliberate re-reads are legitimate, and the reminder is enough.

Pure: no I/O, no model calls. The loop owns the history edits.
"""

import os
from typing import Optional, Tuple


REMIND_AT_DEFAULT = 5
STOP_AT_DEFAULT = 8


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, "") or default)
    except ValueError:
        return default


class StuckDetector:
    def __init__(self, remind_at: int = REMIND_AT_DEFAULT, stop_at: int = STOP_AT_DEFAULT):
        self.remind_at = remind_at
        self.stop_at = stop_at
        self.reset()

    @classmethod
    def from_env(cls) -> "StuckDetector":
        """AGNOSTIC_STUCK_REMIND_AT / AGNOSTIC_STUCK_STOP_AT; 0 disables that action."""
        return cls(
            remind_at=_env_int("AGNOSTIC_STUCK_REMIND_AT", REMIND_AT_DEFAULT),
            stop_at=_env_int("AGNOSTIC_STUCK_STOP_AT", STOP_AT_DEFAULT),
        )

    def reset(self) -> None:
        """A new user turn changes the context, so repetition across it is not a loop."""
        self.key: Optional[str] = None
        self.count = 0
        self.fail_count = 0
        self.reminded = False

    def observe(self, name: str, arguments: str, is_error: bool) -> Tuple[Optional[str], bool]:
        """Record one executed call. Returns (note_to_append_or_None, terminate)."""
        key = f"{name}\x00{arguments or ''}"
        if key == self.key:
            self.count += 1
            self.fail_count = self.fail_count + 1 if is_error else 0
        else:
            self.key = key
            self.count = 1
            self.fail_count = 1 if is_error else 0
            self.reminded = False

        failing = self.fail_count == self.count  # every call in the streak failed
        if self.stop_at > 0 and failing and self.fail_count >= self.stop_at:
            return (
                f"[stuck] `{name}` has been called {self.count} times with the same arguments "
                f"and failed every time. Ending this turn instead of spending the remaining "
                f"step budget on the same call. Read the error, change the input or the "
                f"approach, then send another message.",
                True,
            )
        if self.remind_at > 0 and self.count >= self.remind_at and not self.reminded:
            self.reminded = True
            if failing:
                return (
                    f"\n\n<system-reminder>\nYou have called `{name}` with the SAME arguments "
                    f"{self.count} times and it keeps failing the same way. Repeating it will "
                    f"NOT work. STOP: read the actual error, then try a DIFFERENT command, "
                    f"inspect more context, or step back and reconsider your plan. Do NOT "
                    f"issue the same call again.\n</system-reminder>",
                    False,
                )
            return (
                f"\n\n<system-reminder>\nYou have called `{name}` with the SAME arguments "
                f"{self.count} times. You're not making progress: you already have this "
                f"result. Move on to the next concrete step instead of repeating it.\n"
                f"</system-reminder>",
                False,
            )
        return None, False
