"""H36 integrated desktop suite: typed natural requests and capability metadata.

This catalog is deliberately separate from the legacy/cloud tool registry:
advertising a tool does not grant execution. No raw CLI command passthrough.
"""
from __future__ import annotations
from dataclasses import dataclass
import re

VERSION = "h36-suite-v1"
GROUPS = {
    "discovery": ("DISCOVERY", "Nama aplikasi, judul jendela, jendela aktif, display."),
    "observe": ("OBSERVE", "Struktur UI dan pencarian/pembacaan elemen lokal pada jendela yang dipilih."),
    "windows": ("WINDOWS", "Launch aplikasi bawaan yang dikenal, fokus, minimize, maximize, restore, move dan resize."),
    "interaction": ("INTERACTION", "Aksi semantik pada Notepad, Calculator, Paint; tidak ada input fisik atau submit otomatis."),
    "clipboard": ("CLIPBOARD", "Baca, ganti dan kosongkan teks clipboard lokal."),
    "notifications": ("NOTIFICATIONS", "Baca notifikasi lokal yang tersedia; tidak membuka Action Center otomatis."),
    "capture": ("CAPTURE", "Screenshot jendela lokal dan OCR Tesseract; tidak dikirim ke model."),
}
PREFIX = "SATOU_CAPRI_SUITE_"


@dataclass(frozen=True)
class Spec:
    tool_id: str
    group: str
    description: str
    example: str


# ID, permission group, user-visible truthful description, example.
_ROWS = (
    ("agent_desktop_list_apps", "discovery", "Daftar nama aplikasi GUI yang sedang berjalan", "Aplikasi apa saja yang sedang terbuka?"),
    ("agent_desktop_list_windows", "discovery", "Daftar aplikasi dan judul jendela yang dilaporkan CLI", "Tampilkan daftar jendela"),
    ("agent_desktop_active_window", "discovery", "Identifikasi satu jendela yang sedang fokus", "Jendela apa yang aktif?"),
    ("agent_desktop_list_displays", "discovery", "Hitung display yang terdeteksi", "Berapa monitor yang terdeteksi?"),
    ("agent_desktop_snapshot", "observe", "Lihat elemen interaktif dari satu jendela terpilih", "Lihat UI Notepad"),
    ("agent_desktop_find", "observe", "Cari elemen bernama tepat dalam satu jendela", 'Cari elemen "Save" di Notepad'),
    ("agent_desktop_get", "observe", "Baca teks elemen bernama tepat; hasil lokal", 'Baca elemen "Text Editor" di Notepad'),
    ("agent_desktop_read_notepad", "observe", "Baca teks editor Notepad jika target tunggal dapat dibuktikan", "Baca isi Notepad"),
    ("agent_desktop_list_surfaces", "observe", "Daftar jenis overlay UI yang dilaporkan aplikasi", "Lihat surface Notepad"),
    ("agent_desktop_launch", "windows", "Buka aplikasi bawaan yang dikenal tanpa argumen tambahan", "Buka kalkulator"),
    ("agent_desktop_focus_window", "windows", "Fokus ke satu jendela aplikasi yang unik", "Fokus ke Notepad"),
    ("agent_desktop_minimize", "windows", "Minimize satu jendela yang unik", "Minimize Notepad"),
    ("agent_desktop_maximize", "windows", "Maximize satu jendela yang unik", "Maximize Notepad"),
    ("agent_desktop_restore", "windows", "Restore satu jendela dari minimize", "Restore Notepad"),
    ("agent_desktop_move_window", "windows", "Pindahkan jendela unik ke koordinat eksplisit", "Pindahkan Notepad ke 100, 100"),
    ("agent_desktop_resize_window", "windows", "Atur ukuran jendela unik", "Ubah ukuran Notepad ke 800x600"),
    ("agent_desktop_click", "interaction", "Aktivasi tombol kalkulator yang aman dan unik secara semantik", 'Klik tombol "One" di kalkulator'),
    ("agent_desktop_set_value", "interaction", "Ganti nilai editor Notepad yang unik; bukan simpan file", 'Tulis di Notepad: "Halo Capri"'),
    ("agent_desktop_check", "interaction", "Centang checkbox unik pada aplikasi uji yang didukung", 'Centang "Word Wrap" di Notepad'),
    ("agent_desktop_uncheck", "interaction", "Hapus centang checkbox unik pada aplikasi uji yang didukung", 'Hapus centang "Word Wrap" di Notepad'),
    ("agent_desktop_expand", "interaction", "Perluas elemen UI unik pada aplikasi uji yang didukung", 'Perluas "Options" di Paint'),
    ("agent_desktop_collapse", "interaction", "Ciutkan elemen UI unik pada aplikasi uji yang didukung", 'Ciutkan "Options" di Paint'),
    ("agent_desktop_scroll", "interaction", "Scroll semantik pada area unik aplikasi uji", 'Scroll "Document" ke bawah di Notepad'),
    ("agent_desktop_scroll_to", "interaction", "Bawa elemen unik ke area terlihat secara semantik", 'Tampilkan elemen "Options" di Paint'),
    ("agent_desktop_select", "interaction", "Pilih opsi unik pada kontrol yang diketahui di aplikasi uji", 'Pilih "100%" pada "Zoom" di Paint'),
    ("agent_desktop_clipboard_get", "clipboard", "Baca clipboard teks lokal secara eksplisit", "Baca clipboard"),
    ("agent_desktop_clipboard_set", "clipboard", "Ganti clipboard teks dengan teks yang diberikan", 'Isi clipboard: "Halo Capri"'),
    ("agent_desktop_clipboard_clear", "clipboard", "Kosongkan clipboard ketika diminta secara eksplisit", "Kosongkan clipboard"),
    ("agent_desktop_list_notifications", "notifications", "Baca notifikasi yang tersedia secara headless tanpa membuka panel", "Baca notifikasi"),
    ("agent_desktop_screenshot", "capture", "Simpan screenshot satu jendela terpilih ke folder capture lokal", "Screenshot Notepad"),
    ("agent_desktop_ocr", "capture", "Baca teks screenshot satu jendela dengan Tesseract lokal", "OCR Notepad"),
)
SPECS = {row[0]: Spec(*row) for row in _ROWS}

# These are not advertised as executable; they still have documented guidance.
DEFERRED = {
    "close-app": "Perlu penanganan dokumen belum disimpan dan konfirmasi target penutupan.",
    "double-click/triple-click/right-click/type/focus/press/hover/drag/mouse-*": "Memerlukan jalur physical takeover dan verifikasi target tersendiri.",
    "key-down/key-up/mouse-down/mouse-up": "Reserved upstream, bukan operasi yang didukung pada baseline.",
    "dismiss-notification/notification-action": "Perlu fingerprint notifikasi dan konfirmasi tindakan.",
    "batch/wait/session/trace/cursor-overlay": "Perlu orkestrasi berstatus, batas sesi dan recovery; tidak ada batch mentah.",
    "sandbox": "Tidak memiliki provider Windows pada baseline.",
    "open-system-surface": "Perlu izin foreground shell terpisah.",
    "permissions --request": "Tidak meminta izin OS otomatis.",
}

APP_ALIASES = {
    "notepad": ("notepad", "notepad.exe"),
    "notepad.exe": ("notepad", "notepad.exe"),
    "kalkulator": ("calculator", "calc.exe"),
    "calculator": ("calculator", "calc.exe"),
    "calc": ("calculator", "calc.exe"),
    "calc.exe": ("calculator", "calc.exe"),
    "calculatorapp": ("calculator", "calc.exe"),
    "calculatorapp.exe": ("calculator", "calc.exe"),
    "windows calculator": ("calculator", "calc.exe"),
    "paint": ("paint", "mspaint.exe"),
    "mspaint": ("paint", "mspaint.exe"),
    "mspaint.exe": ("paint", "mspaint.exe"),
    "file explorer": ("file explorer", "explorer.exe"),
    "explorer": ("file explorer", "explorer.exe"),
    "explorer.exe": ("file explorer", "explorer.exe"),
}
TEST_APPS = frozenset({"notepad", "calculator", "paint"})


@dataclass(frozen=True)
class Intent:
    tool_id: str
    description: str
    args: tuple = ()


def request(tool, *args):
    return Intent(tool, SPECS[tool].description, tuple(args))


def app_name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._()-]{0,79}", value):
        raise ValueError("invalid_target")
    key = value.casefold().strip()
    if key in APP_ALIASES:
        return APP_ALIASES[key][0]
    if key.endswith(".exe"):
        key = key[:-4]
    if key in {"capri", "satou", "satou.desktop", "agent-desktop", "system", "taskmgr", "task manager"}:
        raise ValueError("protected_target")
    return key


def _quoted(value, limit=250):
    if not isinstance(value, str) or not 1 <= len(value) <= limit or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError("invalid_text")
    return value


def classify(text):
    if type(text) is not str or not 4 <= len(text) <= 1400 or text != text.strip() or any(ord(c) < 32 or ord(c) == 127 for c in text):
        return None
    candidate = text
    for prefix in ("capri, ", "capri ", "tolong coba ", "tolong ", "coba "):
        if candidate.casefold().startswith(prefix):
            candidate = candidate[len(prefix):]
    if candidate.endswith((".", "?", "!")):
        candidate = candidate[:-1]
    lower = candidate.casefold()
    simple = {
        "aplikasi apa saja yang sedang terbuka": "agent_desktop_list_apps",
        "aplikasi apa saja yang terbuka": "agent_desktop_list_apps",
        "daftar aplikasi terbuka": "agent_desktop_list_apps",
        "tampilkan daftar aplikasi": "agent_desktop_list_apps",
        "tampilkan daftar jendela": "agent_desktop_list_windows",
        "daftar jendela terbuka": "agent_desktop_list_windows",
        "jendela apa yang aktif": "agent_desktop_active_window",
        "jendela apa yang sedang aktif": "agent_desktop_active_window",
        "berapa monitor yang terdeteksi": "agent_desktop_list_displays",
        "daftar monitor": "agent_desktop_list_displays",
        "baca isi notepad": "agent_desktop_read_notepad",
        "baca clipboard": "agent_desktop_clipboard_get",
        "kosongkan clipboard": "agent_desktop_clipboard_clear",
        "baca notifikasi": "agent_desktop_list_notifications",
        "lihat notifikasi": "agent_desktop_list_notifications",
    }
    if lower in simple:
        return request(simple[lower])
    # Avoid ambiguous multi-action requests; quoted text can contain conjunctions.
    unquoted = re.sub(r'"[^"]*"', '""', candidate).casefold()
    if re.search(r"\b(lalu|kemudian|setelah itu|dan hapus|dan klik|dan kirim|jangan|batal)\b", unquoted):
        return None
    try:
        m = re.fullmatch(r"(?:lihat ui|lihat antarmuka|snapshot|lihat elemen) (.+)", candidate, re.I)
        if m:
            return request("agent_desktop_snapshot", app_name(m[1]))
        m = re.fullmatch(r"lihat surface (.+)", candidate, re.I)
        if m:
            return request("agent_desktop_list_surfaces", app_name(m[1]))
        m = re.fullmatch(r'(cari|baca|klik tombol|centang|hapus centang|perluas|ciutkan|tampilkan) (?:elemen )?"([^"]+)" di (.+)', candidate, re.I)
        if m:
            op = {"cari":"find", "baca":"get", "klik tombol":"click", "centang":"check", "hapus centang":"uncheck",
                  "perluas":"expand", "ciutkan":"collapse", "tampilkan":"scroll_to"}[m[1].casefold()]
            return request("agent_desktop_" + op, app_name(m[3]), _quoted(m[2]))
        m = re.fullmatch(r'pilih "([^"]+)" pada "([^"]+)" di (.+)', candidate, re.I)
        if m:
            return request("agent_desktop_select", app_name(m[3]), _quoted(m[2]), _quoted(m[1]))
        m = re.fullmatch(r'scroll "([^"]+)" ke (atas|bawah|kiri|kanan) di (.+)', candidate, re.I)
        if m:
            return request("agent_desktop_scroll", app_name(m[3]), _quoted(m[1]),
                           {"atas":"up","bawah":"down","kiri":"left","kanan":"right"}[m[2].casefold()])
        m = re.fullmatch(r'tulis di notepad: "([^"]+)"', candidate, re.I)
        if m:
            return request("agent_desktop_set_value", "notepad", _quoted(m[1], 1000))
        m = re.fullmatch(r'isi clipboard: "([^"]+)"', candidate, re.I)
        if m:
            return request("agent_desktop_clipboard_set", _quoted(m[1], 1000))
        m = re.fullmatch(r"buka (.+)", candidate, re.I)
        if m and m[1].casefold() in APP_ALIASES:
            return request("agent_desktop_launch", app_name(m[1]))
        m = re.fullmatch(r"(fokus ke|fokus|minimize|maximize|restore) (.+)", candidate, re.I)
        if m:
            op = {"fokus ke":"focus_window","fokus":"focus_window","minimize":"minimize","maximize":"maximize","restore":"restore"}[m[1].casefold()]
            return request("agent_desktop_" + op, app_name(m[2]))
        m = re.fullmatch(r"pindahkan (.+) ke (-?\d{1,5}),\s*(-?\d{1,5})", candidate, re.I)
        if m:
            x,y = int(m[2]),int(m[3])
            if -16000 <= x <= 16000 and -16000 <= y <= 16000:
                return request("agent_desktop_move_window", app_name(m[1]), x, y)
        m = re.fullmatch(r"ubah ukuran (.+) ke (\d{2,4})x(\d{2,4})", candidate, re.I)
        if m:
            w,h = int(m[2]),int(m[3])
            if 200 <= w <= 7680 and 150 <= h <= 4320:
                return request("agent_desktop_resize_window", app_name(m[1]), w, h)
        m = re.fullmatch(r"(screenshot|ocr) (.+)", candidate, re.I)
        if m:
            return request("agent_desktop_" + m[1].casefold(), app_name(m[2]))
    except ValueError:
        return None
    return None


def explanation(tool):
    spec = SPECS.get(tool)
    if not spec:
        return None
    return (f"\u0060{spec.tool_id}\u0060: {spec.description}. "
            f"Contoh: {spec.example}. Izin kategori {spec.group} di PC Control tetap berlaku. "
            "Ini penjelasan kemampuan, bukan hasil eksekusi.")
