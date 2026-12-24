"""Handing over an entry one part at a time.

Tuckbox does not watch the keyboard, and clipboard managers make paste
detection unreliable, so the next part is given when you ask for it.
Searching for something else cancels the queue.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

# Forget a queue after this long, so a pending password does not linger.
STALE_SECONDS = 180


# How content is split: "line" suits a username and password, "sentence" suits
# a paragraph with no line breaks.
SPLIT_MODES = ("line", "paragraph", "sentence")
DEFAULT_SPLIT = "line"

_SENTENCE_END = re.compile(r"(?<=[.!?…])[\s]+(?=[^\s])")


def split_parts(body: str, mode: str = DEFAULT_SPLIT) -> list[str]:
    """Divide content into the pieces handed over one at a time.

    Blank lines separate visually but are not content themselves, so
    they are dropped, and trailing spaces go with them: invisible in the
    editor, and unwelcome pasted into a password field.
    """
    text = body or ""
    if mode == "paragraph":
        chunks = re.split(r"\n\s*\n", text)
    elif mode == "sentence":
        chunks = []
        for line in text.splitlines():
            chunks.extend(_SENTENCE_END.split(line))
    else:
        chunks = text.splitlines()

    return [" ".join(chunk.split()) if mode != "line" else chunk.strip()
            for chunk in chunks if chunk.strip()]


@dataclass
class Pending:
    """What is left of an entry being handed over a part at a time."""

    entry_id: int
    key: str
    parts: list[str]
    index: int = 0
    started: float = field(default_factory=time.time)

    @property
    def done(self) -> bool:
        return self.index >= len(self.parts)

    @property
    def remaining(self) -> int:
        return max(0, len(self.parts) - self.index)

    @property
    def position(self) -> str:
        """Which part was just handed over: "1 of 3" for the first.

        take() has already moved index past it, so index is the count
        handed over so far, which is the number of the last one.
        """
        return f"{self.index} of {len(self.parts)}"

    @property
    def next_position(self) -> str:
        """Which part comes next, for the waiting row in the picker."""
        return f"{min(self.index + 1, len(self.parts))} of {len(self.parts)}"

    def stale(self, now: float | None = None) -> bool:
        return (now or time.time()) - self.started > STALE_SECONDS

    def take(self) -> str | None:
        """Hand over the next part and move on. None when there is none."""
        if self.done:
            return None
        part = self.parts[self.index]
        self.index += 1
        return part


class Queue:
    """Holds at most one queue, so it is always clear which entry is next."""

    def __init__(self) -> None:
        self._pending: Pending | None = None

    def start(self, entry_id: int, key: str, body: str,
              mode: str = DEFAULT_SPLIT) -> tuple[str, Pending] | None:
        """Start handing out an entry. Returns the first part and the state, or
        None if there are fewer than two parts.
        """
        parts = split_parts(body, mode)
        if len(parts) < 2:
            return None
        pending = Pending(entry_id=entry_id, key=key, parts=parts)
        first = pending.take()
        self._pending = pending
        return (first or "", pending)

    def peek(self, now: float | None = None) -> Pending | None:
        """The live queue, forgetting it if it has gone stale or finished."""
        pending = self._pending
        if pending is None:
            return None
        if pending.done or pending.stale(now):
            self._pending = None
            return None
        return pending

    def take_next(self) -> tuple[str, Pending] | None:
        pending = self.peek()
        if pending is None:
            return None
        part = pending.take()
        if part is None:
            self._pending = None
            return None
        return (part, pending)

    def clear(self) -> None:
        self._pending = None
