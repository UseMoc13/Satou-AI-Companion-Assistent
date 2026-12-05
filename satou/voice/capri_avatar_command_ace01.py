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


def recognize_living_control(text: str) -> str | None:
    """Recognize only addressed, bounded Living Companion timer controls."""
    import re
    if not isinstance(text, str) or not text.strip() or len(text) > 160:
        return None
    if any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in text):
        return None
    value = text.strip().casefold()
    if value.startswith("capri,"):
        value = value[6:].strip()
    elif value.startswith("capri "):
        value = value[6:].strip()
    else:
        return None
    value = value.rstrip(".!? ").strip()
    if value in {
        "kamu bisa berbicara sekarang", "kamu boleh berbicara sekarang",
        "boleh berbicara sekarang", "bisa berbicara sekarang",
        "kamu bisa bicara sekarang", "boleh bicara sekarang",
        "kamu bisa berbicara lagi sekarang", "boleh berbicara lagi sekarang",
        "kamu bisa bicara lagi sekarang", "bicara sekarang", "mulai bicara sekarang", "lanjut bicara sekarang",
    }:
        return "living-resume"

    def duration(raw: str, unit: str) -> int | None:
        amount = int(raw)
        factor = {"detik": 1, "menit": 60, "jam": 3600}.get(unit)
        total = amount * factor if factor else 0
        return total if 1 <= total <= 86400 else None

    match = re.fullmatch(
        r"(?:tolong\s+)?(?:diam|jangan\s+(?:bicara|berbicara|ngomong))"
        r"(?:\s+(?:selama\s+)?([0-9]{1,5})\s*(detik|menit|jam))", value)
    if match:
        seconds = duration(*match.groups())
        return f"living-pause:{seconds}" if seconds is not None else None
    match = re.fullmatch(
        r"(?:(?:kamu\s+)?(?:bisa|boleh)\s+)?"
        r"(?:bicara|berbicara|ngomong)\s+"
        r"(?:(?:lagi\s+(?:dalam|setelah)|dalam|setelah|lagi)\s+)"
        r"([0-9]{1,5})\s*(detik|menit|jam)(?:\s+lagi)?", value)
    if match is None:
        match = re.fullmatch(
            r"(?:(?:kamu\s+)?(?:bisa|boleh)\s+)?"
            r"(?:bicara|berbicara|ngomong)\s+"
            r"([0-9]{1,5})\s*(detik|menit|jam)\s+lagi", value)
    if match:
        seconds = duration(*match.groups())
        return f"living-delay:{seconds}" if seconds is not None else None
    return None


def valid_living_control(action: str) -> bool:
    if action in {"living-resume", "living-status"}:
        return True
    match = re.fullmatch(r"living-(?:pause|delay):([0-9]{1,5})", action or "")
    return bool(match and 1 <= int(match.group(1)) <= 86400)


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
    if action in ACTIONS or action in FACE_ACTIONS or valid_possession(action) or valid_window_action(action) or valid_living_control(action):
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
    if wire in ("possess-list", "possess-active", "possess-previous"):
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
    if value in ("kembali ke jendela sebelumnya", "pindah ke jendela sebelumnya"):
        return "possess-previous"
    for prefix in ("pindah ke aplikasi ", "pindah ke jendela ", "pindah ke ", "transfer ke "):
        if value.startswith(prefix):
            app = normalize_possession(value[len(prefix):])
            return "possess-app:" + app if app and app not in {"body", "face", "mode", "sebelumnya"} else None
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


# ACE-04A1: same conservative phrase normalization as the desktop.
_NATURAL_ALIASES = {
    "ubah ke body": "jadi body",
    "ubah ke mode body": "jadi body",
    "pindah ke mode body": "jadi body",
    "ganti mode ke body": "jadi body",
    "berubah jadi body": "jadi body",
    "ganti ke mode body": "jadi body",
    "kembali ke body": "jadi body",
    "jadi tubuh penuh": "jadi body",
    "jadi avatar penuh lagi": "jadi body",
    "kembali ke avatar penuh": "jadi body",
    "pakai mode body": "jadi body",
    "tampilkan tubuhmu": "jadi body",
    "keluarkan tubuhmu": "jadi body",
    "ubah ke face": "jadi face",
    "ubah ke mode face": "jadi face",
    "pindah ke mode face": "jadi face",
    "ganti mode ke face": "jadi face",
    "ubah ke floating face": "jadi face",
    "ganti ke mode face": "jadi face",
    "ganti ke floating face": "jadi face",
    "jadi wajah saja": "jadi face",
    "jadi face only": "jadi face",
    "ubah jadi wajah": "jadi face",
    "tampilkan wajah saja": "jadi face",
    "mode face only": "jadi face",
    "pakai floating face": "jadi face",
    "jadi wajah melayang": "jadi face",
    "joget": "menari",
    "jogetlah": "menari",
    "menarilah": "menari",
    "lakukan pose dance": "menari",
    "pose dance": "menari",
    "dance dulu": "menari",
    "tidurlah": "tidur",
    "istirahat dulu": "tidur",
    "pose tidur": "tidur",
    "lakukan pose tidur": "tidur",
    "bangunlah": "bangun",
    "bangun dari tidur": "bangun",
    "sudah bangun": "bangun",
    "berhenti tidur": "bangun",
    "berdirilah": "berdiri",
    "pose idle": "berdiri",
    "berdiri lagi": "berdiri",
    "kembali ke idle": "berdiri",
    "melompat": "lompat",
    "lompatlah": "lompat",
    "loncat": "lompat",
    "loncatlah": "lompat",
    "menghadap ke kiri": "hadap ke kiri",
    "hadap kiri dong": "hadap ke kiri",
    "putar ke kiri": "hadap ke kiri",
    "menghadap ke kanan": "hadap ke kanan",
    "hadap kanan dong": "hadap ke kanan",
    "putar ke kanan": "hadap ke kanan",
    "duduk di atas taskbar": "duduk di taskbar",
    "duduk pada taskbar": "duduk di taskbar",
    "duduklah di taskbar": "duduk di taskbar",
    "rebahan di taskbar": "berbaring di taskbar",
    "tiduran di taskbar": "berbaring di taskbar",
    "berbaring di atas taskbar": "berbaring di taskbar",
    "duduk di atas jendela ini": "duduk di jendela ini",
    "duduk di atas window ini": "duduk di jendela ini",
    "duduk di jendela aktif": "duduk di jendela ini",
    "rebahan di jendela ini": "berbaring di jendela ini",
    "berbaring di atas jendela ini": "berbaring di jendela ini",
    "tiduran di jendela ini": "berbaring di jendela ini",
    "kemari dekat mouse": "sini dekat mouse",
    "datang ke dekat kursor": "sini dekat mouse",
    "ke dekat kursor": "sini dekat mouse",
    "teleport dekat mouse": "sini dekat mouse",
    "keluar dari aplikasi": "keluar dari jendela",
    "keluar dari mode possessed": "keluar dari jendela",
    "lepas mode possessed": "keluar dari jendela",
    "akhiri possession": "keluar dari jendela",
    "kembali ke floating face dari jendela": "keluar dari jendela",
    "berhenti merasuki jendela": "keluar dari jendela",
    "masuk ke jendela aktif": "rasuki jendela aktif",
    "rasuki window aktif": "rasuki jendela aktif",
    "possess jendela aktif": "rasuki jendela aktif",
    "masuk ke mode possessed": "daftar jendela",
    "jadi possessed": "daftar jendela",
    "mode possessed": "daftar jendela",
    "ubah ke mode possessed": "daftar jendela",
    "ganti ke mode possessed": "daftar jendela",
    "pindah ke mode possessed": "daftar jendela",
    "tampilkan daftar jendela": "daftar jendela",
    "lihat daftar target possession": "daftar jendela",
    "daftar aplikasi untuk dirasuki": "daftar jendela",
    "tampilkan pilihan jendela": "daftar jendela",
    "batalkan aksi avatar": "hentikan aksi avatar",
    "batalkan pemilihan target": "hentikan aksi avatar",
    "stop aksi avatar": "hentikan aksi avatar",
    "hentikan pose": "hentikan aksi avatar",
    "batalkan sequence": "hentikan aksi avatar",
    "tersenyum": "senyum",
    "tersenyumlah": "senyum",
    "buat wajah senang": "senyum",
    "ekspresi senang": "senyum",
    "marah": "coba marah",
    "sedih": "wajah sedih",
    "ekspresi marah": "coba marah",
    "buat wajah marah": "coba marah",
    "tertawalah": "tertawa",
    "ekspresi tertawa": "tertawa",
    "ekspresi sedih": "wajah sedih",
    "buat wajah sedih": "wajah sedih",
    "ekspresi bingung": "wajah bingung",
    "buat wajah bingung": "wajah bingung",
    "kembalikan ekspresi wajah": "wajah normal",
    "ekspresi normal": "wajah normal",
    "kedip sebelah mata": "kedipkan satu mata",
    "kedip satu mata": "kedipkan satu mata",
    "buat banyak mata": "munculkan banyak mata",
    "tampilkan banyak mata": "munculkan banyak mata",
    "lirik kiri": "lihat ke kiri",
    "lirik ke kiri": "lihat ke kiri",
    "lirik kanan": "lihat ke kanan",
    "lirik ke kanan": "lihat ke kanan",
}


PREFIX_REMINDER = "Awali perintah tindakan dengan Capri, lalu tulis perintahnya. Belum ada aksi yang dijalankan."


def command_addressed(text: str) -> bool:
    if not isinstance(text, str) or not text.strip() or len(text) > 500:
        return False
    if any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in text):
        return False
    value = text.strip()
    return value.lower().startswith(("capri,", "capri ")) and bool(value[6:].strip())


def normalize_avatar_intent(text: str) -> str:
    if not isinstance(text, str) or not text.strip() or len(text) > 160:
        return text
    if any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in text):
        return text
    value = text.strip().lower()
    if value.startswith("/"):
        return text
    addressed = value.startswith(("capri,", "capri "))
    if addressed:
        value = value[6:].strip()
    polite = False
    for prefix in ("bisa tolong ", "tolong ", "mohon ", "coba "):
        if value.startswith(prefix):
            value = value[len(prefix):].strip()
            polite = True
            break
    if (not addressed and not polite and not re.match(r"^(rasuki|possess|masuk ke|pindah ke mode|ubah ke mode|ganti ke mode|ganti mode ke|pilih nomor) ", value)
            and value not in ("kembali ke jendela sebelumnya", "pindah ke jendela sebelumnya")):
        return text
    if value.endswith("?") and not polite:
        return text
    value = re.sub(r" +", " ", value.rstrip(".!?").strip())
    for suffix in (" dong", " ya", " please"):
        if value.endswith(suffix):
            value = value[:-len(suffix)].strip()
            break
    if value in _NATURAL_ALIASES:
        value = _NATURAL_ALIASES[value]
    else:
        for prefix in ("rasuki aplikasi ", "rasuki jendela ", "possess aplikasi ", "possess jendela ", "possess ", "masuk ke aplikasi ", "masuk ke jendela ", "masuk ke window ", "rasuk ke ", "rasuki window ", "masuk ke "):
            if value.startswith(prefix):
                target = value[len(prefix):].strip()
                if normalize_possession(target):
                    value = "rasuki " + target
                break
        if value.startswith(("pilih nomor ", "rasuki nomor ")):
            number = value.split("nomor ", 1)[1].strip()
            value = "rasuki nomor " + str({**_COUNTS, "pertama": 1, "kedua": 2, "ketiga": 3, "keempat": 4, "kelima": 5}.get(number, number))
        if value.startswith("loncat "):
            value = "lompat " + value[7:]
        if value.startswith("melompat "):
            value = "lompat " + value[9:]
        if value.startswith("joget "):
            value = "menari " + value[6:]
    return "Capri, " + value


# ACE-04A2. The desktop resolves "current" to the actual attached HWND.
_WINDOW_VERBS = {
    "perbesar": "maximize", "besarkan": "maximize", "maximize": "maximize", "maksimalkan": "maximize",
    "kecilkan": "minimize", "perkecil": "minimize", "minimize": "minimize", "minimalkan": "minimize",
    "kembalikan ukuran": "restore", "ukuran normal": "restore", "restore": "restore",
    "tutup": "close", "close": "close",
}
_WINDOW_CURRENT = {"", "jendela", "jendelanya", "jendela ini", "window", "window ini", "aplikasinya",
                   "aplikasi ini", "yang ini", "yang kamu rasuki", "jendela yang kamu rasuki"}


def window_app(name: str) -> str:
    return normalize_possession({"notpad": "notepad", "noteped": "notepad", "fire fox": "firefox"}.get(name.strip().lower(), name))


_GEOMETRY = {
    "geser jendela ke kiri": "move-left", "geser ke kiri": "move-left",
    "geser jendela ke kanan": "move-right", "geser ke kanan": "move-right",
    "geser jendela ke atas": "move-up", "geser ke atas": "move-up",
    "geser jendela ke bawah": "move-down", "geser ke bawah": "move-down",
    "snap kiri": "snap-left", "snap jendela ke kiri": "snap-left",
    "snap kanan": "snap-right", "snap jendela ke kanan": "snap-right",
    "tengahkan jendela": "center", "pusatkan jendela": "center",
    "penuhi area kerja monitor": "layout-fit", "layout penuh": "layout-fit",
    "layout kiri atas": "layout-top-left", "snap kiri atas": "layout-top-left",
    "layout kanan atas": "layout-top-right", "snap kanan atas": "layout-top-right",
    "layout kiri bawah": "layout-bottom-left", "snap kiri bawah": "layout-bottom-left",
    "layout kanan bawah": "layout-bottom-right", "snap kanan bawah": "layout-bottom-right",
}
_ADVANCED_WINDOW = {
    "fokuskan jendela": "focus", "fokuskan jendela yang kamu rasuki": "focus",
    "aktifkan jendela yang kamu rasuki": "focus",
    "status jendela possession": "window-status", "cek status jendela yang kamu rasuki": "window-status",
    "undo layout jendela": "undo-geometry", "batalkan perubahan layout terakhir": "undo-geometry",
    "kembalikan layout sebelumnya": "undo-geometry",
}


def valid_geometry(action: str) -> bool:
    if action in _GEOMETRY.values():
        return True
    m = re.fullmatch(r"resize-([1-9][0-9]{2,3})x([1-9][0-9]{2,3})", action)
    return bool(m and 320 <= int(m[1]) <= 3840 and 240 <= int(m[2]) <= 2160)


def valid_monitor_move(action: str) -> bool:
    return action == "monitor-primary" or re.fullmatch(r"monitor-(?:[1-9]|1[0-6])", action) is not None


def valid_window_action(wire: str) -> bool:
    if not isinstance(wire, str) or len(wire) > 80:
        return False
    parts = wire.split(":")
    if len(parts) != 3 or parts[0] != "window":
        return False
    if parts[2] in ("all", "all-except-active"):
        return parts[1] in ("maximize", "minimize", "restore", "close")
    if (parts[1] == "monitor-list" or valid_monitor_move(parts[1]) or
            parts[1] in _ADVANCED_WINDOW.values() or parts[1].startswith("layout-")):
        if not (parts[1] == "monitor-list" or valid_monitor_move(parts[1]) or
                parts[1] in _ADVANCED_WINDOW.values() or parts[1] in _GEOMETRY.values()):
            return False
        return parts[2] == "current"
    return ((parts[1] in ("maximize", "minimize", "restore", "close") or valid_geometry(parts[1])) and
            (parts[2] == "current" or bool(parts[2]) and window_app(parts[2]) == parts[2]))


def recognize_window_action(text: str, *, explicit_voice: bool = False) -> str | None:
    if not isinstance(text, str) or not text.strip() or len(text) > 160:
        return None
    if any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in text):
        return None
    value = text.strip().lower()
    # Without a shared current HWND in Python, require the explicit avatar
    # address or possession reference so ordinary CIAE voice is not stolen.
    addressed = value.startswith(("capri,", "capri "))
    if explicit_voice and not addressed and "yang kamu rasuki" not in value:
        return None
    if value.endswith("?"):
        return None
    if addressed:
        value = value[6:].strip()
    for prefix in ("bisa tolong ", "tolong ", "mohon ", "coba "):
        if value.startswith(prefix):
            value = value[len(prefix):].strip()
            break
    value = re.sub(r" +", " ", value.rstrip(".!").strip())
    for suffix in (" dong", " ya", " please"):
        if value.endswith(suffix):
            value = value[:-len(suffix)].strip()
            break
    bulk = re.fullmatch(r"(tutup|close|buka|buka kembali|tampilkan|kembalikan|restore|kecilkan|perkecil|minimize|minimalkan|perbesar|besarkan|maximize|maksimalkan) semua (?:jendela|window)(?: (kecuali (?:jendela |window )?(?:yang )?(?:sedang )?(?:aktif|ini|fokus|di ?pakai|di ?gunakan|di ?fokuskan|(?:aku|saya) (?:pakai|gunakan|fokuskan))))?", value)
    if bulk:
        if not addressed:
            return None
        verb = bulk[1]
        action = ("close" if verb in ("tutup", "close") else
                  "restore" if verb in ("buka", "buka kembali", "tampilkan", "kembalikan", "restore") else
                  "minimize" if verb in ("kecilkan", "perkecil", "minimize", "minimalkan") else "maximize")
        return "window:" + action + (":all-except-active" if bulk[2] else ":all")
    if value in ("daftar monitor possession", "lihat monitor possession"):
        return "window:monitor-list:current"
    monitor = re.fullmatch(r"(?:pindah(?:kan)?|geser) (?:jendela|jendelanya) ke monitor (utama|[1-9][0-9]?)", value)
    if monitor:
        wire = "window:monitor-" + ("primary" if monitor[1] == "utama" else monitor[1]) + ":current"
        return wire if valid_window_action(wire) else None
    if value in _ADVANCED_WINDOW:
        return "window:" + _ADVANCED_WINDOW[value] + ":current"
    geometry = _GEOMETRY.get(value)
    if not geometry:
        size = re.fullmatch(r"(?:ubah ukuran jendela|resize jendela) (?:jadi |ke )?([0-9]{3,4}) *x *([0-9]{3,4})", value)
        if size:
            geometry = "resize-" + size[1] + "x" + size[2]
    if geometry:
        wire = "window:" + geometry + ":current"
        return wire if valid_window_action(wire) else None
    match = re.fullmatch(r"(kembalikan ukuran|ukuran normal|perbesar|besarkan|maximize|maksimalkan|kecilkan|perkecil|minimize|minimalkan|restore|tutup|close)(?: (.+))?", value)
    if not match:
        return None
    verb, target = match.group(1), (match.group(2) or "").strip()
    if target in _WINDOW_CURRENT:
        app = "current"
    else:
        for prefix in ("jendela ", "aplikasi ", "window "):
            if target.startswith(prefix):
                target = target[len(prefix):]
                break
        app = window_app(target)
    wire = "window:" + _WINDOW_VERBS[verb] + ":" + app
    return wire if valid_window_action(wire) else None


def resolve_avatar_intent(text: str, *, detect_only: bool = False) -> str | None:
    """Reviewed natural ACE request; detect_only must never dispatch."""
    if not isinstance(text, str) or not text.strip() or len(text) > 160:
        return None
    if any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in text):
        return None
    if text.rstrip().endswith("?"):
        return None
    if not command_addressed(text):
        if not detect_only:
            return None
        text = "Capri, " + text.strip()
    natural = normalize_avatar_intent(text)
    return (recognize_window_action(text, explicit_voice=True) or recognize_possession(text)
            or recognize_face(text) or recognize_plan(text) or recognize(text)
            or recognize_window_action(natural, explicit_voice=True) or recognize_possession(natural)
            or recognize_face(natural) or recognize_plan(natural) or recognize(natural))
