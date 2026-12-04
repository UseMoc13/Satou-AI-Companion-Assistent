"""S9.1: explicit, local-only primary-screen PNG capture.

No background watcher, network calls, LLM access, webcam capture or uploads.
The caller must enforce per-capture user approval. Files persist until the
user deletes them; this module never touches existing screenshots.
"""
from __future__ import annotations

from pathlib import Path
import sys
import uuid


class ScreenCaptureError(RuntimeError):
    """Capture unavailable or refused; avoid exposing screen contents in errors."""


def capture_primary_screen(workspace: Path, *, enabled: bool) -> Path:
    """Save one screenshot under the local workspace using an exclusive new file."""
    if not enabled:
        raise ScreenCaptureError("Screen capture dinonaktifkan (SATOU_SCREEN_CAPTURE_ENABLED=false).")
    if sys.platform != "win32":
        raise ScreenCaptureError("S9.1 screenshot hanya didukung pada desktop Windows.")
    root = Path(workspace).resolve()
    folder = root / "screenshots"
    if folder.is_symlink():
        raise ScreenCaptureError("Folder screenshots tidak boleh berupa symbolic link.")
    folder.mkdir(parents=True, exist_ok=True)
    if folder.resolve().parent != root:
        raise ScreenCaptureError("Folder screenshot harus berada di workspace.")
    try:
        from PIL import ImageGrab
    except ImportError as exc:
        raise ScreenCaptureError("Pillow belum terinstal; jalankan pip install -r requirements-screen.txt") from exc

    destination = folder / ("satou-screen-" + uuid.uuid4().hex + ".png")
    try:
        # Pillow ImageGrab is imported only after explicit approval in the CLI.
        screen = ImageGrab.grab(all_screens=False)
        try:
            with destination.open("xb") as handle:
                screen.save(handle, format="PNG")
            if destination.stat().st_size == 0:
                raise ScreenCaptureError("Screenshot kosong.")
        finally:
            screen.close()
    except (OSError, ValueError, ScreenCaptureError) as exc:
        destination.unlink(missing_ok=True)
        raise ScreenCaptureError("Gagal mengambil screenshot lokal.") from exc
    return destination
