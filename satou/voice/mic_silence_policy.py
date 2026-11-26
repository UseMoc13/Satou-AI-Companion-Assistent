"""Local, deterministic voice-activity timeout for GUI-initiated Mic captures.

This policy never opens the microphone, decides model/tool permissions, or
transmits audio. The existing VoiceEngine recorder remains authoritative.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isqrt


SPEECH_RMS_THRESHOLD = 460  # 16-bit PCM amplitude; below is treated as quiet
MIN_SPEECH_SECONDS = 0.18    # reject a single mouse/desk click
SILENCE_STOP_SECONDS = 3.0   # after actual voiced input
NO_SPEECH_TIMEOUT_SECONDS = 8.0  # never record forever in a quiet room


def sampled_pcm_rms(pcm: bytes) -> int:
    """Quick PCM16 mono energy, sampled every fourth frame (no STT dependency)."""
    if not pcm or len(pcm) & 1:
        return 0
    samples = memoryview(pcm).cast("h")[::4]
    count = len(samples)
    if not count:
        return 0
    return isqrt(sum(int(v) * int(v) for v in samples) // count)


@dataclass
class MicSilencePolicy:
    started_at: float
    heard_speech: bool = False
    loud_since: float | None = None
    last_voiced_at: float | None = None
    timed_out: bool = False

    def observe(self, now: float, rms: int) -> str | None:
        """Return 'submit' or 'discard' once; otherwise None.

        Uses monotonic timestamps and is called only in the PortAudio callback.
        It never performs blocking audio/device operations.
        """
        if self.timed_out:
            return None
        loud = rms >= SPEECH_RMS_THRESHOLD
        if loud:
            if self.loud_since is None:
                self.loud_since = now
            if now - self.loud_since >= MIN_SPEECH_SECONDS:
                self.heard_speech = True
                self.last_voiced_at = now
        else:
            self.loud_since = None

        if self.heard_speech:
            if (self.last_voiced_at is not None and
                    now - self.last_voiced_at >= SILENCE_STOP_SECONDS):
                self.timed_out = True
                return "submit"
        elif now - self.started_at >= NO_SPEECH_TIMEOUT_SECONDS:
            self.timed_out = True
            return "discard"
        return None
