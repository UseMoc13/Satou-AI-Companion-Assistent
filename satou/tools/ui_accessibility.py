"""S9 UI Accessibility v1: read-only search under the mouse pointer.

Opt-in, Windows-only, one local UI Automation snapshot, no screenshot, no
network, no LLM, no click/focus/type/invoke. The caller is responsible for
collecting a fresh terminal YA before invoking the scanner.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import sys
import time


class UIAccessibilityError(RuntimeError):
    """Sanitized error for unavailable or inaccessible UI automation."""


@dataclass(frozen=True)
class UIElement:
    role: str
    name: str
    rectangle: tuple[int, int, int, int]


_ALLOWED_ROLES = {
    "button", "edit", "text", "menuitem", "checkbox", "radiobutton",
    "combobox", "listitem", "treeitem", "dataitem", "tabitem",
    "hyperlink", "document", "toolbar", "splitbutton",
}


def validate_ui_query(query: str) -> str:
    if not isinstance(query, str):
        raise ValueError("Query UI harus berupa teks.")
    query = " ".join(query.split())
    if not 2 <= len(query) <= 80 or any(ord(ch) < 32 for ch in query):
        raise ValueError("Query UI harus 2–80 karakter.")
    return query


def _match(elements: list[UIElement], query: str, *, max_results: int = 15) -> list[UIElement]:
    """Match accessible labels only, never fetch field values."""
    needle = validate_ui_query(query).casefold()
    return [e for e in elements if needle in e.name.casefold()][:max_results]


def _cursor_root_handle() -> int:
    """Obtain the root window beneath the cursor, without moving or focusing it."""
    import ctypes
    from ctypes import wintypes

    class POINT(ctypes.Structure):
        _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
    user32.GetCursorPos.restype = wintypes.BOOL
    user32.WindowFromPoint.argtypes = [POINT]
    user32.WindowFromPoint.restype = wintypes.HWND
    user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    user32.GetAncestor.restype = wintypes.HWND

    position = POINT()
    if not user32.GetCursorPos(ctypes.byref(position)):
        raise UIAccessibilityError("Posisi kursor tidak dapat dibaca.")
    child = user32.WindowFromPoint(position)
    if not child:
        raise UIAccessibilityError("Tidak ada jendela di bawah kursor.")
    root = user32.GetAncestor(child, 2)  # GA_ROOT; no focus or click
    if not root:
        raise UIAccessibilityError("Jendela target tidak dapat ditemukan.")
    return int(root)


def inspect_ui_under_cursor(query: str | None, *, enabled: bool,
                            max_nodes: int = 240, max_depth: int = 7,
                            max_results: int = 15,
                            root_handle: int | None = None) -> tuple[list[UIElement], dict]:
    """Read bounded UIA metadata of a user-selected window; no side effects.

    Some applications do not expose UIA labels. Password text and editable
    field *values* are never requested; only role, name and rectangle.
    """
    if not enabled:
        raise UIAccessibilityError("UI Accessibility nonaktif.")
    if sys.platform != "win32":
        raise UIAccessibilityError("UI Accessibility hanya tersedia di Windows.")
    if query is not None:
        query = validate_ui_query(query)
    if (not 1 <= max_nodes <= 300 or not 1 <= max_depth <= 7
            or not 1 <= max_results <= (300 if query is None else 20)):
        raise ValueError("Batas pemindaian UI tidak valid.")

    # Optional explicit HWND is used only by the consented window-scoped
    # search. Reusing it prevents OCR and UIA from targeting different
    # windows if the mouse moves between independent cursor samples.
    if root_handle is not None and (type(root_handle) is not int
                                    or root_handle <= 0):
        raise ValueError("Handle jendela tidak valid.")
    handle = root_handle if root_handle is not None else _cursor_root_handle()
    try:
        from pywinauto import Desktop
    except ImportError as exc:
        raise UIAccessibilityError(
            "Dependensi UIA belum dipasang. Jalankan pip install -r requirements-ui.txt."
        ) from exc

    started = time.perf_counter()
    nodes = 0
    labels: list[UIElement] = []
    try:
        root = Desktop(backend="uia").window(handle=handle).wrapper_object()
        stack = [(root, 0)]
        while stack and nodes < max_nodes:
            element, depth = stack.pop()
            nodes += 1
            info = element.element_info
            role = str(getattr(info, "control_type", "") or "").replace(" ", "").casefold()
            if role in _ALLOWED_ROLES and role != "edit":
                # Read UIA Name only for non-edit controls; never read Edit
                # Name or ValuePattern, which may reveal typed content.
                name = " ".join(str(getattr(info, "name", "") or "").split())[:120]
                if name:
                    rect = element.rectangle()
                    box = (int(rect.left), int(rect.top), int(rect.right), int(rect.bottom))
                    if box[2] > box[0] and box[3] > box[1]:
                        labels.append(UIElement(role, name, box))
            if depth < max_depth:
                children = element.children()
                for child in reversed(children[:max_nodes]):
                    if len(stack) + nodes >= max_nodes * 2:
                        break
                    stack.append((child, depth + 1))
    except (Exception,) as exc:
        # COM/accessibility exceptions can include private window text or paths.
        raise UIAccessibilityError("Gagal membaca struktur UI target.") from exc

    # When query is omitted, explicitly authorized inspection shows a small
    # sample of accessible labels to help choose a meaningful search term.
    result = _match(labels, query, max_results=max_results) if query is not None else labels[:max_results]
    return result, {
        "nodes": nodes,
        "labeled": len(labels),
        "results": len(result),
        "truncated": bool(stack),
        "elapsed": round(time.perf_counter() - started, 2),
    }
