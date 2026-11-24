"""Deterministic Indonesian Workspace routing. An intent is never approval."""
from datetime import datetime
import re

_CATEGORIES = {
    "agenda": "calendar", "kalender": "calendar", "catatan": "notes",
    "tugas": "todo", "pengingat": "reminders",
}
_OPEN = re.compile(r"(?:buka|tampilkan|lihat) (agenda|kalender|catatan|tugas|pengingat)[.!]?", re.I)
_CREATE = re.compile(
    r"(?:tolong )?(?:buat|tambah|tambahkan) (agenda|catatan|tugas|pengingat) (.{1,240})",
    re.I,
)
_CLOCK = r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}"
_TIMED = {
    "calendar": re.compile(rf"(.+?) pada ({_CLOCK}) sampai ({_CLOCK})", re.I),
    "reminders": re.compile(rf"(.+?) pada ({_CLOCK})", re.I),
}


def workspace_intent(text):
    text = text.strip()
    if match := _OPEN.fullmatch(text):
        return {"action": "open", "category": _CATEGORIES[match[1].lower()]}
    match = _CREATE.fullmatch(text)
    if not match:
        return None
    category = _CATEGORIES[match[1].lower()]
    fields = {}
    title = match[2].strip()
    if category in _TIMED:
        match = _TIMED[category].fullmatch(title)
        if not match:
            return {"action": "help", "category": category}
        title = match[1]
        keys = ("start_utc", "end_utc") if category == "calendar" else ("trigger_utc",)
        fields.update(zip(keys, match.groups()[1:]))
        try:
            for value in fields.values():
                datetime.strptime(value, "%Y-%m-%d %H:%M")
        except ValueError:
            return {"action": "help", "category": category}
    if (not 1 <= len(title) <= 120 or any(ord(char) < 32 for char in title)
            or re.search(r"\b(?:lalu|kemudian|sekaligus|dan (?:hapus|ubah|buat|tambah|jalankan))\b",
                         title, re.I)):
        return {"action": "help", "category": category}
    return {"action": "create", "category": category, "id": "", "revision": 0,
            "fields": {"title": title, **fields}}

