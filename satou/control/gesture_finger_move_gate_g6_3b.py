"""C16 G6.3B: pure, bounded, MOVE-ONLY policy for a future camera cursor.

No camera, win32, filesystem, shell, network, mouse-button or keyboard
injection APIs. The backend is injected and only exposes position(), move(),
f12_pressed(), buttons_pressed(). The policy cannot click or press buttons.
A G6.2 PixelPreview alone is NEVER authorization to move the OS cursor:
the caller still needs separate exact camera+movement consent.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

from satou.control.exclusive_modes_c16 import (
    ControlLease, ControlMode, ExclusiveControl,
)
from satou.control.gesture_pointer_mapping_g6_2 import PixelPreview, ScreenRect

MAX_MOVE_STEP = 12            # max delta per frame on each axis
MAX_DISTANCE_FROM_START = 120 # total permitted radius (axis aligned)
MAX_MOVES = 45
MAX_FRAMES = 400
MAX_SESSION_MS = 12000
MAX_FRAME_GAP_MS = 700
# Durations are monotonic VIDEO timestamps, not frame counts. A 4-frame
# cutoff can close a freshly opened webcam before it has seen any hand.
STARTUP_HAND_GRACE_MS = 3500
REACQUIRE_HAND_GRACE_MS = 1200
TAKEOVER_TOLERANCE = 6
MIN_PREVIEW_DELTA = 3


@dataclass(frozen=True)
class MovementSafetyLimits:
    """One-session hard safety envelope. Only trusted local code can select it.

    Legacy defaults remain identical. Extended profile is separately
    consented and still has a ten-minute failsafe; it is not unbounded.
    """
    max_moves: int = MAX_MOVES
    max_frames: int = MAX_FRAMES
    max_session_ms: int = MAX_SESSION_MS
    max_distance_from_start: int = MAX_DISTANCE_FROM_START
    pause_on_hand_loss: bool = False

    def __post_init__(self) -> None:
        if (type(self.pause_on_hand_loss) is not bool
            or any(type(v) is not int for v in (
                self.max_moves, self.max_frames,
                self.max_session_ms, self.max_distance_from_start))
            or not (1 <= self.max_moves <= 60000)
            or not (1 <= self.max_frames <= 120000)
            or not (1 <= self.max_session_ms <= 600000)
            or not (1 <= self.max_distance_from_start <= 450)):
            raise ValueError("invalid_trusted_movement_limits")


# G11 opt-in: F12 is the PRIMARY stop, but a hard 10min guard remains
# if F12/ESC/Q or manual mouse takeover are unavailable. This does NOT
# expand the per-frame 12px limit and never enables clicks/drag/scroll.
EXTENDED_F12_LIMITS = MovementSafetyLimits(
    max_moves=60000,
    max_frames=120000,
    max_session_ms=600000,
    max_distance_from_start=450,
    pause_on_hand_loss=True,
)


@dataclass(frozen=True)
class FingerMoveResult:
    status: str
    reason: str
    moves: int = 0


def _require_gesture(owner: ExclusiveControl, lease: ControlLease) -> None:
    if not (isinstance(owner, ExclusiveControl)
            and isinstance(lease, ControlLease)
            and owner.mode is ControlMode.GESTURE
            and lease.mode is ControlMode.GESTURE
            and owner.allows(lease)):
        raise PermissionError("Active GESTURE lease required")


class FingerMoveGate:
    """Single-threaded per-session policy with no OS-specific imports."""

    def __init__(self, screen: ScreenRect, start: tuple[int, int],
                 *, limits: MovementSafetyLimits | None = None) -> None:
        if not isinstance(screen, ScreenRect):
            raise ValueError("Trusted screen required")
        if (type(start) is not tuple or len(start) != 2
                or any(type(n) is not int for n in start)):
            raise ValueError("Trusted initial point required")
        if not self._within(screen, start):
            raise ValueError("Initial cursor must be on virtual desktop")
        if limits is not None and not isinstance(limits, MovementSafetyLimits):
            raise ValueError("invalid_trusted_movement_limits")
        self.limits = MovementSafetyLimits() if limits is None else limits
        self.screen = screen
        self.start = start
        self.expected = start
        self.anchor: tuple[int, int] | None = None
        self.first_ts: int | None = None
        self.last_ts: int | None = None
        self.frames = 0
        self.moves = 0
        self.seen_hand = False
        self.loss_since_ts: int | None = None
        self.finished = False

    @staticmethod
    def _within(screen: ScreenRect, pos: tuple[int, int]) -> bool:
        return (screen.left <= pos[0] < screen.left + screen.width
                and screen.top <= pos[1] < screen.top + screen.height)

    def _stopped(self, reason: str) -> FingerMoveResult:
        self.finished = True
        self.anchor = None
        return FingerMoveResult("stopped", reason, self.moves)

    def stop(self) -> None:
        self.finished = True
        self.anchor = None

    @staticmethod
    def _safe_position(cursor) -> tuple[int, int] | None:
        xy = cursor.position()
        if (type(xy) is not tuple or len(xy) != 2
                or any(type(p) is not int for p in xy)):
            return None
        return xy

    def evaluate(self, event: PixelPreview, timestamp_ms: int, *,
                 cursor, owner: ExclusiveControl,
                 lease: ControlLease) -> FingerMoveResult:
        """At most ONE bounded movement. No retries or post-stop input."""
        try:
            _require_gesture(owner, lease)
        except PermissionError:
            self.stop()
            raise
        if self.finished:
            return FingerMoveResult("stopped", "session_finished", self.moves)
        if type(timestamp_ms) is not int or timestamp_ms < 0:
            return self._stopped("invalid_timestamp")
        if self.last_ts is not None and timestamp_ms <= self.last_ts:
            return self._stopped("nonmonotonic_timestamp")
        if self.first_ts is None:
            self.first_ts = timestamp_ms
        if timestamp_ms - self.first_ts >= self.limits.max_session_ms:
            return self._stopped("session_limit")
        if self.frames >= self.limits.max_frames:
            return self._stopped("frame_limit")
        if self.moves >= self.limits.max_moves:
            return self._stopped("move_limit")

        gap = (timestamp_ms - self.last_ts) if self.last_ts is not None else 0
        self.last_ts = timestamp_ms
        self.frames += 1
        try:
            if cursor.f12_pressed():
                return self._stopped("emergency_f12")
            if cursor.buttons_pressed():
                return self._stopped("mouse_button_held")
            actual = self._safe_position(cursor)
            if actual is None or not self._within(self.screen, actual):
                return self._stopped("cursor_unavailable")
            if math.hypot(actual[0] - self.expected[0],
                          actual[1] - self.expected[1]) > TAKEOVER_TOLERANCE:
                return self._stopped("manual_pointer_takeover")
        except (OSError, TypeError, ValueError, AttributeError):
            return self._stopped("cursor_unavailable")

        if gap > MAX_FRAME_GAP_MS:
            # Any long tracking gap invalidates the motion anchor; the next
            # good hand frame starts a fresh anchor with NO cursor jump.
            self.anchor = None
            self.loss_since_ts = None
            return FingerMoveResult("paused", "frame_gap", self.moves)

        if not isinstance(event, PixelPreview):
            return self._stopped("invalid_preview")
        if event.kind != "pointer_preview":
            self.anchor = None
            if event.kind == "paused" and event.reason == "tracking_lost":
                # STARTUP: no open hand has ever been seen; give MediaPipe
                # time to acquire one. RECOVERY: shorter, bounded grace.
                # During either state there is NEVER a cursor.move call.
                if not self.seen_hand:
                    if (timestamp_ms - self.first_ts >= STARTUP_HAND_GRACE_MS
                            and not self.limits.pause_on_hand_loss):
                        return self._stopped("hand_not_found")
                    return FingerMoveResult("paused", "waiting_for_hand", self.moves)
                if self.loss_since_ts is None:
                    self.loss_since_ts = timestamp_ms
                if (timestamp_ms - self.loss_since_ts >= REACQUIRE_HAND_GRACE_MS
                        and not self.limits.pause_on_hand_loss):
                    return self._stopped("tracking_lost")
                return FingerMoveResult("paused", "reacquiring_hand", self.moves)
            self.loss_since_ts = None
            if event.kind == "paused" and event.reason == "hand_unreliable":
                # MediaPipe returned one hand with 21 landmarks, but G6
                # rejected its palm geometry (e.g. too small). This is NOT
                # the same as no hand. Freeze cursor, discard old anchor,
                # and require a new, OPEN frame before resuming movement.
                # The selected safety cap still applies. F12/buttons
                # and manual takeover are checked earlier on EVERY frame.
                self.seen_hand = True
                return FingerMoveResult("paused", "hand_unreliable", self.moves)
            if event.kind == "paused" and event.reason == "gesture_not_open":
                # A valid non-open hand is still tracked; pinch stays inert.
                self.seen_hand = True
                return FingerMoveResult("paused", "hand_not_open", self.moves)
            if event.kind in ("paused", "hold_preview", "pinch_candidate"):
                return FingerMoveResult("paused", "hand_not_open", self.moves)
            return self._stopped("invalid_preview")
        if (event.reason != "mapped" or type(event.x) is not int
                or type(event.y) is not int
                or not self._within(self.screen, (event.x, event.y))):
            return self._stopped("invalid_preview")

        self.seen_hand = True
        self.loss_since_ts = None
        point = (event.x, event.y)
        if self.anchor is None:
            self.anchor = point
            return FingerMoveResult("armed", "first_open_frame", self.moves)
        dx = point[0] - self.anchor[0]
        dy = point[1] - self.anchor[1]
        self.anchor = point
        if abs(dx) < MIN_PREVIEW_DELTA and abs(dy) < MIN_PREVIEW_DELTA:
            return FingerMoveResult("paused", "deadzone", self.moves)

        dx = max(-MAX_MOVE_STEP, min(MAX_MOVE_STEP, dx))
        dy = max(-MAX_MOVE_STEP, min(MAX_MOVE_STEP, dy))
        radius = self.limits.max_distance_from_start
        xmin = max(self.screen.left, self.start[0] - radius)
        xmax = min(self.screen.left + self.screen.width - 1,
                   self.start[0] + radius)
        ymin = max(self.screen.top, self.start[1] - radius)
        ymax = min(self.screen.top + self.screen.height - 1,
                   self.start[1] + radius)
        target = (max(xmin, min(xmax, self.expected[0] + dx)),
                  max(ymin, min(ymax, self.expected[1] + dy)))
        if target == self.expected:
            return FingerMoveResult("paused", "motion_limit", self.moves)

        # Recheck manual/F12 takeover IMMEDIATELY before the actual SetCursorPos.
        try:
            if cursor.f12_pressed():
                return self._stopped("emergency_f12")
            if cursor.buttons_pressed():
                return self._stopped("mouse_button_held")
            actual = self._safe_position(cursor)
            if actual is None or math.hypot(actual[0] - self.expected[0],
                                            actual[1] - self.expected[1]) > TAKEOVER_TOLERANCE:
                return self._stopped("manual_pointer_takeover")
            if not cursor.move(*target):
                return self._stopped("cursor_move_failed")
            self.moves += 1  # Count attempted/delivered moves; never auto-retry.
            self.expected = target
            observed = self._safe_position(cursor)
            if observed is None or math.hypot(observed[0] - target[0],
                                             observed[1] - target[1]) > TAKEOVER_TOLERANCE:
                return self._stopped("cursor_postcheck_failed")
        except (OSError, TypeError, ValueError, AttributeError):
            return self._stopped("cursor_backend_unavailable")
        return FingerMoveResult("moved", "bounded_motion", self.moves)
