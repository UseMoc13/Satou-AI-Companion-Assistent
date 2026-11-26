"""C16-G6.2: PURE screen-space pointer preview mapper, no OS input.

Converts locally approved G6 gesture preview coordinates into bounded screen
pixel coordinates. No Windows API, camera, file, subprocess, network, cloud,
mouse event, click, keypress or model import. Pixel preview is NOT permission
to actuate the system pointer. Screen bounds are supplied by an authorized
future local runtime; tests use synthetic rectangles only.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

from satou.control.exclusive_modes_c16 import ControlMode, ControlLease, ExclusiveControl
from satou.control.gesture_intent_g6 import GesturePreview


@dataclass(frozen=True)
class ScreenRect:
    left: int
    top: int
    width: int
    height: int

    def __post_init__(self) -> None:
        values = (self.left, self.top, self.width, self.height)
        if not all(type(v) is int for v in values):
            raise ValueError("Screen rectangle requires integers")
        if not (160 <= self.width <= 32768 and 120 <= self.height <= 32768):
            raise ValueError("Screen dimensions out of bounds")
        if not (-100000 <= self.left <= 100000 and
                -100000 <= self.top <= 100000):
            raise ValueError("Screen origin out of bounds")
        if not (-100000 <= self.left + self.width - 1 <= 100000 and
                -100000 <= self.top + self.height - 1 <= 100000):
            raise ValueError("Screen extent out of bounds")


@dataclass(frozen=True)
class MappingConfig:
    # Center usable camera range for pointer control. Dead bands at edges are
    # normalized; clip rather than extrapolate beyond monitor rectangle.
    margin_x: float = 0.12
    margin_y: float = 0.12
    invert_x: bool = False
    invert_y: bool = False

    def __post_init__(self) -> None:
        if any(type(v) not in (int, float) or not math.isfinite(v)
               for v in (self.margin_x, self.margin_y)):
            raise ValueError("Finite margins required")
        if not (0 <= self.margin_x < 0.45 and 0 <= self.margin_y < 0.45):
            raise ValueError("Margins must leave a usable center area")
        if type(self.invert_x) is not bool or type(self.invert_y) is not bool:
            raise ValueError("Inversion flags must be trusted booleans")


@dataclass(frozen=True)
class PixelPreview:
    kind: str
    reason: str = "ok"
    x: int | None = None
    y: int | None = None

    # Never a ticket or executable command. A separate input backend and
    # explicit approval are required for any future OS mouse operation.


def _gesture_authorized(control: ExclusiveControl, lease: ControlLease) -> None:
    if not (isinstance(control, ExclusiveControl)
            and isinstance(lease, ControlLease)
            and control.mode is ControlMode.GESTURE
            and lease.mode is ControlMode.GESTURE
            and control.allows(lease)):
        raise PermissionError("GESTURE-only lease required")


def map_pointer_preview(
    gesture: GesturePreview, screen: ScreenRect, *,
    control: ExclusiveControl, lease: ControlLease,
    config: MappingConfig | None = None
) -> PixelPreview:
    """Translate normalized G6 preview into inert pixel-space event."""
    _gesture_authorized(control, lease)
    if not isinstance(screen, ScreenRect):
        return PixelPreview("blocked", "invalid_screen")
    if not isinstance(gesture, GesturePreview):
        return PixelPreview("blocked", "invalid_preview")
    if gesture.kind in ("paused", "blocked"):
        return PixelPreview("paused", "tracking_not_ready")
    if gesture.kind not in ("move_preview", "hold_preview", "click_preview"):
        return PixelPreview("blocked", "unsupported_preview")
    if type(gesture.x) not in (int, float) or type(gesture.y) not in (int, float):
        return PixelPreview("blocked", "invalid_coordinates")
    if (not math.isfinite(gesture.x) or not math.isfinite(gesture.y)
            or not 0 <= gesture.x <= 1 or not 0 <= gesture.y <= 1):
        return PixelPreview("blocked", "invalid_coordinates")

    layout = MappingConfig() if config is None else config
    if not isinstance(layout, MappingConfig):
        return PixelPreview("blocked", "invalid_config")

    def scaled(value: float, margin: float, invert: bool) -> float:
        fraction = min(1.0, max(0.0, (value - margin) / (1 - 2 * margin)))
        return 1.0 - fraction if invert else fraction

    dx = scaled(gesture.x, layout.margin_x, layout.invert_x)
    dy = scaled(gesture.y, layout.margin_y, layout.invert_y)
    px = screen.left + round(dx * (screen.width - 1))
    py = screen.top + round(dy * (screen.height - 1))
    # Rounding and clamping should never escape the permitted display area.
    px = min(screen.left + screen.width - 1, max(screen.left, px))
    py = min(screen.top + screen.height - 1, max(screen.top, py))
    output_kind = ("pinch_candidate" if gesture.kind == "click_preview"
                   else "hold_preview" if gesture.kind == "hold_preview"
                   else "pointer_preview")
    return PixelPreview(output_kind, "mapped", px, py)
