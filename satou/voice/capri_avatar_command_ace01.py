"""ACE-01: exact reviewed avatar command grammar; no provider or tools."""
from __future__ import annotations

ALIASES = {
    "bantuan avatar": "help",
    "perintah avatar": "help",
    "avatar commands": "help",
    "status avatar": "status",
    "mode apa": "status",
    "avatar status": "status",
    "hentikan aksi avatar": "stop",
    "stop avatar": "stop",
    "berhenti bergerak": "stop",
    "jadi body": "body",
    "mode body": "body",
    "jadi avatar penuh": "body",
    "kembali jadi body": "body",
    "jadi face": "face",
    "mode face": "face",
    "mode wajah": "face",
    "jadi floating face": "face",
    "rasuki jendela ini": "possess",
    "masuk ke jendela ini": "possess",
    "pilih jendela": "possess",
    "keluar dari jendela": "release",
    "lepas possession": "release",
    "lepaskan jendela": "release",
    "berdiri": "idle",
    "kembali normal": "idle",
    "idle": "idle",
    "menari": "dance",
    "coba menari": "dance",
    "dance": "dance",
    "tidur": "sleep",
    "tidur dulu": "sleep",
    "sleep": "sleep",
    "bangun": "wake",
    "wake": "wake",
    "glitch": "glitch",
    "efek glitch": "glitch",
    "lompat": "hop",
    "lompat sekali": "hop",
    "hop": "hop",
    "hadap kiri": "face-left",
    "hadap ke kiri": "face-left",
    "hadap kanan": "face-right",
    "hadap ke kanan": "face-right",
    "naik": "up",
    "naik sedikit": "up",
    "turun": "down",
    "turun sedikit": "down",
    "duduk di taskbar": "perch-taskbar",
    "berbaring di taskbar": "lay-taskbar",
    "duduk di jendela acak": "perch-window",
    "berbaring di jendela acak": "lay-window",
    "teleport acak": "teleport",
    "pindah acak": "teleport",
}
ACTIONS = frozenset(ALIASES.values())


def recognize(text: str) -> str | None:
    if not isinstance(text, str) or not text.strip() or len(text) > 160:
        return None
    if any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in text):
        return None
    value = text.strip().lower()
    if not (value.startswith("capri,") or value.startswith("capri ")):
        return None
    return ALIASES.get(value[6:].strip().rstrip(".").strip())
