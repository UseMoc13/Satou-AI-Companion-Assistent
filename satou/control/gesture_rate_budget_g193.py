"""G19.3c: bounded recoverable input-action rate budget.

Pure and offline: NO camera, mouse, keyboard, cloud, files, clock imports.
Uses the caller's monotonic millisecond timestamps. Counts only completed
synthetic input actions. Never clears telemetry or bypasses F12/consent.
"""
from __future__ import annotations

from collections import deque


class SlidingActionBudget:
    """A fixed max number of actions within a rolling interval.

    Keeping at most `limit` timestamps makes bookkeeping bounded even
    during long sessions. Enforcing non-decreasing timestamps avoids
    accidental refill on malformed/rewound clocks.
    """

    def __init__(self, *, limit: int, window_ms: int) -> None:
        if (type(limit) is not int or not 1 <= limit <= 1000 or
                type(window_ms) is not int or not 1000 <= window_ms <= 600000):
            raise ValueError("invalid_action_budget")
        self.limit = limit
        self.window_ms = window_ms
        self._events: deque[int] = deque()
        self._last_ts: int | None = None

    def _expire(self, now_ms: int) -> bool:
        if (type(now_ms) is not int or now_ms < 0 or
                (self._last_ts is not None and now_ms < self._last_ts)):
            return False
        self._last_ts = now_ms
        cutoff = now_ms - self.window_ms
        while self._events and self._events[0] <= cutoff:
            self._events.popleft()
        return True

    def available(self, now_ms: int) -> bool:
        return self._expire(now_ms) and len(self._events) < self.limit

    def record(self, now_ms: int) -> bool:
        if not self.available(now_ms):
            return False
        self._events.append(now_ms)
        return True

    def retry_after_ms(self, now_ms: int) -> int:
        if not self._expire(now_ms):
            return self.window_ms
        if len(self._events) < self.limit:
            return 0
        return max(0, self._events[0] + self.window_ms - now_ms)

    @property
    def in_window(self) -> int:
        return len(self._events)
