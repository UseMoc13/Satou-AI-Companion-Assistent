"""E5g-a: quiet foreground voice status gate; NO autonomous behavior.

Only produces at most one bounded terminal status during a user-requested
voice response. No transcript, prompt, model call, TTS, extra timer,
new worker, network, camera, file, random event, or persistent state.

The existing VoiceEngine main-thread event loop calls maybe_status()
when it would otherwise wait for keyboard events.
"""
from __future__ import annotations

import math

from satou.core.nro_policy import NROPolicy


class VoiceProgressError(ValueError):
    """Invalid E5g-a mode/clock; never enable unexpected voice effects."""


class VoiceProgressGate:
    def __init__(self, *, enabled: bool = False, threshold_ms: int = 3000):
        if type(enabled) is not bool:
            raise VoiceProgressError("Visual voice progress perlu boolean eksplisit.")
        if (type(threshold_ms) is not int
                or not 2000 <= threshold_ms <= 8000):
            raise VoiceProgressError("Ambang voice progress harus 2000-8000 ms.")
        self.enabled = enabled
        self.threshold_ms = threshold_ms
        self._turn = None
        self._started: float | None = None
        self._first_token = False
        self._shown = False

    @classmethod
    def from_settings(cls, settings: object) -> "VoiceProgressGate":
        opted_in = getattr(settings, "nro_live_visual_enabled", False)
        if type(opted_in) is not bool:
            raise VoiceProgressError("SATOU_NRO_LIVE_VISUAL_ENABLED harus boolean.")
        if not opted_in:
            return cls()
        # The NRO *policy* is still dry/read-only. E5g adds a separate,
        # explicit, terminal-only visual status gate.
        policy = NROPolicy.from_settings(settings)
        return cls(
            enabled=policy.config.latency_mode != "off",
            threshold_ms=policy.config.feedback_after_ms,
        )

    def begin(self, turn: object, *, now: float) -> None:
        """Start only AFTER user transcription and confirmation."""
        self.clear()
        if not self.enabled:
            return
        if turn is None or type(now) not in (int, float) or not math.isfinite(now) or now < 0:
            raise VoiceProgressError("Penanda giliran/waktu tidak valid.")
        self._turn = turn
        self._started = float(now)

    def first_token(self, turn: object) -> None:
        if turn is self._turn and self._started is not None:
            self._first_token = True

    def finish(self, turn: object) -> None:
        if turn is self._turn and self._started is not None:
            self.clear()

    def clear(self) -> None:
        self._turn = None
        self._started = None
        self._first_token = False
        self._shown = False

    def maybe_status(self, *, now: float, turn: object,
                     processing: bool, cancelled: bool) -> str | None:
        """One visual status max; no sound, context, secret, or model text."""
        if (not self.enabled or self._turn is None or
                turn is not self._turn or not processing or cancelled or self._shown):
            return None
        if type(now) not in (float, int) or not math.isfinite(now) or now < self._started:
            return None
        if (now - self._started) * 1000 < self.threshold_ms:
            return None
        self._shown = True
        if self._first_token:
            return "[Satou] Menyiapkan audio jawaban..."
        return "[Satou] Menyusun jawaban..."

