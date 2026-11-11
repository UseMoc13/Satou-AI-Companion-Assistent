"""S9 v1.8 — explicitly consented UIA/OCR screen search.

One uppercase YA permits one bounded UIA inspection and one in-memory
primary-monitor screenshot. With the default fallback mode OCR runs only
when UIA finds no visible match; combined mode runs both. Optional window
scope uses a temporary crop of the selected top-level window.
No uploads, files, clicks, typing, stored transcript, or model calls.
"""
from __future__ import annotations

import sys
import time
from dataclasses import dataclass

from satou.tools.ui_accessibility import (
    UIAccessibilityError, UIElement, inspect_ui_under_cursor, validate_ui_query,
)
from satou.tools.ui_highlight import (
    rank_ui_matches, visible_primary_boxes, show_ui_preview,
)


class UnifiedScreenSearchError(RuntimeError):
    """An actionable, sanitized local screen-search failure."""


@dataclass(frozen=True)
class UnifiedSearchResult:
    source: str  # "uia", "ocr", or "hybrid"; always report actual routing
    matches: list[UIElement]
    nodes: int
    truncated: bool
    ocr_seconds: float
    elapsed: float
    uia_available: bool
    uia_seconds: float = 0.0
    capture_seconds: float = 0.0
    preview_seconds: float = 0.0
    processing_seconds: float = 0.0
    scope: str = "screen"
    scan_region: tuple[int, int, int, int] | None = None


def merge_visible_matches(
    ui_hits: list[UIElement], ocr_hits: list[UIElement], *, limit: int = 15
) -> list[UIElement]:
    """Prefer UIA when OCR box substantially overlaps an existing UIA box.

    Geometry is only a heuristic: no semantic claim is inferred. Keep
    disjoint OCR hits and bound visual output to 15 elements.
    """
    if not 1 <= limit <= 20:
        raise ValueError("Batas hasil gabungan tidak valid.")
    combined = list(ui_hits[:limit])
    for hit in ocr_hits:
        if len(combined) >= limit:
            break
        hx0, hy0, hx1, hy1 = hit.rectangle
        harea = (hx1 - hx0) * (hy1 - hy0)
        if harea <= 0:
            continue
        duplicate = False
        for saved in combined:
            x0, y0, x1, y1 = saved.rectangle
            intersection = max(0, min(hx1, x1) - max(hx0, x0)) * max(
                0, min(hy1, y1) - max(hy0, y0)
            )
            sarea = (x1 - x0) * (y1 - y0)
            if sarea > 0 and intersection / min(harea, sarea) >= 0.65:
                duplicate = True
                break
        if not duplicate:
            combined.append(hit)
    return combined


def unified_screen_search(query: str, *, ui_enabled: bool,
                          capture_enabled: bool, ocr_enabled: bool,
                          show_preview: bool = True, mode: str = "fallback",
                          scope: str = "screen") -> UnifiedSearchResult:
    """Scan once with UIA; run OCR on the approved scope when required.

    UIA is read before screenshot. A single primary-monitor image is held
    only in memory, even for window cropping. The caller must collect fresh
    authorization for UIA, screenshot, and possible local OCR.
    """
    if scope not in {"screen", "window"}:
        raise UnifiedScreenSearchError("Scope Screen Search tidak valid.")
    if mode not in {"fallback", "combined"}:
        raise UnifiedScreenSearchError("Mode Screen Search tidak valid.")
    if not (ui_enabled and capture_enabled and ocr_enabled):
        raise UnifiedScreenSearchError(
            "Unified Search membutuhkan izin UIA, screenshot, dan OCR lokal."
        )
    if sys.platform != "win32":
        raise UnifiedScreenSearchError("Unified Search hanya tersedia di Windows.")
    query = validate_ui_query(query)
    started = time.perf_counter()
    uia_available = True
    ui_started = time.perf_counter()
    uia_seconds = 0.0
    capture_seconds = 0.0
    preview_seconds = 0.0
    stats = {"nodes": 0, "truncated": False}
    window_rect = None
    pinned_handle = None
    if scope == "window":
        from satou.tools.window_ocr_region import (
            WindowRegionError, window_rect_under_cursor,
        )
        from satou.tools.ui_accessibility import _cursor_root_handle
        try:
            pinned_handle = _cursor_root_handle()
            window_rect = window_rect_under_cursor(root_handle=pinned_handle)
        except (WindowRegionError, UIAccessibilityError) as exc:
            raise UnifiedScreenSearchError(
                "Batas jendela tidak tersedia; pencarian dibatalkan tanpa fallback layar penuh."
            ) from exc
    try:
        scan_options = {"root_handle": pinned_handle} if pinned_handle is not None else {}
        candidates, stats = inspect_ui_under_cursor(
            None, enabled=True, max_nodes=240, max_depth=7, max_results=240,
            **scan_options
        )
        ui_matches = rank_ui_matches(candidates, query)
    except UIAccessibilityError:
        # UI Automation may be unsupported by the target; explicit approval
        # included OCR fallback. Never expose COM exception details.
        uia_available = False
        ui_matches = []
    finally:
        uia_seconds = time.perf_counter() - ui_started

    try:
        from PIL import ImageGrab
    except ImportError as exc:
        raise UnifiedScreenSearchError("Pillow belum tersedia.") from exc

    try:
        capture_started = time.perf_counter()
        with ImageGrab.grab(all_screens=False) as image:
            capture_seconds = time.perf_counter() - capture_started
            if image.width <= 0 or image.height <= 0 or image.width * image.height > 20_000_000:
                raise UnifiedScreenSearchError("Resolusi screenshot tidak valid.")
            region = (0, 0, image.width, image.height)
            if scope == "window":
                from satou.tools.window_ocr_region import (
                    WindowRegionError, clip_element_to_region,
                    primary_window_region,
                )
                # UIA labels were collected before the screenshot. If the
                # pinned window moved/resized meanwhile, those rectangles
                # cannot be trusted against frozen screenshot pixels.
                # Read the same HWND again (never resample the cursor).
                try:
                    latest_rect = window_rect_under_cursor(root_handle=pinned_handle)
                except WindowRegionError as exc:
                    raise UnifiedScreenSearchError(
                        "Jendela target berubah atau tidak tersedia; ulangi pencarian."
                    ) from exc
                if latest_rect != window_rect:
                    raise UnifiedScreenSearchError(
                        "Jendela target berpindah atau berubah ukuran; ulangi pencarian."
                    )
                try:
                    region = primary_window_region(window_rect, image.width, image.height)
                except WindowRegionError as exc:
                    raise UnifiedScreenSearchError(
                        "Jendela target tidak cukup terlihat; tidak menjalankan OCR layar penuh."
                    ) from exc
                scoped_hits = [
                    clipped for e in ui_matches
                    if (clipped := clip_element_to_region(e, region)) is not None
                ]
            else:
                scoped_hits = ui_matches
            visible = visible_primary_boxes(scoped_hits, image.width, image.height)
            if visible and mode == "fallback":
                processing_seconds = time.perf_counter() - started
                if show_preview:
                    preview_started = time.perf_counter()
                    try:
                        show_ui_preview(image, visible)
                    finally:
                        preview_seconds = time.perf_counter() - preview_started
                return UnifiedSearchResult(
                    "uia", visible, int(stats["nodes"]), bool(stats["truncated"]),
                    0.0, round(time.perf_counter() - started, 2), uia_available,
                    round(uia_seconds, 3), round(capture_seconds, 3),
                    round(preview_seconds, 3), round(processing_seconds, 3),
                    scope, region
                )

            # Fallback without UIA hit, or combined mode regardless of UIA.
            # In window mode OCR boxes are local to crop and offset below.
            from satou.tools.screen_find_text import (
                ScreenSearchError, ocr_search_image,
            )
            try:
                if scope == "window":
                    with image.crop(region) as cropped:
                        text_hits, seconds = ocr_search_image(cropped, query, psm=11)
                else:
                    text_hits, seconds = ocr_search_image(image, query, psm=11)
            except ScreenSearchError as exc:
                if not visible:
                    raise UnifiedScreenSearchError(
                        "OCR lokal tidak dapat menyelesaikan pencarian."
                    ) from exc
                # In combined mode retain verified UIA positions if OCR fails.
                text_hits, seconds = [], 0.0
            xoff, yoff = region[0], region[1]
            ocr_elements = [
                UIElement(
                    "ocr", query,
                    (hit.box[0] + xoff, hit.box[1] + yoff,
                     hit.box[2] + xoff, hit.box[3] + yoff),
                )
                for hit in text_hits
            ]
            visible_ocr = visible_primary_boxes(ocr_elements, image.width, image.height)
            combined = (
                merge_visible_matches(visible, visible_ocr)
                if mode == "combined" else visible_ocr
            )
            source = "hybrid" if mode == "combined" else "ocr"
            processing_seconds = time.perf_counter() - started
            if show_preview and combined:
                preview_started = time.perf_counter()
                try:
                    show_ui_preview(image, combined)
                finally:
                    preview_seconds = time.perf_counter() - preview_started
            return UnifiedSearchResult(
                source, combined, int(stats["nodes"]), bool(stats["truncated"]),
                round(seconds, 2), round(time.perf_counter() - started, 2),
                uia_available,
                round(uia_seconds, 3), round(capture_seconds, 3),
                round(preview_seconds, 3), round(processing_seconds, 3),
                scope, region
            )
    except (OSError, ValueError) as exc:
        raise UnifiedScreenSearchError("Tidak dapat membaca layar utama.") from exc
    except UIAccessibilityError as exc:
        raise UnifiedScreenSearchError("Tidak dapat menampilkan preview.") from exc
