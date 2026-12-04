"""Screen Tools v1: manually selected screen crop on Windows.

Shows a frozen screenshot inside a temporary Tk overlay. Mouse selection
selects pixels; Esc cancels. Does not capture automatically or use models.
The CLI must obtain a separate explicit approval before calling this module.
"""
from __future__ import annotations

from pathlib import Path
import sys
import uuid


class ScreenCropError(RuntimeError):
    """No successful crop; avoid revealing screen content in exceptions."""


def normalize_rect(start: tuple[int, int], end: tuple[int, int],
                   width: int, height: int) -> tuple[int, int, int, int]:
    """Normalize drag geometry, constrain to bitmap, refuse tiny areas."""
    if width < 2 or height < 2:
        raise ValueError("Dimensi screenshot tidak valid.")
    x0, y0 = start
    x1, y1 = end
    left, right = sorted((max(0, min(width, x0)), max(0, min(width, x1))))
    top, bottom = sorted((max(0, min(height, y0)), max(0, min(height, y1))))
    if right - left < 20 or bottom - top < 20:
        raise ValueError("Area terlalu kecil; pilih area minimal 20x20 piksel.")
    return left, top, right, bottom


def select_crop_rectangle(image) -> tuple[int, int, int, int] | None:
    """Display an in-memory screenshot with Tk; no underlying GUI interaction."""
    try:
        import tkinter as tk
        from PIL import Image, ImageTk
    except ImportError as exc:
        raise ScreenCropError("Tkinter dan Pillow diperlukan untuk memilih crop.") from exc

    try:
        root = tk.Tk()
    except tk.TclError as exc:
        raise ScreenCropError("Tidak bisa membuka jendela pemilih screenshot.") from exc
    result: list[tuple[int, int, int, int]] = []
    try:
        root.title("Satou — drag untuk crop, Esc untuk batal")
        root.attributes("-topmost", True)
        root.attributes("-fullscreen", True)
        root.configure(cursor="crosshair")
        # Tk display coordinates may differ from actual image pixels due to DPI scaling.
        screen_width, screen_height = root.winfo_screenwidth(), root.winfo_screenheight()
        if screen_width < 2 or screen_height < 2:
            raise ScreenCropError("Ukuran layar tidak valid.")
        displayed = image.resize((screen_width, screen_height), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(displayed, master=root)
        canvas = tk.Canvas(root, width=screen_width, height=screen_height,
                           highlightthickness=0, cursor="crosshair")
        canvas.pack(fill="both", expand=True)
        canvas.create_image(0, 0, image=photo, anchor="nw")
        canvas.create_rectangle(8, 8, min(screen_width-8, 510), 40, fill="#111827", outline="")
        canvas.create_text(18, 24, anchor="w", fill="white",
                           text="Satou: klik-tarik untuk memilih area | Esc: batal")
        drag: dict[str, object] = {"start": None, "shape": None}

        def on_press(event):
            drag["start"] = (event.x, event.y)
            if drag["shape"] is not None:
                canvas.delete(drag["shape"])
            drag["shape"] = canvas.create_rectangle(
                event.x, event.y, event.x, event.y, outline="#22c55e", width=3)

        def on_motion(event):
            if drag["start"] is None:
                return
            x, y = drag["start"]
            canvas.coords(drag["shape"], x, y, event.x, event.y)

        def on_release(event):
            if drag["start"] is None:
                return
            x0, y0 = drag["start"]
            # Conversion to original screenshot pixels, not Tk display coordinates.
            p0 = (round(x0 * image.width / screen_width),
                  round(y0 * image.height / screen_height))
            p1 = (round(event.x * image.width / screen_width),
                  round(event.y * image.height / screen_height))
            try:
                result.append(normalize_rect(p0, p1, image.width, image.height))
            except ValueError:
                drag["start"] = None
                return
            root.quit()

        canvas.bind("<ButtonPress-1>", on_press)
        canvas.bind("<B1-Motion>", on_motion)
        canvas.bind("<ButtonRelease-1>", on_release)
        root.bind("<Escape>", lambda _event: root.quit())
        root.protocol("WM_DELETE_WINDOW", root.quit)
        root.focus_force()
        root.mainloop()
        displayed.close()
    except (tk.TclError, OSError) as exc:
        raise ScreenCropError("Pemilih area screenshot gagal.") from exc
    finally:
        root.destroy()
    return result[0] if result else None


def capture_screen_crop(workspace: Path, *, enabled: bool) -> Path | None:
    """Capture one frozen screen and save only selected pixels to a new PNG."""
    if not enabled:
        raise ScreenCropError("Screenshot nonaktif (SATOU_SCREEN_CAPTURE_ENABLED=false).")
    if sys.platform != "win32":
        raise ScreenCropError("Screen crop hanya tersedia di Windows.")
    root = Path(workspace).resolve()
    folder = root / "screenshots"
    if folder.is_symlink():
        raise ScreenCropError("Folder screenshots tidak boleh berupa symbolic link.")
    try:
        from PIL import ImageGrab
    except ImportError as exc:
        raise ScreenCropError("Pillow belum tersedia; pip install -r requirements-screen.txt") from exc

    # No screenshot written until the user has selected a valid rectangle.
    try:
        with ImageGrab.grab(all_screens=False) as screenshot:
            rectangle = select_crop_rectangle(screenshot)
            if rectangle is None:
                return None
            with screenshot.crop(rectangle) as cropped:
                folder.mkdir(parents=True, exist_ok=True)
                if folder.resolve().parent != root:
                    raise ScreenCropError("Lokasi penyimpanan screenshot tidak aman.")
                destination = folder / ("satou-crop-" + uuid.uuid4().hex + ".png")
                try:
                    with destination.open("xb") as stream:
                        cropped.save(stream, format="PNG")
                    if destination.stat().st_size == 0:
                        raise ScreenCropError("Crop kosong.")
                except (OSError, ValueError, ScreenCropError) as exc:
                    destination.unlink(missing_ok=True)
                    raise ScreenCropError("Gagal menyimpan crop screenshot.") from exc
                return destination
    except (OSError, ValueError) as exc:
        raise ScreenCropError("Gagal mengambil tampilan layar untuk crop.") from exc
