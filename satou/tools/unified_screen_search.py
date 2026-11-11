"""S9 v1.3 — explicit, local, read-only unified UIA/OCR screen search.

One caller-provided uppercase YA authorizes one UIA inventory of the window
beneath the cursor and, if needed, one primary-monitor screenshot. OCR is
strictly fallback when *no visible UIA match* exists. No uploads, file writes,
clicks, typing, stored transcript, or model calls.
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
    source: str  # 'uia' or 'ocr'; never infer OCR from UIA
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


def unified_screen_search(query: str, *, ui_enabled: bool,
                          capture_enabled: bool, ocr_enabled: bool,
                          show_preview: bool = True) -> UnifiedSearchResult:
    """Use UIA for accessible labels, otherwise OCR of one frozen screenshot.

    UIA is collected before capture. Screenshot is required even for UIA
    matches when a preview is requested; it stays in RAM. OCR is not invoked
    when UIA has a visible hit. The user must consent to both before calling.
    """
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
    try:
        candidates, stats = inspect_ui_under_cursor(
            None, enabled=True, max_nodes=240, max_depth=7, max_results=240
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
            visible = visible_primary_boxes(ui_matches, image.width, image.height)
            if visible:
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
                    round(preview_seconds, 3), round(processing_seconds, 3)
                )

            # No visible UIA result: OCR the same frozen image. Reuse the
            # existing Tesseract TSV parsing and coordinates (1× primary).
            from satou.tools.screen_find_text import (
                ScreenSearchError, ocr_search_image,
            )
            try:
                text_hits, seconds = ocr_search_image(image, query, psm=11)
            except ScreenSearchError as exc:
                raise UnifiedScreenSearchError(
                    "OCR lokal tidak dapat menyelesaikan pencarian."
                ) from exc
            ocr_elements = [
                UIElement("ocr", query, hit.box) for hit in text_hits
            ]
            visible_ocr = visible_primary_boxes(ocr_elements, image.width, image.height)
            processing_seconds = time.perf_counter() - started
            if show_preview and visible_ocr:
                preview_started = time.perf_counter()
                try:
                    show_ui_preview(image, visible_ocr)
                finally:
                    preview_seconds = time.perf_counter() - preview_started
            return UnifiedSearchResult(
                "ocr", visible_ocr, int(stats["nodes"]), bool(stats["truncated"]),
                round(seconds, 2), round(time.perf_counter() - started, 2),
                uia_available,
                round(uia_seconds, 3), round(capture_seconds, 3),
                round(preview_seconds, 3), round(processing_seconds, 3)
            )
    except (OSError, ValueError) as exc:
        raise UnifiedScreenSearchError("Tidak dapat membaca layar utama.") from exc
    except UIAccessibilityError as exc:
        raise UnifiedScreenSearchError("Tidak dapat menampilkan preview.") from exc
