"""Bounded, read-only date and duration calculations for Indonesian chat."""
from datetime import date, datetime, timedelta
from fractions import Fraction
import re

from satou.tools.arithmetic import parse_number
from satou.tools.clock import format_local_date


_DURATION = re.compile(
    r"(?:(?P<hours>[a-z0-9 ]+?) jam(?: (?:dan )?(?P<minutes>[a-z0-9 ]+?) menit)?"
    r"|(?P<only_minutes>[a-z0-9 ]+?) menit)"
)
_FINISH = re.compile(
    r"(?:kalau |jika |bila )?mulai (?:jam|pukul) (?P<hour>[0-9]{1,2})"
    r"(?:[.:](?P<minute>[0-9]{2}))?(?: (?P<part>pagi|siang|sore|malam))?"
    r"(?: (?:dan )?(?:kerja|bekerja|belajar|istirahat))?(?: selama)? "
    r"(?P<duration>[^,]+?),? (?:selesai|berakhir)(?:nya)? (?:jam berapa|pukul berapa|kapan)"
)
_DURATION_MATH = re.compile(
    r"(?:berapa |hitung )?(.+ (?:jam|menit)) (tambah|ditambah|kurang|dikurangi|[+-]) (.+ (?:jam|menit))"
)
_DATE_LITERAL = r"(?:[0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{1,2}/[0-9]{1,2}/[0-9]{4})"
_DATE_DIFF = re.compile(rf"(?:berapa )?selisih (?:hari|tanggal)(?: antara)? ({_DATE_LITERAL}) (?:dan|ke) ({_DATE_LITERAL})")
_WEEKDAY = re.compile(rf"(?:hari apa(?: tanggal)? ({_DATE_LITERAL})|tanggal ({_DATE_LITERAL}) hari apa)")
_DATE_OFFSET = re.compile(r"(?:tanggal berapa|hari apa) ([a-z0-9 ]+) hari (lagi|yang lalu)")
_NEXT_HOLIDAY = re.compile(r"(?:kapan )?libur nasional(?: indonesia)? (?:berikutnya|selanjutnya|terdekat)(?: kapan)?")
_ZONES = {"wib": 7, "wita": 8, "wit": 9}
_ZONE_CONVERSION = re.compile(r"(?:jam |pukul )?([0-9]{1,2})[.:]([0-9]{2}) (wib|wita|wit) (?:ke|berapa di) (wib|wita|wit)")
_UNIT_GROUPS = (
    {"detik": 1, "menit": 60, "jam": 3600, "hari": 86400},
    {"mm": 1, "cm": 10, "m": 1000, "km": 1_000_000},
    {"g": 1, "kg": 1000},
)
_UNITS = "|".join(unit for group in _UNIT_GROUPS for unit in group)
_CONVERSION = re.compile(rf"(?:konversi )?([a-z0-9 ,.]+?) ({_UNITS}) (?:ke|berapa) ({_UNITS})")


def _duration_minutes(text: str) -> int | None:
    match = _DURATION.fullmatch(text)
    if not match:
        return None
    hours = parse_number(match["hours"] or "0")
    minutes = parse_number(match["minutes"] or match["only_minutes"] or "0")
    if hours is None or minutes is None:
        return None
    return hours * 60 + minutes


def _format_duration(minutes: int) -> str:
    hours, remainder = divmod(abs(minutes), 60)
    parts = [f"{hours} jam"] if hours else []
    if remainder or not parts:
        parts.append(f"{remainder} menit")
    return ("minus " if minutes < 0 else "") + " ".join(parts)


def _format_finish(match: re.Match[str]) -> str | None:
    duration = _duration_minutes(match["duration"])
    if duration is None:
        return None
    hour = int(match["hour"])
    minute = int(match["minute"] or "0")
    part = match["part"]
    if hour > 23 or minute > 59 or (part and not 1 <= hour <= 12):
        return "Jam mulai belum valid. Gunakan jam seperti 09:00 atau 14:30."
    if part is None and match["minute"] is None and 1 <= hour <= 12:
        morning = hour % 12
        return f"Maksudmu pukul {morning:02d}:00 atau {morning + 12:02d}:00?"
    if part:
        if part == "siang" and hour in {12, 1, 2, 3, 4, 5}:
            hour = hour % 12 + 12
        elif part == "sore" and 3 <= hour <= 6:
            hour += 12
        elif part == "malam":
            hour = hour % 12 + (12 if 6 <= hour <= 11 else 0)
        elif part != "pagi" or hour == 12:
            return "Jam mulai dan penanda waktunya kurang jelas. Gunakan format 24 jam, misalnya 14:00."
    days, finish = divmod(hour * 60 + minute + duration, 1440)
    suffix = f", {days} hari setelah mulai" if days else ""
    return f"Selesai pukul {finish // 60:02d}:{finish % 60:02d}{suffix}."


def _parse_date(text: str) -> date:
    if "/" in text:
        day, month, year = map(int, text.split("/"))
        return date(year, month, day)
    return date.fromisoformat(text)


def _quantity(text: str) -> Fraction | None:
    if re.fullmatch(r"[0-9]{1,7}(?:[.,][0-9]{1,3})?", text):
        return Fraction(text.replace(",", "."))
    number = parse_number(text)
    return None if number is None else Fraction(number)


def local_time_math_reply(text: str, now: datetime | None = None) -> str | None:
    """Calculate explicit requests, leaving general conversation to the caller."""
    if len(text) > 240 or "\n" in text or "\r" in text:
        return None
    phrase = " ".join(text.casefold().split()).rstrip("?!.")
    if _NEXT_HOLIDAY.fullmatch(phrase):
        return "Belum ada data resmi hari libur nasional Indonesia yang terverifikasi di kalender lokal."
    if match := _FINISH.fullmatch(phrase):
        return _format_finish(match)
    if match := _DURATION_MATH.fullmatch(phrase):
        left, right = _duration_minutes(match[1]), _duration_minutes(match[3])
        if left is None or right is None:
            return None
        total = left + right if match[2] in {"tambah", "ditambah", "+"} else left - right
        return f"Hasilnya {_format_duration(total)}."
    try:
        if match := _DATE_DIFF.fullmatch(phrase):
            days = abs((_parse_date(match[2]) - _parse_date(match[1])).days)
            return f"Selisihnya {days} hari."
        if match := _WEEKDAY.fullmatch(phrase):
            return f"Tanggal itu jatuh pada {format_local_date(_parse_date(match[1] or match[2]))}."
        if match := _DATE_OFFSET.fullmatch(phrase):
            days = parse_number(match[1])
            if days is None:
                return None
            current = now if now is not None else datetime.now().astimezone()
            offset = days if match[2] == "lagi" else -days
            return f"Menurut kalender komputer ini, tanggalnya {format_local_date(current.date() + timedelta(days=offset))}."
    except (ValueError, OverflowError):
        return "Tanggal tersebut tidak valid. Gunakan format DD/MM/YYYY atau YYYY-MM-DD."
    if match := _ZONE_CONVERSION.fullmatch(phrase):
        hour, minute = int(match[1]), int(match[2])
        if hour > 23 or minute > 59:
            return "Gunakan jam yang valid dalam format 24 jam."
        day, converted = divmod(hour + _ZONES[match[4]] - _ZONES[match[3]], 24)
        suffix = {-1: ", hari sebelumnya", 0: "", 1: ", hari berikutnya"}[day]
        return f"{hour:02d}:{minute:02d} {match[3].upper()} sama dengan {converted:02d}:{minute:02d} {match[4].upper()}{suffix}."
    if match := _CONVERSION.fullmatch(phrase):
        quantity = _quantity(match[1])
        if quantity is None:
            return None
        source, target = match[2], match[3]
        for group in _UNIT_GROUPS:
            if source in group and target in group:
                result = quantity * group[source] / group[target]
                decimal = f"{float(result):.6f}".rstrip("0").rstrip(".")
                formatted = decimal.replace(".", ",") if Fraction(decimal) == result else str(result)
                return f"Hasilnya {formatted} {target}."
        return "Kedua satuan mengukur hal yang berbeda."
    return None
