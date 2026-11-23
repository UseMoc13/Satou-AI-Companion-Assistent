"""Local, read-only desktop clock intent.

Only unambiguous standalone time/date questions are intercepted. Longer
questions remain with the assistant. No network requests or shell commands.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
import re


_CLOCK = re.compile(
    r"^(?:(?:sekarang|saat ini)[, ]*)?(?:jam (?:berapa|terapa)(?: (?:sekarang|saat ini))?|"
    r"sekarang jam berapa|pukul berapa (?:sekarang|saat ini)?|"
    r"berapa jam sekarang)(?:\s+ya)?(?:[?!. ]*)$",
    re.IGNORECASE,
)
_DATE = re.compile(
    r"^(?:hari ini (?:tanggal|hari) berapa|tanggal berapa (?:hari ini|sekarang)?|"
    r"sekarang tanggal berapa|hari apa (?:sekarang|hari ini)?)(?:[?!. ]*)$",
    re.IGNORECASE,
)
_RELATIVE_DATE = re.compile(
    r"^(?:(kemarin|besok|lusa) (?:hari apa|hari berapa|tanggal berapa)|"
    r"(?:hari apa|tanggal berapa) (kemarin|besok|lusa))(?:\s+ya)?[?!. ]*$",
    re.IGNORECASE,
)
_DAY_OFFSET = {"kemarin": -1, "besok": 1, "lusa": 2}
_DAYS = ("Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu")
_MONTHS = ("Januari", "Februari", "Maret", "April", "Mei", "Juni",
           "Juli", "Agustus", "September", "Oktober", "November", "Desember")


def format_local_date(day: date) -> str:
    return f"{_DAYS[day.weekday()]}, {day.day} {_MONTHS[day.month - 1]} {day.year}"


def local_clock_reply(text: str, now: datetime | None = None) -> str | None:
    """Use the computer's actual local time, never the language model.

    Does not claim a particular time zone because the computer's time zone
    could be configured differently from the user's location.
    """
    phrase = " ".join(text.strip().split())
    clock = _CLOCK.fullmatch(phrase)
    relative = _RELATIVE_DATE.fullmatch(phrase)
    if not (clock or relative or _DATE.fullmatch(phrase)):
        return None
    current = now if now is not None else datetime.now().astimezone()
    if clock:
        return f"Menurut jam komputer ini, sekarang pukul {current:%H:%M}."
    label = (relative[1] or relative[2]).casefold() if relative else "hari ini"
    day = current.date() + timedelta(days=_DAY_OFFSET.get(label, 0))
    return f"Menurut kalender komputer ini, {label} {format_local_date(day)}."
