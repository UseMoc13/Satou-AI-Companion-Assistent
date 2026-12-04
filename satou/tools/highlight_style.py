"""Validated, local-only visual style for all Satou screen-search previews.

Read SATOU_SCREEN_HIGHLIGHT_* from .env (loaded by Satou startup).
Invalid values fall back to readable defaults. Never interpret arbitrary
Tk color strings or pass configuration into image/network processing.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
import re


@dataclass(frozen=True)
class HighlightStyle:
    outline: str = "#22C55E"
    badge_background: str = "#166534"
    badge_text: str = "#FFFFFF"
    line_width: int = 3


_HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}\Z")


def _color(key: str, default: str) -> str:
    value = os.environ.get(key, "").strip()
    return value.upper() if _HEX_COLOR.fullmatch(value) else default


def load_highlight_style() -> HighlightStyle:
    raw_width = os.environ.get("SATOU_SCREEN_HIGHLIGHT_WIDTH", "3").strip()
    try:
        width = int(raw_width)
    except ValueError:
        width = 3
    if not 1 <= width <= 8:
        width = 3
    return HighlightStyle(
        outline=_color("SATOU_SCREEN_HIGHLIGHT_COLOR", "#22C55E"),
        badge_background=_color("SATOU_SCREEN_HIGHLIGHT_BADGE_BG", "#166534"),
        badge_text=_color("SATOU_SCREEN_HIGHLIGHT_BADGE_TEXT", "#FFFFFF"),
        line_width=width,
    )


def draw_numbered_highlight(canvas, bounds: tuple[int, int, int, int],
                            number: int, *, screen_width: int,
                            screen_height: int, style: HighlightStyle) -> None:
    """Draw a clamped rectangular label with contrasting, solid background.

    Badges are placed inside the element near its top-left corner. The
    placement is clipped to screen edges, including tight top/bottom bounds.
    The number is a preview index, never a clickable control.
    """
    left, top, right, bottom = bounds
    canvas.create_rectangle(
        left, top, right, bottom, outline=style.outline, width=style.line_width
    )
    label = f"#{number}"
    badge_width = max(30, 14 + 9 * len(label))
    badge_height = 24
    x0 = max(0, min(screen_width - badge_width, left + 2))
    y0 = max(0, min(screen_height - badge_height, top - badge_height - 3))
    # If there is no room above, display just inside the highlighted box.
    if top < badge_height + 3:
        y0 = max(0, min(screen_height - badge_height, top + 2))
    canvas.create_rectangle(
        x0, y0, x0 + badge_width, y0 + badge_height,
        fill=style.badge_background, outline=style.outline, width=1,
    )
    canvas.create_text(
        x0 + badge_width / 2, y0 + badge_height / 2,
        text=label, fill=style.badge_text,
        font=("Segoe UI", 11, "bold"), anchor="center",
    )
