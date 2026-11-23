"""Source-grounded banner dates from labelled web search excerpts.

Only dates and names in an explicit region/date source row are reported.
Do not infer operator rarity, roster membership or Global schedule from CN.
No network traffic, model calls, or raw page fetching.
"""
from __future__ import annotations

import calendar
import re
from datetime import date

_BANNER = re.compile(r"\b(?:banner|headhunting|gacha)\b", re.I)
_SCHEDULE = re.compile(
    r"\b(?:berikutnya|selanjutnya|jadwal|schedule|upcoming|kapan|bulan|"
    r"januari|februari|maret|april|mei|juni|juli|agustus|september|oktober|"
    r"november|desember|20\d{2})\b", re.I,
)
_MONTH_NAMES = (
    "januari", "februari", "maret", "april", "mei", "juni",
    "juli", "agustus", "september", "oktober", "november", "desember",
)
_MONTHS = {name: index for index, name in enumerate(_MONTH_NAMES, 1)}
_MONTH_YEAR = re.compile(
    r"\b(?:bulan\s+)?(januari|februari|maret|april|mei|juni|juli|agustus|"
    r"september|oktober|november|desember)\s+(20\d{2})\b", re.I,
)
_RANGE = re.compile(
    r"\b(?P<region>CN|Global|EN|JP)\s+date\s*:\s*"
    r"(?P<start>20\d{2}[/.-]\d{1,2}[/.-]\d{1,2})\s*[-–—]\s*"
    r"(?P<end>20\d{2}[/.-]\d{1,2}[/.-]\d{1,2})\b", re.I,
)
_TITLE = re.compile(r"\[[^\]]{2,60}\]\s*([^|\n]{3,130})")
_REGION = re.compile(r"\b(?:CN|Global|EN|JP)\b", re.I)


def is_banner_schedule(question: str) -> bool:
    return bool(isinstance(question, str) and _BANNER.search(question) and _SCHEDULE.search(question))


def _date(value: str) -> date | None:
    try:
        year, month, day = map(int, re.split(r"[/.-]", value))
        if not 2020 <= year <= 2100:
            return None
        return date(year, month, day)
    except (ValueError, TypeError):
        return None


def _date_range(start: date, end: date) -> str:
    first = f"{start.day} {_MONTH_NAMES[start.month - 1].capitalize()}"
    second = f"{end.day} {_MONTH_NAMES[end.month - 1].capitalize()} {end.year}"
    return f"{first}–{second}" if start.year == end.year else f"{first} {start.year}–{second}"


def banner_schedule_reply(question: str, results: list) -> str | None:
    """Read only labelled region/date intervals, otherwise say uncertain.

    None signals a non-schedule question which may use regular Qwen research.
    """
    if not is_banner_schedule(question):
        return None

    requested = _MONTH_YEAR.search(question)
    requested_start = requested_end = None
    if requested:
        month = _MONTHS[requested.group(1).casefold()]
        year = int(requested.group(2))
        requested_start = date(year, month, 1)
        requested_end = date(year, month, calendar.monthrange(year, month)[1])

    regions = {region.upper() for region in _REGION.findall(question)}
    entries = []
    seen = set()
    for number, row in enumerate(results[:5], 1):
        excerpt = str(row.snippet)[:2000]
        for match in _RANGE.finditer(excerpt):
            region = match.group("region").upper()
            if regions and region not in regions:
                continue
            start = _date(match.group("start"))
            end = _date(match.group("end"))
            if start is None or end is None or end < start or (end - start).days > 180:
                continue
            if requested_start and not (start <= requested_end and end >= requested_start):
                continue
            prefix = excerpt[excerpt.rfind("|", 0, match.start()) + 1:match.start()]
            title = _TITLE.search(prefix)
            if not title:
                continue
            name = re.split(
                r"\s+" + re.escape(region) + r"\s+",
                title.group(1), maxsplit=1, flags=re.I,
            )[0].strip()
            if not 3 <= len(name) <= 75:
                continue
            # Emit a bounded, sanitized label only: no text interpreted as instructions.
            name = re.sub(r"[^\w\s#'&():.\-]", "", name).strip()
            if not name:
                continue
            key = (name.casefold(), region, start, end)
            if key not in seen:
                seen.add(key)
                entries.append((start, end, name, region, number))

    if not entries:
        server = " (server Global)" if regions == {"GLOBAL"} else ""
        return (
            "Dari cuplikan hasil pencarian yang tersedia, aku belum dapat "
            f"memastikan jadwal banner yang dimaksud{server}. "
            "Periksa daftar sumber untuk memverifikasi tanggal dan operator."
        )

    entries.sort(key=lambda item: (item[0], item[1], item[2]))
    lines = ["Jadwal banner yang tertulis secara eksplisit dalam cuplikan sumber:"]
    for start, end, name, region, number in entries[:5]:
        server = {"CN": "CN (Tiongkok)", "GLOBAL": "Global"}.get(region, region)
        lines.append(f"- {name} — server {server}, {_date_range(start, end)} [{number}].")
    if all(region == "CN" for _, _, _, region, _ in entries):
        lines.append(
            "Ini jadwal server CN; tanggal banner server Global belum dapat "
            "dipastikan dari cuplikan tersebut."
        )
    lines.append(
        "Daftar operator belum aku pastikan karena cuplikan tidak memisahkan "
        "nama dan kelangkaannya dengan jelas. Periksa halaman sumber "
        "untuk konfirmasi terbaru."
    )
    return "\n".join(lines)
