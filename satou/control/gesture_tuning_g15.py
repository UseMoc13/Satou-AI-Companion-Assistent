"""C16-G15: validated local-only Capri UI gesture tuning (pure data).

No imports of OS input, camera, cloud, app state or user-private files.
Arguments from the Capri UI are never permission to start a gesture session.
"""
from __future__ import annotations

from dataclasses import dataclass

# Fixed local-only anchors (MediaPipe hand landmark indices).
CURSOR_LANDMARKS = (8, 6, 5, 9)
# G22.3: only known exact single-finger poses may be selected as an
# additional rearm. Open palm ALWAYS retains its protected release role.
NEUTRAL_REARM_POSES = (
    "cursor_move", "open_palm", "index_only", "thumb_only",
    "middle_only", "ring_only", "pinky_only",
)

SMOOTH_PRESETS = {
    "smooth": (0.23, 0.66),
    "balanced": (0.30, 0.82),
    "responsive": (0.43, 0.90),
}
CONSENT = "IZINKAN KONTROL GESTUR DESKTOP G15"
# G20 UI-authorized sessions use a separate versioned exact phrase.
CONSENT_G20 = "Mulai Gesture"


@dataclass(frozen=True)
class GestureTuning:
    speed: str = "balanced"
    sensitivity: int = 100
    smoothing: str = "balanced"
    scroll_sensitivity: int = 100
    scroll_units: int = 240
    thumb_deadzone_percent: int = 100
    left_enabled: bool = False
    right_enabled: bool = False
    scroll_enabled: bool = True
    thumb_deadzone_height_percent: int = 100
    # G19.4: 0 is explicit manual stop; safety failures still stop.
    session_minutes: int = 10
    preview_enabled: bool = True
    # G24.3: this is display only; model/camera input stays independent.
    preview_mode: str = "shown"
    preview_size: str = "medium"
    preview_position: str = "top_right"
    preview_topmost: bool = False
    # 8=index tip (default), 6=index PIP, 5=index MCP, 9=palm.
    cursor_landmark: int = 8
    # Historical direct CLI launches keep 30s; new Capri UI explicitly
    # sends a 10/15/30s choice and defaults to 10s for responsiveness.
    action_rate_window_seconds: int = 30
    # Explicit bounded presets; legacy CLI retains 12/4/100 counts.
    button_action_limit: int = 12
    drag_action_limit: int = 4
    scroll_action_limit: int = 100
    # "cursor_move" keeps the existing all-cursor-pose rearm contract.
    neutral_rearm_pose: str = "cursor_move"
    # G22.4: separately bounded Drag/Scroll rolling-window presets.
    # Earlier CLI builds keep historical 30s/60s exactly.
    drag_rate_window_seconds: int = 30
    scroll_rate_window_seconds: int = 60
    # G24.4 appended to preserve existing positional dataclass argument order.
    # Cosmetic only; NEVER camera/input/mic/tool permission.
    preview_theme: str = "night_city"

    def __post_init__(self):
        if (type(self.speed) is not str or
                self.speed not in ("balanced", "fast") or
                type(self.sensitivity) is not int or
                not (70 <= self.sensitivity <= 150) or
                type(self.smoothing) is not str or
                self.smoothing not in SMOOTH_PRESETS or
                type(self.scroll_sensitivity) is not int or
                not (70 <= self.scroll_sensitivity <= 150) or
                type(self.scroll_units) is not int or
                self.scroll_units not in (120, 240, 360) or
                type(self.thumb_deadzone_percent) is not int or
                not (10 <= self.thumb_deadzone_percent <= 200) or
                type(self.thumb_deadzone_height_percent) is not int or
                not (10 <= self.thumb_deadzone_height_percent <= 200) or
                type(self.session_minutes) is not int or
                self.session_minutes not in (0, 5, 10, 15, 30, 60) or
                type(self.preview_enabled) is not bool or
                type(self.preview_mode) is not str or
                self.preview_mode not in ("shown", "hidden", "off") or
                type(self.preview_size) is not str or
                self.preview_size not in ("tiny", "small", "medium", "large") or
                type(self.preview_position) is not str or
                self.preview_position not in (
                    "top_left", "top_right", "bottom_left", "bottom_right") or
                type(self.preview_topmost) is not bool or
                type(self.preview_theme) is not str or
                self.preview_theme not in ("night_city", "modern_black", "night_city_dock") or
                type(self.cursor_landmark) is not int or
                self.cursor_landmark not in CURSOR_LANDMARKS or
                type(self.action_rate_window_seconds) is not int or
                self.action_rate_window_seconds not in (5, 10, 15, 30) or
                type(self.button_action_limit) is not int or
                self.button_action_limit not in (6, 12, 20, 30) or
                type(self.drag_action_limit) is not int or
                self.drag_action_limit not in (2, 4, 6) or
                type(self.scroll_action_limit) is not int or
                self.scroll_action_limit not in (50, 100, 150) or
                type(self.neutral_rearm_pose) is not str or
                self.neutral_rearm_pose not in NEUTRAL_REARM_POSES or
                type(self.drag_rate_window_seconds) is not int or
                self.drag_rate_window_seconds not in (10, 20, 30) or
                type(self.scroll_rate_window_seconds) is not int or
                self.scroll_rate_window_seconds not in (15, 30, 60) or
                any(type(v) is not bool for v in (
                    self.left_enabled, self.right_enabled,
                    self.scroll_enabled))):
            raise ValueError("invalid_gesture_tuning")

    def scroll_trigger(self, baseline: float) -> float:
        return max(0.010, min(0.030, baseline * 100.0 /
                              self.scroll_sensitivity))

    def smoothing_range(self) -> tuple[float, float]:
        return SMOOTH_PRESETS[self.smoothing]


def parse_capri_args(args: list[str]) -> GestureTuning | None:
    """Exact positional grammar; rejects arbitrary flags or shell commands."""
    if (type(args) is not list or len(args) not in (
            10, 11, 12, 13, 14, 15, 18, 19, 21, 25, 26) or
            args[0] not in ("--capri-gesture-g15", "--capri-gesture-g20")):
        return None
    try:
        return GestureTuning(
            speed=args[1],
            sensitivity=int(args[2]) if args[2].isascii()
                and args[2].isdigit() else -1,
            smoothing=args[3],
            scroll_sensitivity=int(args[4]) if args[4].isascii()
                and args[4].isdigit() else -1,
            scroll_units=int(args[5]) if args[5].isascii()
                and args[5].isdigit() else -1,
            thumb_deadzone_percent=int(args[9]) if args[9].isascii()
                and args[9].isdigit() else -1,
            # Legacy G15 10-argument sessions retain 100% vertical size.
            thumb_deadzone_height_percent=(
                int(args[10]) if args[10].isascii() and args[10].isdigit()
                else -1) if len(args) >= 11 else 100,
            session_minutes=(
                int(args[11]) if args[11].isascii() and args[11].isdigit()
                else -1) if len(args) >= 12 else 10,
            preview_enabled=(args[12] == "1") if len(args) >= 13 else True,
            preview_mode=(args[21] if len(args) >= 25 else
                          "off" if len(args) >= 13 and args[12] == "0"
                          else "shown"),
            preview_size=args[22] if len(args) >= 25 else "medium",
            preview_position=args[23] if len(args) >= 25 else "top_right",
            preview_topmost=(args[24] == "1") if len(args) >= 25 else False,
            preview_theme=args[25] if len(args) == 26 else "night_city",
            cursor_landmark=(
                int(args[13]) if args[13].isascii() and args[13].isdigit()
                else -1) if len(args) >= 14 else 8,
            action_rate_window_seconds=(
                int(args[14]) if args[14].isascii() and args[14].isdigit()
                else -1) if len(args) >= 15 else 30,
            button_action_limit=(
                int(args[15]) if args[15].isascii() and args[15].isdigit()
                else -1) if len(args) >= 18 else 12,
            drag_action_limit=(
                int(args[16]) if args[16].isascii() and args[16].isdigit()
                else -1) if len(args) >= 18 else 4,
            scroll_action_limit=(
                int(args[17]) if args[17].isascii() and args[17].isdigit()
                else -1) if len(args) >= 18 else 100,
            neutral_rearm_pose=args[18] if len(args) >= 19
                else "cursor_move",
            drag_rate_window_seconds=(
                int(args[19]) if args[19].isascii() and args[19].isdigit()
                else -1) if len(args) >= 21 else 30,
            scroll_rate_window_seconds=(
                int(args[20]) if args[20].isascii() and args[20].isdigit()
                else -1) if len(args) >= 21 else 60,
            left_enabled=args[6] == "1",
            right_enabled=args[7] == "1",
            scroll_enabled=args[8] == "1",
        ) if (all(arg in ("0", "1") for arg in args[6:9]) and
              (len(args) < 13 or args[12] in ("0", "1")) and
              (len(args) < 25 or args[24] in ("0", "1"))) else None
    except (ValueError, TypeError, AttributeError):
        return None
