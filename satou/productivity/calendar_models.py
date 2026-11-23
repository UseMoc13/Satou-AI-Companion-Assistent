"""Calendar values and explicit local-time conversion."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from typing import Sequence
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_ZONE_OFFSETS = {"UTC": 0, "WIB": 7, "WITA": 8, "WIT": 9}


def resolve_zone(name: str) -> tzinfo:
    if type(name) is not str or not name:
        raise ValueError("Tentukan zona waktu acara.")
    if name in _ZONE_OFFSETS:
        return timezone(timedelta(hours=_ZONE_OFFSETS[name]), name)
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError("Zona waktu tidak tersedia. Tentukan WIB, WITA, WIT, UTC, atau zona IANA yang terpasang.") from exc


def local_to_utc(wall: datetime, zone: tzinfo) -> datetime:
    if not isinstance(wall, datetime) or wall.tzinfo is not None:
        raise ValueError("Gunakan tanggal dan jam lokal bersama zona waktu acara.")
    candidates = set()
    for fold in (0, 1):
        instant = wall.replace(tzinfo=zone, fold=fold).astimezone(timezone.utc)
        if instant.astimezone(zone).replace(tzinfo=None) == wall:
            candidates.add(instant)
    if len(candidates) != 1:
        raise ValueError("Jam lokal ambigu atau tidak tersedia pada perubahan zona waktu.")
    return candidates.pop()


@dataclass(frozen=True)
class EventDraft:
    title: str
    start_utc: datetime
    end_utc: datetime
    zone: str
    description: str = ""

    def __post_init__(self):
        if type(self.title) is not str or not 1 <= len(self.title.strip()) <= 120 or "\x00" in self.title:
            raise ValueError("Judul acara harus berisi 1–120 karakter.")
        if type(self.description) is not str or len(self.description) > 4000 or "\x00" in self.description:
            raise ValueError("Deskripsi acara maksimal 4.000 karakter.")
        if any(not isinstance(value, datetime) or value.tzinfo is not timezone.utc
               for value in (self.start_utc, self.end_utc)) or self.end_utc <= self.start_utc:
            raise ValueError("Waktu selesai harus melewati waktu mulai.")
        resolve_zone(self.zone)
        object.__setattr__(self, "title", self.title.strip())

    @classmethod
    def from_local(cls, title: str, start: datetime, *, zone: str,
                   end: datetime | None = None, duration: timedelta | None = None,
                   description: str = "") -> EventDraft:
        if (end is None) == (duration is None):
            raise ValueError("Tentukan waktu selesai atau durasi.")
        tz = resolve_zone(zone)
        start_utc = local_to_utc(start, tz)
        if duration is not None:
            if not isinstance(duration, timedelta) or duration <= timedelta(0):
                raise ValueError("Durasi harus lebih dari nol.")
            end_utc = start_utc + duration
        else:
            end_utc = local_to_utc(end, tz)
        return cls(title, start_utc, end_utc, zone, description)

    @property
    def local_start(self) -> datetime:
        return self.start_utc.astimezone(resolve_zone(self.zone))

    @property
    def local_end(self) -> datetime:
        return self.end_utc.astimezone(resolve_zone(self.zone))


@dataclass(frozen=True)
class CalendarEvent:
    event_id: str
    details: EventDraft
    revision: int


@dataclass(frozen=True)
class ScheduleActivity:
    title: str
    start: time
    duration: timedelta | None = None


def plan_schedule(day: date, activities: Sequence[ScheduleActivity], *, zone: str) -> tuple[EventDraft, ...]:
    """Plan one day's explicit start times. Gaps remain free."""
    drafts = []
    for index, activity in enumerate(activities):
        start = datetime.combine(day, activity.start)
        if activity.duration is not None:
            draft = EventDraft.from_local(activity.title, start, zone=zone, duration=activity.duration)
        elif index + 1 < len(activities):
            end = datetime.combine(day, activities[index + 1].start)
            draft = EventDraft.from_local(activity.title, start, zone=zone, end=end)
        else:
            raise ValueError("Tentukan durasi aktivitas terakhir.")
        if drafts and draft.start_utc < drafts[-1].end_utc:
            raise ValueError("Waktu aktivitas bertabrakan atau tidak berurutan.")
        drafts.append(draft)
    return tuple(drafts)
