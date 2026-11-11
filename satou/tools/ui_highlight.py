"""S9 UI Accessibility v1.2: bounded read-only visual preview for UIA results.

The CLI obtains one fresh explicit YA for *both* UI inspection and a
temporary in-memory primary-monitor screenshot. No files, clicks, typing,
focus changes to target window, OCR, LLM, or network. Preview is dismissed
with Escape. Multi-monitor matches outside primary monitor are excluded.
"""
from __future__ import annotations

import sys
from satou.tools.ui_accessibility import (
    UIAccessibilityError, UIElement, inspect_ui_under_cursor, validate_ui_query,
)


def rank_ui_matches(elements: list[UIElement], query: str,
                    *, limit: int = 15) -> list[UIElement]:
    """Rank exact, prefix, and substring names; prefer interactive roles.

    Operates on UIA labels already approved by the user. No model inference.
    """
    needle = validate_ui_query(query).casefold()
    if not 1 <= limit <= 20:
        raise ValueError("Batas hasil tidak valid.")
    interactive = {
        "button", "splitbutton", "menuitem", "treeitem", "listitem",
        "dataitem", "tabitem", "checkbox", "radiobutton", "hyperlink",
    }

    def score(item: UIElement):
        name = item.name.casefold()
        match_class = 0 if name == needle else 1 if name.startswith(needle) else 2
        return (match_class, 0 if item.role in interactive else 1, len(name))

    matches = sorted(
        (e for e in elements if needle in e.name.casefold()), key=score
    )
    found = []
    seen = set()
    for entry in matches:
        identity = (entry.role, entry.name.casefold(), entry.rectangle)
        if identity in seen:
            continue
        seen.add(identity)
        found.append(entry)
        if len(found) == limit:
            break
    return found


def visible_primary_boxes(elements: list[UIElement], width: int, height: int
                          ) -> list[UIElement]:
    """Clip and filter UIA screen rectangles to the primary screenshot."""
    if width <= 0 or height <= 0 or width * height > 20_000_000:
        raise ValueError("Ukuran screenshot tidak valid.")
    visible = []
    for e in elements[:20]:
        x0, y0, x1, y1 = e.rectangle
        box = (max(0, min(width, x0)), max(0, min(height, y0)),
               max(0, min(width, x1)), max(0, min(height, y1)))
        if box[2] > box[0] and box[3] > box[1]:
            visible.append(UIElement(e.role, e.name, box))
    return visible


def show_ui_preview(image, elements: list[UIElement]) -> None:
    """Show frozen screenshot with non-interactive highlighted UIA rectangles."""
    if not elements:
        return
    try:
        import tkinter as tk
        from PIL import Image, ImageTk
        root = tk.Tk()
        try:
            root.title("Satou UI Find — Esc untuk tutup")
            root.attributes("-topmost", True)
            root.attributes("-fullscreen", True)
            width, height = root.winfo_screenwidth(), root.winfo_screenheight()
            if width < 2 or height < 2:
                raise UIAccessibilityError("Ukuran layar tidak valid.")
            with image.resize((width, height), Image.Resampling.LANCZOS) as display:
                photo = ImageTk.PhotoImage(display, master=root)
                canvas = tk.Canvas(root, width=width, height=height, highlightthickness=0)
                canvas.pack(fill="both", expand=True)
                canvas.create_image(0, 0, anchor="nw", image=photo)
                for i, item in enumerate(elements, 1):
                    x0, y0, x1, y1 = item.rectangle
                    bounds = (
                        round(x0 * width / image.width),
                        round(y0 * height / image.height),
                        round(x1 * width / image.width),
                        round(y1 * height / image.height),
                    )
                    canvas.create_rectangle(*bounds, outline="#22c55e", width=3)
                    canvas.create_text(
                        min(width - 15, max(15, bounds[0] + 3)),
                        min(height - 15, max(15, bounds[1] - 4)),
                        text=f"#{i}", fill="#22c55e", anchor="sw",
                        font=("Segoe UI", 11, "bold"),
                    )
                canvas.create_rectangle(
                    5, 5, min(width - 5, 535), 40, fill="#111827", outline=""
                )
                canvas.create_text(
                    15, 22, anchor="w", fill="white",
                    text=f"Satou UI: {len(elements)} elemen — Esc untuk tutup",
                )
                root.bind("<Escape>", lambda _event: root.quit())
                root.protocol("WM_DELETE_WINDOW", root.quit)
                root.focus_force()
                root.mainloop()
        finally:
            root.destroy()
    except UIAccessibilityError:
        raise
    except Exception as exc:
        raise UIAccessibilityError("Preview UI tidak dapat dibuka.") from exc


def find_and_highlight_ui(query: str, *, ui_enabled: bool,
                          capture_enabled: bool, preview: bool = True
                          ) -> tuple[list[UIElement], dict]:
    """One approved UIA scan and one optional primary screenshot (RAM only)."""
    if not ui_enabled or not capture_enabled:
        raise UIAccessibilityError("UI highlight memerlukan izin inspeksi dan screenshot.")
    if sys.platform != "win32":
        raise UIAccessibilityError("UI highlight hanya tersedia di Windows.")
    query = validate_ui_query(query)

    # Inspect up to 240 nodes, not merely 15 results, so exact controls can
    # be preferred over incidental text labels before applying the limit.
    candidates, stats = inspect_ui_under_cursor(
        None, enabled=True, max_nodes=240, max_depth=7, max_results=20
    )
    # UI inspect returns at most 20 labels, which is not enough to rank entire
    # Explorer. A dedicated ranked backend is introduced in v1.2 below.
    matches = rank_ui_matches(candidates, query)
    if not preview or not matches:
        return matches, stats
    try:
        from PIL import ImageGrab
    except ImportError as exc:
        raise UIAccessibilityError("Pillow tidak tersedia untuk preview UI.") from exc
    try:
        with ImageGrab.grab(all_screens=False) as image:
            visible = visible_primary_boxes(matches, image.width, image.height)
            if visible:
                show_ui_preview(image, visible)
            return visible, stats
    except OSError as exc:
        raise UIAccessibilityError("Screenshot preview tidak dapat diambil.") from exc
