"""C16 G24.4 — two LOCAL visual skins for the approved camera preview.

This module only draws on the already-authorized local camera frame.
No camera startup, network, stdout image transport, memory, file access,
Windows input or avatar window mutation. Only call after paint_due (<=14fps);
HIDE/OFF must never call this renderer.

HighGUI's native outer chrome is not a full custom WinForms shell.
A separate best-effort Win11 DWM dark-caption step lives in the existing
preview window guard; the actual content/frame is themed here.
"""
from __future__ import annotations

from satou.control.gesture_preview_window_g243 import SIZE_PIXELS

THEMES = ("night_city", "modern_black", "night_city_dock")

# Colors are BGR OpenCV pixel triples. Each theme intentionally uses
# a different contrast system, not just different theme labels.
PALETTES = {
    "night_city": {
        "back": (21, 12, 13),       # deep indigo
        "panel": (34, 18, 20),
        "edge": (206, 137, 77),    # violet
        "accent": (241, 211, 45),  # electric cyan
        "text": (244, 241, 237),
        "muted": (186, 169, 149),
        "live": (124, 228, 103),
        "stop": (190, 144, 246),
    },
    "night_city_dock": {
        "back": (20, 11, 19),
        "panel": (37, 14, 42),
        "edge": (169, 59, 232),
        "accent": (192, 46, 245),
        "text": (244, 232, 249),
        "muted": (201, 144, 206),
        "live": (240, 221, 75),
        "stop": (240, 206, 240),
    },
    "modern_black": {
        "back": (13, 13, 13),
        "panel": (29, 29, 29),
        "edge": (74, 74, 74),
        "accent": (214, 214, 214),
        "text": (248, 248, 248),
        "muted": (162, 162, 162),
        "live": (188, 207, 184),
        "stop": (195, 195, 195),
    },
}
MAX_LABEL_CHARS = 46


def safe_label(value, max_chars=MAX_LABEL_CHARS) -> str:
    """Show bounded classifier/status vocabulary, never arbitrary raw data."""
    if type(value) is not str:
        return "-"
    allowed = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.:/|=+ ()"
    result = "".join(c for c in value[:max_chars] if c in allowed).strip()
    return result or "-"


def _fitted_text(cv2, text, max_width, scale, thickness=1):
    if max_width <= 0:
        return ""
    text = safe_label(text)
    if hasattr(cv2, "getTextSize"):
        while text:
            size, _ = cv2.getTextSize(
                text, cv2.FONT_HERSHEY_SIMPLEX, scale, thickness)
            if size[0] <= max_width:
                return text
            text = text[:-1]
        return ""
    # Test/mock fallback, conservatively sized.
    return text[:max(0, int(max_width / max(5, scale * 12)))]


def _text(cv2, image, label, x, y, scale, color, max_width,
          thickness=1):
    label = _fitted_text(cv2, label, max_width, scale, thickness)
    if label:
        cv2.putText(image, label, (int(x), int(y)),
                    cv2.FONT_HERSHEY_SIMPLEX, scale, color,
                    thickness, getattr(cv2, "LINE_AA", 8))


def _fill(cv2, image, a, b, rgb):
    cv2.rectangle(image, a, b, rgb, -1)


def _prepare_canvas(cv2, frame, width, height, back):
    """Scale camera without distortion; letterbox for 16:9/odd cameras."""
    shape = getattr(frame, "shape", ())
    if (len(shape) < 2 or
            type(shape[0]) is not int or type(shape[1]) is not int or
            not 1 <= shape[0] <= 8192 or not 1 <= shape[1] <= 8192):
        raise ValueError("invalid_preview_frame")
    src_h, src_w = shape[:2]
    factor = min(width / src_w, height / src_h)
    new_w = min(width, max(1, round(src_w * factor)))
    new_h = min(height, max(1, round(src_h * factor)))
    interpolation = (getattr(cv2, "INTER_AREA", 3) if factor < 1.0
                     else getattr(cv2, "INTER_LINEAR", 1))
    resized = cv2.resize(frame, (new_w, new_h),
                         interpolation=interpolation)
    if new_w == width and new_h == height:
        return resized
    top = (height - new_h) // 2
    bottom = height - new_h - top
    left = (width - new_w) // 2
    right = width - new_w - left
    return cv2.copyMakeBorder(
        resized, top, bottom, left, right,
        getattr(cv2, "BORDER_CONSTANT", 0), value=back)


def render_preview(
    cv2, frame, *, theme: str, size: str, pose: str, state: str,
    action: str, mapping_active: bool, cursor_landmark: int = 8,
    moves: int = 0, left_clicks: int = 0, right_clicks: int = 0,
    scrolls: int = 0, rate: str = "", hint: str = "",
):
    """Return a NEW local BGR frame; leave classifier's frame untouched.

    All values are drawn only in the preview window (never logged/sent).
    No fast path here is used when preview mode is HIDE or OFF.
    """
    if (type(theme) is not str or theme not in THEMES or
            type(size) is not str or size not in SIZE_PIXELS or
            type(mapping_active) is not bool):
        raise ValueError("invalid_preview_theme")
    width, height = SIZE_PIXELS[size]
    palette = PALETTES[theme]
    canvas = _prepare_canvas(cv2, frame, width, height, palette["back"])
    compact = size in ("tiny", "small")
    tiny = size == "tiny"
    font = getattr(cv2, "FONT_HERSHEY_SIMPLEX", 0)
    # Fixed low-overhead chrome: no allocation of full-frame alpha blends.
    header = 33 if tiny else 40 if compact else 53 if size == "medium" else 60
    footer = 45 if tiny else 61 if compact else 103 if size == "medium" else 124
    foot_y = height - footer
    _fill(cv2, canvas, (0, 0), (width - 1, header), palette["panel"])
    _fill(cv2, canvas, (0, foot_y), (width - 1, height - 1),
          palette["panel"])
    cv2.line(canvas, (0, header), (width - 1, header),
             palette["accent"], 1 if compact else 2)
    cv2.line(canvas, (0, foot_y), (width - 1, foot_y),
             palette["edge"], 1)
    # Two visual languages: cyberpunk edge/corner glyphs versus minimal rule.
    if theme in ("night_city", "night_city_dock"):
        unit = 11 if compact else 17
        for x, y, sx, sy in ((5, 5, 1, 1), (width-6, 5, -1, 1),
                             (5, height-6, 1, -1),
                             (width-6, height-6, -1, -1)):
            cv2.line(canvas, (x, y), (x + sx * unit, y),
                     palette["accent"], 1)
            cv2.line(canvas, (x, y), (x, y + sy * unit),
                     palette["accent"], 1)
        _fill(cv2, canvas, (0, header - 3), (max(32, width // 4), header),
              palette["edge"])
        if theme == "night_city_dock":
            # Screenshot-inspired magenta/cyan dock lip and cutouts.
            _fill(cv2, canvas, (width // 7, 1),
                  (width * 4 // 7, 4), palette["accent"])
            _fill(cv2, canvas, (width * 5 // 7, 1),
                  (width - 12, 4), palette["edge"])
            for i in range(3):
                x = 8 + i * (5 if compact else 8)
                _fill(cv2, canvas, (x, 9),
                      (x + 2, 11), palette["live"])
            for i in range(4):
                x = width - 9 - i * (8 if compact else 12)
                cv2.line(canvas, (x, header - 3),
                         (x - 4, header), palette["accent"], 1)
            cv2.rectangle(canvas, (5, foot_y + 5),
                          (width - 6, height - 6),
                          palette["edge"], 1)
            _fill(cv2, canvas, (5, height - 4),
                  (max(12, width // 5), height - 2),
                  palette["accent"])
    else:
        _fill(cv2, canvas, (0, 0), (width-1, 2), palette["edge"])
    title_scale = .37 if tiny else .47 if compact else .63 if size == "medium" else .74
    row_scale = .36 if tiny else .42 if compact else .49 if size == "medium" else .59
    sub_scale = .34 if compact else .42 if size == "medium" else .49
    pad = 13 if tiny else 17 if compact else 22 if size == "medium" else 26
    title = ("CAPRI  /  NIGHT CITY" if theme == "night_city"
             else "CAPRI  /  NIGHT CITY DOCK" if theme == "night_city_dock"
             else "CAPRI  /  MODERN BLACK")
    _text(cv2, canvas, title, pad, header - (12 if tiny else 14),
          title_scale, palette["text"], width - pad - (65 if compact else 96),
          1 if compact else 2)
    # Intentional compact live capsule. F12 is always labeled on frame.
    right_text = "LIVE  F12" if compact else "LIVE   F12 STOP"
    live_x = width - (82 if tiny else 104 if compact else 150 if size == "medium" else 167)
    _text(cv2, canvas, right_text, live_x, header - (12 if tiny else 17),
          row_scale, palette["live"], width - live_x - 8, 1)
    pose_value = safe_label(pose, 25).upper()
    action_value = safe_label(action, 28).upper()
    state_value = safe_label(state, 25).upper()
    if tiny:
        _text(cv2, canvas, "POSE  " + pose_value, pad, foot_y + 18,
              .37, palette["text"], width - pad * 2)
        _text(cv2, canvas, "ACTION  " + action_value, pad, foot_y + 35,
              .32, palette["accent"], width - pad * 2)
    elif compact:
        _text(cv2, canvas, "POSE  " + pose_value + "   /   " + state_value,
              pad, foot_y + 22, row_scale,
              palette["text"], width - pad * 2)
        _text(cv2, canvas, "ACTION  " + action_value,
              pad, foot_y + 44, sub_scale,
              palette["accent"], width - pad * 2)
    else:
        _text(cv2, canvas, "POSE  " + pose_value,
              pad, foot_y + 25, row_scale,
              palette["text"], width - pad * 2)
        _text(cv2, canvas, "STATE  " + state_value + "   |   ACTION  " +
              action_value, pad, foot_y + 49, sub_scale,
              palette["accent"], width - pad * 2)
        stats = (f"M {max(0,moves)}   L {max(0,left_clicks)}  "
                 f"R {max(0,right_clicks)}  S {max(0,scrolls)}  "
                 f"CURSOR L{cursor_landmark}")
        _text(cv2, canvas, stats, pad, foot_y + 70, sub_scale,
              palette["muted"], width - pad * 2)
        last = hint if hint else rate if mapping_active else "OPEN PALM: RELEASE / REARM"
        _text(cv2, canvas, last, pad, foot_y + 90, sub_scale,
              palette["muted"], width - pad * 2)
        if size == "large" and rate and hint:
            _text(cv2, canvas, rate, pad, foot_y + 111, .43,
                  palette["accent"], width - pad * 2)
    # Thin accent rail ties theme identity together without occluding hand.
    cv2.rectangle(canvas, (0, 0), (width - 1, height - 1),
                  palette["edge"], 1)
    return canvas
