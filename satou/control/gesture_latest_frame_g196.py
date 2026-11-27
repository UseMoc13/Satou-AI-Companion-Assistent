"""C16-G19.6: bounded fresh-frame acquisition for consented local gesture sessions.

The camera-reading thread owns ONLY VideoCapture.read(). It never interprets
frames, calls MediaPipe, sends OS input, reads a screen, or talks to an LLM.
At most ONE pending frame exists; if vision is slower than capture, old
frames are replaced instead of accumulating a queue. No camera is opened
here: the parent runtime passes a separately authorized, already-open cap.
"""
from __future__ import annotations

from dataclasses import dataclass
import threading
import time


# A stall terminates the input-authorized session; it never reuses a stale
# hand pose to move a cursor or continue synthetic button holds.
FRAME_STALL_SECONDS = 0.75
# A freshly opened Windows camera may need its first exposure/auto-focus.
# After the first successful frame, the stricter 750ms watchdog applies.
FRAME_STARTUP_SECONDS = 2.0
FRAME_STALE_SECONDS = 0.25
CAMERA_JOIN_SECONDS = 0.4
MAX_FAILED_READS = 3


@dataclass(frozen=True)
class FreshFrame:
    image: object
    captured_at: float
    read_ms: float


class LatestFrameCapture:
    """Single-slot producer; only the main thread may consume frames."""

    def __init__(self, capture, *, clock=time.monotonic):
        if not callable(getattr(capture, "read", None)) or not callable(clock):
            raise ValueError("invalid_capture_source")
        self._capture = capture
        self._clock = clock
        self._condition = threading.Condition()
        self._stop = threading.Event()
        self._thread = None
        self._pending: FreshFrame | None = None
        self._failed = False
        self._dropped = 0
        self._reads = 0

    def start(self) -> None:
        if self._thread is not None or self._stop.is_set():
            raise RuntimeError("capture_already_started")
        worker = threading.Thread(
            target=self._reader, daemon=True, name="capri-gesture-camera-read")
        worker.start()
        self._thread = worker

    def _reader(self) -> None:
        failures = 0
        while not self._stop.is_set():
            started = self._clock()
            try:
                ok, image = self._capture.read()
            except Exception:
                ok, image = False, None
            ended = self._clock()
            # No content is retained when a read fails or shutdown begins.
            if self._stop.is_set():
                break
            if not ok or image is None:
                failures += 1
                if failures >= MAX_FAILED_READS:
                    with self._condition:
                        self._failed = True
                        self._condition.notify_all()
                    break
            else:
                failures = 0
                sample = FreshFrame(image, ended, max(
                    0.0, min(60000.0, (ended - started) * 1000.0)))
                with self._condition:
                    if self._pending is not None:
                        self._dropped += 1
                    self._pending = sample
                    self._reads += 1
                    self._condition.notify_all()
            # Some virtual cameras return immediately. Never busy-spin:
            # max 125 capture attempts/s, normally physical FPS is lower.
            elapsed = max(0.0, ended - started)
            if elapsed < 0.008:
                self._stop.wait(0.008 - elapsed)
        with self._condition:
            self._condition.notify_all()

    def take(self, timeout_s: float = 0.02) -> FreshFrame | None:
        if not (type(timeout_s) in (int, float) and
                0 <= timeout_s <= 0.1):
            raise ValueError("invalid_frame_wait")
        with self._condition:
            if (self._pending is None and not self._failed
                    and not self._stop.is_set()):
                self._condition.wait(timeout_s)
            frame = self._pending
            self._pending = None
            return frame

    @property
    def failed(self) -> bool:
        with self._condition:
            return self._failed

    @property
    def dropped(self) -> int:
        with self._condition:
            return self._dropped

    @property
    def pending_count(self) -> int:
        with self._condition:
            return int(self._pending is not None)

    @property
    def reads(self) -> int:
        with self._condition:
            return self._reads

    def stop(self, timeout_s: float = CAMERA_JOIN_SECONDS) -> bool:
        """Signal stop; report if the native read cannot finish promptly.

        Release of VideoCapture remains owned by the main runtime, only
        AFTER this worker has joined. On native blocking timeout, return
        False so the caller can fail closed without racing cap.release()
        against a still-running read().
        """
        if not (type(timeout_s) in (int, float) and
                0 <= timeout_s <= 2.0):
            raise ValueError("invalid_stop_wait")
        self._stop.set()
        with self._condition:
            self._pending = None
            self._condition.notify_all()
        worker = self._thread
        if worker is not None:
            worker.join(timeout_s)
            return not worker.is_alive()
        return True
