"""Local, read-only desktop clock intent.

Only unambiguous standalone time/date questions are intercepted. Longer
questions remain with the assistant. No network requests or shell commands.
"""
from __future__ import annotations

from datetime import datetime
import re


_CLOCK = re.compile(
    r"^(?:(?:sekarang|saat ini)[, ]*)?(?:jam (?:berapa|terapa)(?: (?:sekarang|saat ini))?|"
    r"sekarang jam berapa|pukul berapa (?:sekarang|saat ini)?|"
    r"berapa jam sekarang)(?:\\s+ya)?(?:[?!. ]*)$",
    re.IGNORECASE,
)
_DATE = re.compile(
    r"^(?:hari ini (?:tanggal|hari) berapa|tanggal berapa (?:hari ini|sekarang)?|"
    r"sekarang tanggal berapa|hari apa (?:sekarang|hari ini)?)(?:[?!. ]*)$",
    re.IGNORECASE,
)
_DAYS = ("Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu")
_MONTHS = ("Januari", "Februari", "Maret", "April", "Mei", "Juni",
           "Juli", "Agustus", "September", "Oktober", "November", "Desember")


def local_clock_reply(text: str, now: datetime | None = None) -> str | None:
    """Use the computer's actual local time, never the language model.

    Does not claim a particular time zone because the computer's time zone
    could be configured differently from the user's location.
    """
    phrase = " ".join(text.strip().split())
    if not (_CLOCK.fullmatch(phrase) or _DATE.fullmatch(phrase)):
        return None
    current = now if now is not None else datetime.now().astimezone()
    if _CLOCK.fullmatch(phrase):
        return f"Menurut jam komputer ini, sekarang pukul {current:%H:%M}."
    return (
        f"Menurut kalender komputer ini, hari ini "
        f"{_DAYS[current.weekday()]}, {current.day} "
        f"{_MONTHS[current.month - 1]} {current.year}."
    )
