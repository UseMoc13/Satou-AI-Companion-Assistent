"""S6c terminal-only transcript correction.

This intentionally has no desktop GUI. A visual subtitle editor belongs to a
future avatar/model-visual milestone, not this terminal voice workflow.
"""
from __future__ import annotations


def validate_edited_transcript(value: object, *, limit: int = 3000) -> str | None:
    """Normalize a replacement chat utterance, or reject invalid input."""
    if not isinstance(value, str):
        return None
    clean = " ".join(value.split())
    if not clean or len(clean) > limit or any(ord(c) < 32 or ord(c) == 127 for c in clean):
        return None
    return clean


def edit_pending_transcript(initial: str) -> str | None:
    """Ask for a complete replacement line in the existing voice terminal.

    Empty input or EOF cancels without changing the pending transcript.
    Confirmation with F8 is still required after this returns. Avoid hiding
    unexpected errors and do not treat typed text as a CLI command.
    """
    print("\n[Satou] Mode koreksi F7 (terminal).")
    print(f"[Satou] Transkrip saat ini: {initial}")
    print("[Satou] Ketik ulang SELURUH kalimat yang benar lalu Enter.")
    print("[Satou] Enter tanpa mengetik = batal. Ctrl+C = keluar voice mode.")
    try:
        text = input("Koreksi > ")
    except EOFError:
        return None
    if not text.strip():
        return None
    corrected = validate_edited_transcript(text)
    if corrected is None:
        print("[Satou] Koreksi ditolak: masukkan 1–3000 karakter yang valid.")
    return corrected
