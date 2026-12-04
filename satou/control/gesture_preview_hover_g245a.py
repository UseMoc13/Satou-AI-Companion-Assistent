"""G24.5a: bounded hover-only chrome for an OWNED HighGUI preview.

No camera import, OS input, screenshots, raw HWND, window titles or tool
permission. Drawing and hit testing are local and never drive mouse input.
The Windows-owner adapter independently validates preview HWND ownership.
"""
from __future__ import annotations

BUTTONS = ("minimize", "maximize", "close")

# BGR pixel colors, synchronized with the already-approved G24.4 skins.
# No imports from preview_themes here: preview_window imports this module
# and preview_themes in turn imports preview_window geometry.
# Default keeps the existing Night City / Dock hover appearance.
CHROME_PALETTES = {
    "night_city": {
        "panel": (34, 18, 20),
        "active_panel": (65, 31, 43),
        "edge": (206, 137, 77),
        "active_edge": (241, 211, 45),
        "text": (244, 241, 237),
    },
    "modern_black": {
        "panel": (29, 29, 29),
        "active_panel": (52, 52, 52),
        "edge": (74, 74, 74),
        "active_edge": (214, 214, 214),
        "text": (248, 248, 248),
    },
    "night_city_dock": {
        "panel": (35, 17, 38),
        "active_panel": (77, 21, 64),
        "edge": (153, 72, 174),
        "active_edge": (195, 56, 241),
        "text": (240, 244, 251),
    },
}


def control_rects(width: int, height: int):
    """Three non-overlapping header buttons in image-frame coordinates."""
    if (type(width) is not int or type(height) is not int or
            width < 180 or height < 120):
        return {}
    side = 23 if width < 340 else 27
    gap = 3
    right = width - 5
    top = 4
    return {
        action: (
            right - (3 - index) * (side + gap) + gap,
            top,
            right - (2 - index) * (side + gap),
            min(height - 1, top + side)
        )
        for index, action in enumerate(BUTTONS)
    }


def hit_button(width, height, x, y):
    if any(type(v) is not int for v in (width, height, x, y)):
        return None
    for action, (left, top, right, bottom) in control_rects(
            width, height).items():
        if left <= x < right and top <= y < bottom:
            return action
    return None


class PreviewHoverChrome:
    """Callback records an intent; never performs Win32 mutations in callback."""

    def __init__(self):
        self.width = 0
        self.height = 0
        self.hover = False
        self.mouse = (-1, -1)
        self.pressed = None
        self.pending = None

    def update_dimensions(self, frame):
        shape = getattr(frame, "shape", ())
        if (type(shape) not in (tuple, list) or len(shape) < 2 or
                type(shape[0]) is not int or
                type(shape[1]) is not int):
            return False
        self.height, self.width = shape[:2]
        return bool(control_rects(self.width, self.height))

    def on_mouse(self, event, x, y, flags=0, userdata=None):
        if (type(event) is not int or type(x) is not int or
                type(y) is not int or type(flags) is not int or
                not control_rects(self.width, self.height)):
            return
        # cv2.EVENT_MOUSEMOVE=0, EVENT_LBUTTONDOWN=1,
        # EVENT_LBUTTONUP=4; all other events are presentation-inert.
        self.mouse = (x, y)
        self.hover = (0 <= x < self.width and 0 <= y < self.height)
        hit = hit_button(self.width, self.height, x, y)
        if event == 1:
            self.pressed = hit
        elif event == 4:
            if self.pressed is not None and hit == self.pressed:
                self.pending = hit
            self.pressed = None

    def take_action(self):
        action = self.pending
        self.pending = None
        return action if action in BUTTONS else None

    def draw(self, cv2, frame, *, pointer_over: bool,
             theme: str = "night_city_dock"):
        """Draw only while pointer is over OWNED preview, never on HIDE/OFF.

        The selected skin is cosmetic: hit boxes, callback safety and
        F12 controls remain strictly independent of theme changes.
        """
        # Always prime image-frame geometry, even if the Windows cursor
        # is outside the preview on the first painted frame. The OpenCV
        # callback needs these dimensions to hit-test a later first click.
        # This updates only local integers; never draws while not hovered.
        if not self.update_dimensions(frame):
            return frame
        if pointer_over is not True:
            return frame
        if type(theme) is not str or theme not in CHROME_PALETTES:
            raise ValueError("invalid_preview_chrome_theme")
        palette = CHROME_PALETTES[theme]
        font = getattr(cv2, "FONT_HERSHEY_SIMPLEX", 0)
        for action, (left, top, right, bottom) in control_rects(
                self.width, self.height).items():
            active = hit_button(self.width, self.height, *self.mouse) == action
            panel = palette["active_panel"] if active else palette["panel"]
            edge = palette["active_edge"] if active else palette["edge"]
            cv2.rectangle(frame, (left, top), (right, bottom), panel, -1)
            cv2.rectangle(frame, (left, top), (right, bottom), edge, 1)
            mark = {"minimize": "_", "maximize": "[]", "close": "X"}[action]
            cv2.putText(frame, mark,
                        (left + (4 if action == "maximize" else 8),
                         top + (15 if self.width < 340 else 18)),
                        font, .36 if self.width < 340 else .43,
                        palette["text"], 1, getattr(cv2, "LINE_AA", 16))
        # Retain a permanent emergency-stop hint in hover mode too.
        cv2.putText(frame, "F12 STOP",
                    (max(4, self.width - 85), self.height - 8), font, .34,
                    palette["text"], 1, getattr(cv2, "LINE_AA", 16))
        return frame
