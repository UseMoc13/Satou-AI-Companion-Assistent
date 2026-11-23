"""Screen Search v1: consented in-memory screenshot OCR and text positioning.

No LLM, network, files, application clicks or persistent OCR transcript.
Caller must collect a fresh terminal YA before invoking find_text_on_primary_screen.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from io import BytesIO, StringIO
import re
import subprocess
import sys
import time
import unicodedata

from satou.tools.screen_ocr import LocalOCRError, resolve_tesseract
from satou.tools.highlight_style import load_highlight_style, draw_numbered_highlight


@dataclass(frozen=True)
class TextMatch:
    text: str
    box: tuple[int, int, int, int]  # left, top, right, bottom in screenshot pixels


class ScreenSearchError(RuntimeError):
    """Search could not complete; never expose raw sensitive stderr."""


def validate_search_term(term: str) -> str:
    if not isinstance(term, str):
        raise ValueError("Kata pencarian tidak valid.")
    term = " ".join(term.strip().split())
    if not 2 <= len(term) <= 100 or any(ord(c) < 32 for c in term):
        raise ValueError("Gunakan teks pencarian 2–100 karakter.")
    return term


def _norm(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold()


def find_matches_in_tsv(tsv: str, query: str, *, max_matches: int = 15) -> list[TextMatch]:
    """Match exact case-insensitive substring within an OCR line; return pixel rectangles.

    OCR line identity is a combination of page/block/paragraph/line, avoiding
    false hits across unrelated regions and preventing invented word positions.
    """
    query = validate_search_term(query)
    if not 1 <= max_matches <= 30:
        raise ValueError("Batas hasil harus 1..30.")
    if len(tsv) > 1_500_000:
        raise ScreenSearchError("Hasil OCR terlalu besar.")
    reader = csv.DictReader(StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE)
    expected = {"level", "page_num", "block_num", "par_num", "line_num",
                "left", "top", "width", "height", "text"}
    if not reader.fieldnames or not expected.issubset(reader.fieldnames):
        raise ScreenSearchError("Format koordinat Tesseract tidak valid.")

    groups: dict[tuple[str, str, str, str], list[tuple[str, tuple[int, int, int, int]]]] = {}
    tokens: list[tuple[str, tuple[int, int, int, int], str]] = []
    for index, row in enumerate(reader):
        if index >= 12000:
            break
        if row.get("level") != "5" or not row.get("text", "").strip():
            continue
        try:
            left, top = int(row["left"]), int(row["top"])
            width, height = int(row["width"]), int(row["height"])
        except (ValueError, TypeError, KeyError) as exc:
            raise ScreenSearchError("Koordinat OCR tidak valid.") from exc
        if not (0 <= left <= 50000 and 0 <= top <= 50000
                and 0 < width <= 50000 and 0 < height <= 50000):
            continue
        key = tuple(row[k] for k in ("page_num", "block_num", "par_num", "line_num"))
        box = (left, top, left + width, top + height)
        word = row["text"][:200]
        groups.setdefault(key, []).append((word, box))
        tokens.append((word, box, row["page_num"]))

    needle = _norm(query)
    hits: list[TextMatch] = []
    for words in groups.values():
        # Use actual words and their character offsets to compute exact hit boxes.
        line = " ".join(word for word, _ in words)
        folded = _norm(line)
        start_offsets: list[tuple[int, int]] = []
        offset = 0
        for word, _ in words:
            start_offsets.append((offset, offset + len(_norm(word))))
            offset += len(_norm(word)) + 1
        pos = 0
        while True:
            at = folded.find(needle, pos)
            if at < 0:
                break
            end = at + len(needle)
            boxes = [rect for (word, rect), (begin, finish) in zip(words, start_offsets)
                     if begin < end and finish > at]
            if boxes:
                hits.append(TextMatch(
                    text=line[max(0, at - 35):min(len(line), end + 35)],
                    box=(min(r[0] for r in boxes), min(r[1] for r in boxes),
                         max(r[2] for r in boxes), max(r[3] for r in boxes)),
                ))
                if len(hits) >= max_matches:
                    return hits
            pos = at + max(1, len(needle))
    # Tesseract may assign adjacent large-font words to distinct blocks or
    # lines even when they belong to the same visible phrase. For multi-word
    # queries only, use a strict, geometry-bounded fallback on *actual* OCR
    # word boxes (no invented coordinates or cross-page associations).
    words_in_query = [_norm(piece) for piece in query.split()]
    if len(words_in_query) >= 2 and len(words_in_query) <= 8:
        def clean(word: str) -> str:
            return _norm(word).strip(".,:;!?\"'“”‘’")

        def adjacent(first, second) -> bool:
            _, a, page_a = first
            _, b, page_b = second
            if page_a != page_b:
                return False
            ah = a[3] - a[1]
            bh = b[3] - b[1]
            vertical = max(0, min(a[3], b[3]) - max(a[1], b[1]))
            if vertical < 0.55 * min(ah, bh):
                return False
            if abs((a[1] + a[3]) - (b[1] + b[3])) > 0.7 * max(ah, bh):
                return False
            gap = b[0] - a[2]
            return -3 <= gap <= max(12, 1.4 * max(ah, bh))

        for first in tokens:
            if clean(first[0]) != words_in_query[0]:
                continue
            chain = [first]
            used = {id(first)}
            for wanted in words_in_query[1:]:
                options = [
                    token for token in tokens
                    if id(token) not in used and clean(token[0]) == wanted
                    and adjacent(chain[-1], token)
                ]
                if not options:
                    break
                options.sort(key=lambda token: (
                    max(0, token[1][0] - chain[-1][1][2]),
                    abs(token[1][1] - chain[-1][1][1]),
                ))
                next_token = options[0]
                chain.append(next_token)
                used.add(id(next_token))
            if len(chain) != len(words_in_query):
                continue
            rectangles = [token[1] for token in chain]
            box = (min(b[0] for b in rectangles), min(b[1] for b in rectangles),
                   max(b[2] for b in rectangles), max(b[3] for b in rectangles))
            if not _overlaps_existing(box, hits):
                hits.append(TextMatch(" ".join(token[0] for token in chain), box))
                if len(hits) >= max_matches:
                    return hits
    return hits


def ocr_search_image(image, term: str, *, psm: int = 11, timeout: int = 45):
    """Return matches/duration. Image is a PIL Image held only in memory."""
    term = validate_search_term(term)
    if psm not in (6, 11) or not 1 <= timeout <= 120:
        raise ValueError("Opsi OCR tidak valid.")
    try:
        exe = resolve_tesseract()
    except LocalOCRError as exc:
        raise ScreenSearchError("Tesseract lokal tidak ditemukan; periksa PATH.") from exc
    with BytesIO() as output:
        image.save(output, format="PNG")
        raw_png = output.getvalue()
    if len(raw_png) > 12_000_000:
        raise ScreenSearchError("Screenshot terlalu besar untuk diproses.")
    started = time.perf_counter()
    try:
        process = subprocess.run(
            [str(exe), "stdin", "stdout", "-l", "eng", "--psm", str(psm), "tsv"],
            input=raw_png, capture_output=True, check=False, timeout=timeout, shell=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ScreenSearchError("Tesseract tidak tersedia atau timeout.") from exc
    if process.returncode:
        raise ScreenSearchError(f"Tesseract gagal (kode {process.returncode}).")
    tsv = process.stdout.decode("utf-8-sig", errors="replace")
    return find_matches_in_tsv(tsv, term), time.perf_counter() - started


def show_highlights(image, matches: list[TextMatch]) -> None:
    """Non-interactive frozen screenshot preview; Escape/close to dismiss."""
    if not matches:
        return
    try:
        import tkinter as tk
        from PIL import Image, ImageTk
        root = tk.Tk()
        root.title("Satou Find Text — Esc untuk tutup")
        root.attributes("-topmost", True)
        root.attributes("-fullscreen", True)
        width, height = root.winfo_screenwidth(), root.winfo_screenheight()
        display = image.resize((width, height), Image.Resampling.LANCZOS)
        try:
            photo = ImageTk.PhotoImage(display, master=root)
            canvas = tk.Canvas(root, width=width, height=height, highlightthickness=0)
            canvas.pack(fill="both", expand=True)
            canvas.create_image(0, 0, anchor="nw", image=photo)
            style = load_highlight_style()
            for number, match in enumerate(matches, 1):
                left, top, right, bottom = match.box
                bounds = (
                    round(left * width / image.width),
                    round(top * height / image.height),
                    round(right * width / image.width),
                    round(bottom * height / image.height),
                )
                draw_numbered_highlight(
                    canvas, bounds, number, screen_width=width,
                    screen_height=height, style=style,
                )
            canvas.create_rectangle(5, 5, min(width - 5, 440), 40,
                                    fill="#111827", outline="")
            canvas.create_text(15, 22, anchor="w", fill="white",
                               text=f"Satou: {len(matches)} kecocokan — Esc untuk tutup")
            root.bind("<Escape>", lambda _event: root.quit())
            root.protocol("WM_DELETE_WINDOW", root.quit)
            root.focus_force()
            root.mainloop()
        finally:
            display.close()
            root.destroy()
    except Exception as exc:
        # Tk may raise TclError during window creation or GUI event processing.
        # Do not reveal the underlying screenshot or OS error message.
        raise ScreenSearchError("Tidak dapat membuka preview hasil pencarian.") from exc


def find_text_on_primary_screen(term: str, *, enabled: bool, show_preview: bool = True):
    """Scan once in RAM; no screenshot saved and no UI automation side effects."""
    if not enabled:
        raise ScreenSearchError("Screen Search nonaktif.")
    if sys.platform != "win32":
        raise ScreenSearchError("Screen Search hanya tersedia di Windows.")
    term = validate_search_term(term)
    try:
        from PIL import ImageGrab
    except ImportError as exc:
        raise ScreenSearchError("Pillow belum tersedia.") from exc
    try:
        with ImageGrab.grab(all_screens=False) as image:
            if image.width * image.height > 20_000_000:
                raise ScreenSearchError("Resolusi screenshot terlalu besar.")
            hits, seconds = ocr_search_image(image, term)
            if show_preview and hits:
                show_highlights(image, hits)
            return hits, seconds
    except OSError as exc:
        raise ScreenSearchError("Gagal membaca screenshot lokal.") from exc


def _overlaps_existing(box: tuple[int, int, int, int],
                       existing: list[TextMatch]) -> bool:
    """Deduplicate boxes representing one text occurrence at different OCR scales."""
    ax, ay, bx, by = box
    for hit in existing:
        cx, cy, dx, dy = hit.box
        overlap = max(0, min(bx, dx) - max(ax, cx)) * max(0, min(by, dy) - max(ay, cy))
        smaller = min((bx - ax) * (by - ay), (dx - cx) * (dy - cy))
        if smaller > 0 and overlap / smaller >= 0.45:
            return True
    return False


def _remap_crop_matches(matches: list[TextMatch], *, left: int, top: int,
                        scale: int, crop_width: int, crop_height: int) -> list[TextMatch]:
    """Convert scaled OCR rectangles into screenshot-pixel rectangles."""
    out = []
    for match in matches:
        x0, y0, x1, y1 = match.box
        box = (left + max(0, x0 // scale),
               top + max(0, y0 // scale),
               left + min(crop_width, (x1 + scale - 1) // scale),
               top + min(crop_height, (y1 + scale - 1) // scale))
        if box[2] > box[0] and box[3] > box[1]:
            out.append(TextMatch(match.text, box))
    return out


def find_text_in_selected_crop(term: str, *, enabled: bool, show_preview: bool = True):
    """Ask user to select a region of one frozen primary-screen image.

    No screenshot or OCR output is written to disk. Returned match rectangles
    refer to full screenshot pixels, not crop-relative coordinates.
    None means the user cancelled selecting a region.
    The CLI must obtain fresh terminal approval *before* calling this function.
    """
    if not enabled:
        raise ScreenSearchError("Screen Search nonaktif.")
    if sys.platform != "win32":
        raise ScreenSearchError("Screen Search hanya tersedia di Windows.")
    term = validate_search_term(term)
    try:
        from PIL import ImageGrab
        from satou.tools.screen_crop import select_crop_rectangle, ScreenCropError
    except ImportError as exc:
        raise ScreenSearchError("Pillow atau pemilih crop belum tersedia.") from exc
    try:
        with ImageGrab.grab(all_screens=False) as screenshot:
            if screenshot.width * screenshot.height > 20_000_000:
                raise ScreenSearchError("Resolusi screenshot terlalu besar.")
            rectangle = select_crop_rectangle(screenshot)
            if rectangle is None:
                return None
            left, top, right, bottom = rectangle
            if not (0 <= left < right <= screenshot.width
                    and 0 <= top < bottom <= screenshot.height
                    and right - left >= 20 and bottom - top >= 20):
                raise ScreenSearchError("Area crop tidak valid.")
            with screenshot.crop(rectangle) as cropped:
                hits: list[TextMatch] = []
                elapsed = 0.0

                def merge_pass(image, *, psm: int, scale: int) -> None:
                    nonlocal elapsed
                    try:
                        found, duration = ocr_search_image(image, term, psm=psm)
                    except ScreenSearchError:
                        # Keep a successful pass if a secondary OCR mode fails.
                        if not completed_passes:
                            raise
                        return
                    completed_passes.append((psm, scale))
                    elapsed += duration
                    for match in _remap_crop_matches(
                        found, left=left, top=top, scale=scale,
                        crop_width=cropped.width, crop_height=cropped.height,
                    ):
                        if len(hits) >= 15:
                            break
                        if not _overlaps_existing(match.box, hits):
                            hits.append(match)

                completed_passes: list[tuple[int, int]] = []
                # Sparse-text mode for general UI and uniform-block mode for
                # large type / single-line or mixed-font text layouts.
                merge_pass(cropped, psm=11, scale=1)
                merge_pass(cropped, psm=6, scale=1)

                # Upscaled sparse OCR recovers small characters where possible.
                # Bound the extra memory/cost; do not enlarge the full screen.
                if cropped.width * cropped.height <= 2_000_000:
                    from PIL import Image
                    with cropped.resize((cropped.width * 2, cropped.height * 2),
                                        resample=Image.Resampling.LANCZOS) as enlarged:
                        merge_pass(enlarged, psm=11, scale=2)
            if show_preview and hits:
                show_highlights(screenshot, hits)
            return hits, elapsed
    except ScreenCropError as exc:
        raise ScreenSearchError("Pemilihan area layar gagal.") from exc
    except OSError as exc:
        raise ScreenSearchError("Gagal membaca screenshot lokal.") from exc
