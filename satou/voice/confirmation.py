"""Conservative voice transcript confirmation gate.

No heuristic can determine with certainty whether STT words are correct.
This gate only holds *suspect* phrases; clear phrases keep the fast path.
A pending transcript is never forwarded to the assistant until confirmed.
"""
from __future__ import annotations

import re


def needs_confirmation(text: str, logprob: float | None, *,
                       enabled: bool = True, threshold: float = -0.85) -> bool:
    """Ask user about uncertain speech instead of guessing its intent.

    logprob is Whisper's mean token log probability, not a calibrated
    probability of correct transcription.
    """
    if not enabled or not text.strip():
        return False
    if logprob is not None and logprob <= threshold:
        return True
    # Very unusual mixed numeric-letter token on a marginal transcript:
    # e.g. "3.4R" in a sentence. Do not intercept ordinary software versions
    # like "Python 3.12" or known abbreviations in high-confidence speech.
    unusual = bool(re.search(r"\b\d+(?:\.\d+)?[A-Za-z]{1,3}\b", text))
    return unusual and logprob is not None and logprob <= -0.65


def confirmation_prompt(text: str) -> str:
    """Show full transcript for review; never treat this text as a command."""
    preview = " ".join(text.split())
    if len(preview) > 200:
        preview = preview[:197].rstrip() + "..."
    return (
        f'Aku menangkap: "{preview}". Apakah benar? '
        "Tekan F8 untuk mengonfirmasi, F9 untuk merekam ulang, "
        "atau ESC untuk membatalkan."
    )
