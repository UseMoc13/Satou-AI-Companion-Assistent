"""E5g-d1: printable, bounded terminal-only preview for ESC-interrupted voice replies.

This does not write response text, repair partial answers, call any model, or
change the voice pipeline's cancellation and history-commit semantics.
"""
from __future__ import annotations

import unicodedata

MAX_INTERRUPTED_DISPLAY_CHARS = 4000
MAX_INTERRUPTED_SCAN_CHARS = 8000


def interrupted_reply_line(answer: object, *, generation_complete: bool,
                           assistant_name: str = "Satou") -> str | None:
    """Format only already-emitted model text; never invent missing output."""
    if type(answer) is not str or not answer:
        return None
    # The model may emit terminal controls or Unicode directional format
    # characters. Never interpret these when showing an interrupted reply.
    # Restrict the scan and output to bounded amounts of text.
    prepared = []
    for ch in answer[:MAX_INTERRUPTED_SCAN_CHARS]:
        if ch == "\n":
            prepared.append(ch)
        elif ch == "\t":
            prepared.append(" ")
        elif unicodedata.category(ch).startswith("C"):
            continue
        elif unicodedata.category(ch) in {"Zl", "Zp"}:
            prepared.append(" ")
        else:
            prepared.append(ch)
    cleaned = "".join(prepared).strip()
    if not cleaned:
        return None
    shortened = len(cleaned) > MAX_INTERRUPTED_DISPLAY_CHARS or (
        len(answer) > MAX_INTERRUPTED_SCAN_CHARS
    )
    if shortened:
        cleaned = cleaned[:MAX_INTERRUPTED_DISPLAY_CHARS].rstrip() + "… [tampilan dipotong]"
    safe_name = "".join(
        ch for ch in str(assistant_name)[:40]
        if not unicodedata.category(ch).startswith("C")
    ).strip() or "Satou"
    status = ("teks lengkap; audio dihentikan" if generation_complete else
              "teks parsial; respons dibatalkan")
    return f"\n{safe_name} [{status}] > {cleaned}"
