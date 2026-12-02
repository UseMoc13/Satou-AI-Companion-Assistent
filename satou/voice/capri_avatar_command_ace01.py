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


# ACE-02 extends, rather than loosens, the exact single-command recognizer.
import re

_BODY = ACTIONS - {"help", "status", "stop", "body", "face", "possess", "release"}
_TARGETS = {"duduk di jendela ini": "perch-target", "perch-target": "perch-target",
            "berbaring di jendela ini": "lay-target", "lay-target": "lay-target",
            "dekat mouse": "cursor", "sini dekat mouse": "cursor", "cursor": "cursor"}
_TIMED = {"dance", "sleep"}
_COUNTS = {"satu": 1, "dua": 2, "tiga": 3, "empat": 4, "lima": 5}


def valid_action(action: str) -> bool:
    if not isinstance(action, str):
        return False
    if action in ACTIONS or action in FACE_ACTIONS or valid_possession(action):
        return True
    if not action.startswith("plan:") or len(action) > 256:
        return False
    parts = action[5:].split(";")
    if not 1 <= len(parts) <= 8:
        return False
    for part in parts:
        match = re.fullmatch(r"([a-z-]+),([0-9]{1,2})", part)
        if not match:
            return False
        name, raw = match.groups()
        seconds = int(raw)
        if name not in _BODY and name not in _TARGETS.values():
            return False
        if seconds != 0 and (name not in _TIMED or not 1 <= seconds <= 15):
            return False
    return True


def recognize_plan(text: str) -> str | None:
    if not isinstance(text, str) or not text.strip() or len(text) > 160:
        return None
    if any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in text):
        return None
    value = text.strip().lower().rstrip(".").strip()
    if not (value.startswith("capri,") or value.startswith("capri ")):
        return None
    parts = value[6:].strip().split(" lalu ")
    advanced = len(parts) > 1
    steps = []
    for raw in parts:
        part, seconds, repeat = raw.strip(), 0, 1
        duration = re.fullmatch(r"(.+) selama ([0-9]{1,2}) detik", part)
        if duration:
            part, number = duration.groups()
            seconds = int(number)
            if not 1 <= seconds <= 15:
                return None
            advanced = True
        times = re.fullmatch(r"(.+) (1|2|3|4|5|satu|dua|tiga|empat|lima) kali", part)
        if times:
            if seconds:
                return None
            part, number = times.groups()
            repeat = _COUNTS[number] if number in _COUNTS else int(number)
            advanced = True
        if part in _TARGETS:
            name = _TARGETS[part]
            advanced = True
        else:
            name = ALIASES.get(part)
        if name not in _BODY and name not in _TARGETS.values():
            return None
        if seconds and name not in _TIMED:
            return None
        if repeat > 1 and name != "hop":
            return None
        if len(steps) + repeat > 8:
            return None
        steps.extend([f"{name},{seconds}"] * repeat)
    return "plan:" + ";".join(steps) if advanced and steps else None


FACE_ALIASES = {
    "senyum": "face-smile",
    "senyum dong": "face-smile",
    "coba marah": "face-angry",
    "wajah marah": "face-angry",
    "tertawa": "face-laugh",
    "coba tertawa": "face-laugh",
    "wajah sedih": "face-sad",
    "coba sedih": "face-sad",
    "wajah jahil": "face-smug",
    "wajah terkejut": "face-surprised",
    "wajah bingung": "face-confused",
    "wajah mengantuk": "face-sleepy",
    "tutup mata": "face-sleepy",
    "wajah semangat": "face-excited",
    "wajah takut": "face-scared",
    "mata hati": "face-heart",
    "julurkan lidah": "face-tongue",
    "cemberut": "face-pout",
    "lihat ke kiri": "face-look-left",
    "lihat ke kanan": "face-look-right",
    "lihat ke atas": "face-look-up",
    "lihat ke bawah": "face-look-down",
    "kedipkan mata": "face-blink",
    "kedip": "face-blink",
    "kedipkan satu mata": "face-wink",
    "wink": "face-wink",
    "besarkan mata": "face-expand",
    "buat matamu lebih besar": "face-expand",
    "munculkan banyak mata": "face-multi-eye",
    "multi eye": "face-multi-eye",
    "scan wajah": "face-scan",
    "pindai wajah": "face-scan",
    "pecahkan wajah": "face-fragment",
    "digital fragment": "face-fragment",
    "menghilang sebentar": "face-dissolve",
    "pixel dissolve": "face-dissolve",
    "echo wajah": "face-echo",
    "bayangan wajah": "face-echo",
    "ubah ekspresi": "face-morph",
    "expression morph": "face-morph",
    "wajah normal": "face-reset",
    "reset wajah": "face-reset",
}
FACE_ACTIONS = frozenset(FACE_ALIASES.values())


def recognize_face(text: str) -> str | None:
    if not isinstance(text, str) or not text.strip() or len(text) > 160:
        return None
    if any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in text):
        return None
    value = text.strip().lower()
    if not (value.startswith('capri,') or value.startswith('capri ')):
        return None
    return FACE_ALIASES.get(value[6:].strip().rstrip('.').strip())


# ACE-04A: process basenames only, no captions or private window content.
_POSSESSION_ALIASES = {
    "file explorer": "explorer", "windows explorer": "explorer",
    "google chrome": "chrome", "microsoft edge": "msedge",
    "kalkulator": "calculatorapp", "calculator": "calculatorapp",
    "visual studio code": "code", "vs code": "code",
}
_POSSESSION_EXCLUDED = frozenset("semua all ini aktif jendela window capri satou satou-desktop system dwm winlogon csrss lsass services sihost shellexperiencehost startmenuexperiencehost searchhost applicationframehost lockapp securityhealthsystray taskmgr".split())


def normalize_possession(name: str) -> str:
    value = name.strip().lower()
    if value.endswith(".exe"):
        value = value[:-4]
    value = _POSSESSION_ALIASES.get(value, value)
    return value if re.fullmatch(r"[a-z0-9_-]{1,48}", value) and value not in _POSSESSION_EXCLUDED else ""


def valid_possession(wire: str) -> bool:
    if not isinstance(wire, str):
        return False
    if wire in ("possess-list", "possess-active"):
        return True
    if wire.startswith("possess-app:"):
        name = wire[12:]
        return bool(name) and normalize_possession(name) == name
    if wire.startswith("possess-index:"):
        raw = wire[14:]
        return bool(re.fullmatch(r"[0-9]{1,2}", raw)) and 1 <= int(raw) <= 64
    return False


def recognize_possession(text: str) -> str | None:
    if not isinstance(text, str) or not text.strip() or len(text) > 160:
        return None
    if any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in text):
        return None
    value = text.strip().lower()
    if not (value.startswith("capri,") or value.startswith("capri ")):
        return None
    value = value[6:].strip().rstrip(".").strip()
    if value in ("rasuki jendela aktif", "rasuki foreground"):
        return "possess-active"
    if value in ("daftar jendela", "daftar target possession"):
        return "possess-list"
    if not value.startswith("rasuki "):
        return None
    target = value[7:].strip()
    if target.startswith("nomor "):
        wire = "possess-index:" + target[6:]
        return wire if valid_possession(wire) else None
    name = normalize_possession(target)
    return "possess-app:" + name if name else None
