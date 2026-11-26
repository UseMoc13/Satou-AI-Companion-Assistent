"""C16-G6: pure local hand-landmark -> PREVIEW intent classifier.

No camera, mouse, keyboard, OpenCV/MediaPipe import, files, network or model.
Input coordinates are synthetic or supplied later by a separately authorized
camera adapter. This module NEVER injects desktop input.

To avoid accidental clicks: require one hand, 21 valid landmarks, observed
release/open state before arming, sustained pinch hold, cooldown, re-arm after
release, monotonic frame timestamps, and an active GESTURE-only lease.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

from satou.control.exclusive_modes_c16 import (
    ControlLease, ControlMode, ExclusiveControl,
)


@dataclass(frozen=True)
class NormalizedPoint:
    x: float
    y: float


@dataclass(frozen=True)
class GestureConfig:
    pinch_close_ratio: float = 0.30
    pinch_release_ratio: float = 0.48
    min_palm_span: float = 0.07
    hold_ms: int = 240
    cooldown_ms: int = 650
    max_frame_gap_ms: int = 600
    smoothing_alpha: float = 0.35
    deadzone: float = 0.012

    def __post_init__(self) -> None:
        floats = (self.pinch_close_ratio, self.pinch_release_ratio,
                  self.min_palm_span, self.smoothing_alpha, self.deadzone)
        if not all(type(v) in (float, int) and math.isfinite(v) for v in floats):
            raise ValueError("Finite numeric config required")
        if not (0 < self.pinch_close_ratio < self.pinch_release_ratio <= 2):
            raise ValueError("Close/release hysteresis must be ordered")
        if not 0 < self.min_palm_span <= 1:
            raise ValueError("Invalid palm span")
        if not 0 < self.smoothing_alpha <= 1:
            raise ValueError("Invalid smoothing")
        if not 0 <= self.deadzone <= 0.15:
            raise ValueError("Invalid deadzone")
        if not all(type(v) is int and v > 0 for v in (
                self.hold_ms, self.cooldown_ms, self.max_frame_gap_ms)):
            raise ValueError("Positive integer durations required")


@dataclass(frozen=True)
class GesturePreview:
    kind: str
    reason: str = "ok"
    x: float | None = None
    y: float | None = None

    # Preview only. No physical pointer/keyboard authority or input ticket.


class GestureIntentPreview:
    """One serialized engine. Call only under an active GESTURE control lease."""

    def __init__(self, config: GestureConfig | None = None) -> None:
        self.config = config if config is not None else GestureConfig()
        if not isinstance(self.config, GestureConfig):
            raise TypeError("Trusted configuration required")
        self.reset()

    def reset(self) -> None:
        """Release *logical* gesture state; no physical input has ever occurred."""
        self._last_timestamp: int | None = None
        self._last_xy: tuple[float, float] | None = None
        self._pinch_since: int | None = None
        self._last_click: int | None = None
        self._armed = False

    @staticmethod
    def _check_authority(control: ExclusiveControl, lease: ControlLease) -> None:
        if (not isinstance(control, ExclusiveControl)
                or control.mode is not ControlMode.GESTURE
                or not isinstance(lease, ControlLease)
                or lease.mode is not ControlMode.GESTURE
                or not control.allows(lease)):
            raise PermissionError("Valid GESTURE-only lease required")

    @staticmethod
    def _validate_hand(hand: Sequence[NormalizedPoint]) -> bool:
        if not isinstance(hand, (tuple, list)) or len(hand) != 21:
            return False
        for point in hand:
            if not isinstance(point, NormalizedPoint):
                return False
            for v in (point.x, point.y):
                if type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 1:
                    return False
        return True

    def _pointer(self, tip: NormalizedPoint) -> tuple[float, float]:
        """Small motion within deadzone holds previous preview pointer."""
        if self._last_xy is None:
            self._last_xy = (float(tip.x), float(tip.y))
        else:
            x0, y0 = self._last_xy
            if math.hypot(tip.x - x0, tip.y - y0) > self.config.deadzone:
                a = self.config.smoothing_alpha
                self._last_xy = (x0 + a * (tip.x - x0),
                                 y0 + a * (tip.y - y0))
        return self._last_xy

    def evaluate(self, hands: Sequence[Sequence[NormalizedPoint]],
                 timestamp_ms: int, *, control: ExclusiveControl,
                 lease: ControlLease) -> GesturePreview:
        """Return only a local preview. MUST NOT be interpreted as approval."""
        try:
            self._check_authority(control, lease)
        except PermissionError:
            self.reset()
            raise
        if type(timestamp_ms) is not int or timestamp_ms < 0:
            self.reset()
            return GesturePreview("blocked", "invalid_timestamp")
        if self._last_timestamp is not None:
            delta = timestamp_ms - self._last_timestamp
            if delta <= 0:
                self.reset()
                return GesturePreview("blocked", "nonmonotonic_timestamp")
            if delta > self.config.max_frame_gap_ms:
                self.reset()
                # Never keep an old pending pinch armed across lost frames.
                self._last_timestamp = timestamp_ms
                return GesturePreview("paused", "tracking_gap")
        self._last_timestamp = timestamp_ms
        if not isinstance(hands, (list, tuple)):
            self.reset()
            return GesturePreview("blocked", "invalid_hands")
        if len(hands) == 0:
            self.reset()
            return GesturePreview("paused", "no_hand")
        if len(hands) != 1:
            self.reset()
            return GesturePreview("paused", "ambiguous_hands")
        hand = hands[0]
        if not self._validate_hand(hand):
            self.reset()
            return GesturePreview("blocked", "invalid_landmarks")
        wrist, middle_mcp, thumb_tip, index_tip = (
            hand[0], hand[9], hand[4], hand[8])
        palm_span = math.hypot(wrist.x - middle_mcp.x,
                               wrist.y - middle_mcp.y)
        if palm_span < self.config.min_palm_span:
            self.reset()
            return GesturePreview("paused", "hand_too_small")
        xy = self._pointer(index_tip)
        pinch_ratio = (math.hypot(index_tip.x - thumb_tip.x,
                                  index_tip.y - thumb_tip.y) / palm_span)
        if pinch_ratio >= self.config.pinch_release_ratio:
            self._armed = True
            self._pinch_since = None
            return GesturePreview("move_preview", "open", *xy)
        if pinch_ratio <= self.config.pinch_close_ratio:
            if not self._armed:
                return GesturePreview("move_preview", "not_armed", *xy)
            if self._pinch_since is None:
                self._pinch_since = timestamp_ms
                return GesturePreview("hold_preview", "pinch_start", *xy)
            if timestamp_ms - self._pinch_since < self.config.hold_ms:
                return GesturePreview("hold_preview", "pinch_pending", *xy)
            if (self._last_click is not None and
                    timestamp_ms - self._last_click < self.config.cooldown_ms):
                return GesturePreview("hold_preview", "cooldown", *xy)
            self._last_click = timestamp_ms
            self._armed = False  # Must fully release before another click.
            self._pinch_since = None
            return GesturePreview("click_preview", "pinch_confirmed", *xy)
        # Middle hysteresis band is not a fresh release. Cancel a tentative
        # pinch but do not permit repeated clicks without full hand opening.
        self._pinch_since = None
        return GesturePreview("move_preview", "hysteresis", *xy)
