"""CUI one-shot local screen worker, spawned only after explicit GUI approval.

No model calls, cloud, memory, tool loop, OCR transcript on stdout, or input.
OCR/viewer work in a separate process so ESC/timeout can terminate the preview.
"""
from __future__ import annotations
from io import BytesIO
from pathlib import Path
import json
import os
import subprocess
import sys
import uuid

from satou.desktop_bridge.capri_screen_cui import valid_fields, result, unique


def safe_desktop():
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from satou.control.gesture_win32_foreground_desktop_g234b import (
            bind_context_api, read_input_desktop,
        )
        api = ctypes.WinDLL("user32", use_last_error=True)
        kernel = bind_context_api(api)
        desktop, station = read_input_desktop(api, kernel)
        return desktop == "same" and station == "present"
    except Exception:
        return False


def window_snapshot():
    from satou.tools.ui_accessibility import _cursor_root_handle
    from satou.tools.window_ocr_region import window_rect_under_cursor
    handle = _cursor_root_handle()
    return handle, window_rect_under_cursor(root_handle=handle)


def capture_image(scope):
    from PIL import ImageGrab
    pinned = window_snapshot() if scope == "window" else None
    if not safe_desktop():
        raise RuntimeError("desktop")
    with ImageGrab.grab(all_screens=False) as image:
        if not (image.width >= 2 and image.height >= 2 and image.width * image.height <= 20_000_000):
            raise RuntimeError("size")
        if not safe_desktop():
            raise RuntimeError("desktop")
        if pinned is None:
            return image.copy()
        from satou.tools.window_ocr_region import window_rect_under_cursor, primary_window_region
        if window_rect_under_cursor(root_handle=pinned[0]) != pinned[1]:
            raise RuntimeError("window_changed")
        return image.crop(primary_window_region(pinned[1], image.width, image.height))


def save_window(image, workspace):
    root = Path(workspace).resolve()
    folder = root / "screenshots"
    if folder.is_symlink():
        raise RuntimeError("folder")
    folder.mkdir(parents=True, exist_ok=True)
    if folder.resolve().parent != root:
        raise RuntimeError("folder")
    destination = folder / ("satou-window-" + uuid.uuid4().hex + ".png")
    created = False
    try:
        with destination.open("xb") as stream:
            created = True
            image.save(stream, format="PNG")
        if destination.stat().st_size <= 0:
            raise RuntimeError("empty")
    except Exception:
        if created:
            destination.unlink(missing_ok=True)
        raise
    return destination


def read_image(image):
    from satou.tools.screen_ocr import resolve_tesseract
    with BytesIO() as out:
        image.save(out, format="PNG")
        raw = out.getvalue()
    if len(raw) > 12_000_000:
        raise RuntimeError("size")
    proc = subprocess.run([str(resolve_tesseract()), "stdin", "stdout",
                           "-l", "eng", "--psm", "11"], input=raw,
                          capture_output=True, timeout=45, check=False, shell=False)
    if proc.returncode:
        raise RuntimeError("ocr")
    text = proc.stdout.decode("utf-8-sig", errors="replace")
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())[:6000]


def show_text(text):
    import tkinter as tk
    root = tk.Tk()
    try:
        root.title("Capri · OCR lokal (Esc untuk tutup)")
        root.geometry("780x500")
        root.attributes("-topmost", True)
        tk.Label(root, text="Hasil OCR dapat keliru · tidak disimpan atau dikirim ke AI").pack(pady=8)
        body = tk.Text(root, wrap="word")
        body.pack(fill="both", expand=True, padx=12, pady=8)
        body.insert("1.0", text or "(Tidak ada teks terbaca)")
        body.configure(state="disabled")
        tk.Button(root, text="Tutup", command=root.quit).pack(pady=8)
        root.bind("<Escape>", lambda _: root.quit())
        root.protocol("WM_DELETE_WINDOW", root.quit)
        root.after(60000, root.quit)
        root.mainloop()
    finally:
        root.destroy()


def execute(action, scope, query, workspace, mode):
    if not valid_fields(action, scope, query) or mode not in ("fallback", "combined"):
        return result("error")
    if not safe_desktop():
        return result("unavailable")
    if action == "open":
        from satou.tools.capri_screenshot_open_cui import open_screenshot
        return open_screenshot(workspace, scope, os.startfile)
    if action == "capture":
        if scope == "screen":
            from satou.tools.screen_capture import capture_primary_screen
            path = capture_primary_screen(Path(workspace), enabled=True)
        elif scope == "crop":
            from satou.tools.screen_crop import capture_screen_crop
            path = capture_screen_crop(Path(workspace), enabled=True)
            if path is None:
                return result("cancelled")
        else:
            with capture_image("window") as image:
                path = save_window(image, workspace)
        return result("saved", file=path.name)
    if action == "read":
        with capture_image(scope) as image:
            text = read_image(image)
        show_text(text)
        return result("read")
    from satou.tools.unified_screen_search import unified_screen_search
    found = unified_screen_search(query, ui_enabled=True, capture_enabled=True,
                                  ocr_enabled=True, show_preview=True,
                                  mode=mode, scope=scope, multi_monitor=False)
    count = len(found.matches)
    return result("found", count=count, source=found.source) if count else result("not_found")


def main():
    try:
        raw = sys.stdin.readline(4097)
        if len(raw) > 4096:
            raise ValueError("length")
        p = json.loads(raw, object_pairs_hook=unique)
        if (type(p) is not dict or set(p) != {"action", "scope", "query", "workspace", "mode"}
                or type(p["workspace"]) is not str or not p["workspace"]
                or not valid_fields(p["action"], p["scope"], p["query"])):
            raise ValueError("request")
        output = execute(p["action"], p["scope"], p["query"], p["workspace"], p["mode"])
    except Exception:
        output = result("unavailable")
    print(json.dumps(output, separators=(",", ":")), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
