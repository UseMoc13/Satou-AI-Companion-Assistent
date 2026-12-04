"""H39-NE1F.2: LOCAL-only Capri avatar presence, no cloud scene upload.

Only fixed pose/surface categories may cross the managed GUI pipe. Never
transport window names/handles, file names/paths, pixel coordinates, screen
content, tools, memory, or user profile data.
"""
from __future__ import annotations
import hashlib
import json
import re

from satou.voice.dialogue_bank import phrase, snapshot

POSES = frozenset(("idle", "seated", "lying", "sleeping", "floating",
                   "falling", "walking", "dangling", "dancing", "moving"))
SURFACES = frozenset(("unknown", "dock", "taskbar", "window",
                      "explorer_window", "desktop_icon", "desktop"))
_ID = re.compile(r"^chat-[A-Za-z0-9_-]{1,40}$")
_ACTIVITY = re.compile(
    r"^(?:(?:halo|hai|hei)[,!\s]+)?"
    r"(?:(?:kamu|kau|capri|avatar(?:\s+kamu|mu))\s+)?"
    r"(?:sekarang\s+)?(?:(?:lagi|sedang)\s+)?"
    r"(?:apa\s+(?:yang\s+)?(?:kamu\s+)?(?:lakukan|kerjakan)"
    r"|ngapain|apa(?:\s+nih|\s+sih|\s+sekarang)?)"
    r"[?!.\s]*$", re.I,
)
_LOCATION = re.compile(
    r"^(?:(?:capri|kamu|kau|avatar(?:\s+kamu|mu))\s+)?"
    r"(?:(?:lagi|sedang)\s+)?"
    r"(?:di\s+mana|dimana|posisi(?:mu)?\s+(?:di\s+mana|dimana)"
    r"|duduk\s+di\s+mana|duduknya\s+di\s+mana)"
    r"(?:\s+(?:sekarang|nih|sih))?[?!.\s]*$", re.I,
)
_FOLLOWUP = re.compile(
    r"^(?:(?:kamu|capri)\s+)?(?:ada\s+kegiatan|punya\s+kegiatan"
    r"|lagi\s+ada\s+kegiatan|sibuk\s+apa)"
    r"(?:\s+(?:sekarang|nih|sih))?[?!.\s]*$", re.I,
)
_PRIVATE_REQUEST = re.compile(
    r"(?i)\b(?:file|folder|dokumen|nama|judul|isi|baca|lihat\s+layar|"
    r"aplikasi|screenshot|kamera|camera|rekam|password|rahasia|"
    r"lokasi\s+pengguna|apa\s+yang\s+terbuka)\b"
)

def _no_duplicates(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate_json_key")
        out[k] = v
    return out

def valid_scene(pose, surface):
    if type(pose) is not str or type(surface) is not str:
        return False
    if pose not in POSES or surface not in SURFACES:
        return False
    if pose in ("seated", "lying"):
        return surface != "unknown"
    if pose == "sleeping":
        return True
    return surface in ("unknown", "desktop")

def validate_avatar_scene_packet(line):
    """Return request_id, pose, surface only for exact, bounded UI enums."""
    if type(line) is not str:
        return None
    try:
        if not 1 <= len(line.encode("utf-8")) <= 512:
            return None
        body = json.loads(line, object_pairs_hook=_no_duplicates)
        if (type(body) is not dict or
            set(body) != {"version", "type", "request_id", "payload"} or
            type(body["version"]) is not int or body["version"] != 1 or
            body["type"] != "avatar.scene" or
            type(body["request_id"]) is not str or
            not _ID.fullmatch(body["request_id"]) or
            type(body["payload"]) is not dict):
            return None
        p = body["payload"]
        if (set(p) != {"character", "pose", "surface"} or
            type(p["character"]) is not str or p["character"] != "capri" or
            not valid_scene(p["pose"], p["surface"])):
            return None
        return body["request_id"], p["pose"], p["surface"]
    except (ValueError, TypeError, UnicodeError, OverflowError, RecursionError):
        return None

def question_type(text, *, recent_presence=False):
    if type(text) is not str or not 2 <= len(text) <= 105:
        return ""
    t = text.strip()
    if ("\n" in t or "\r" in t or
        t.startswith(("/", "!", ">", '"', "'", chr(96))) or
        _PRIVATE_REQUEST.search(t)):
        return ""
    if _LOCATION.fullmatch(t):
        # A bare "di mana?" could refer to anything; only consider it
        # avatar-directed after an already-grounded presence exchange.
        if (not recent_presence and
            re.fullmatch(r"(?:di\s+mana|dimana)[?!.\s]*", t, re.I)):
            return ""
        return "location"
    if _ACTIVITY.fullmatch(t):
        # "apa?" by itself often asks for clarification, not avatar status.
        if re.fullmatch(r"apa(?:\s+(?:nih|sih|sekarang))?[?!.\s]*",
                        t, re.I):
            return ""
        return "activity"
    if recent_presence and _FOLLOWUP.fullmatch(t):
        return "followup"
    return ""

_DOCK_ENJOYMENT = re.compile(
    r"(?:(?:apakah|emang|memang) )?seru (?:(?:nggak|gak|tidak) )?"
    r"(?:duduk|nangkring|bertengger|rebahan) di (?:atas )?dock(?: (?:desktop|aplikasi))?"
)
_MORE_ACTIVITY = re.compile(
    r"(?:selain (?:itu|yang tadi) )?(?:(?:apa(?:kah)? )?(?:ada|punya)|"
    r"(?:(?:nggak|gak|ga|enggak|tidak) ada)) (?:kegiatan|akti[vf]itas) lain"
    r"(?: (?:lagi|nggak|gak|nih))?"
)
ACTIVITY_PROGRESSION = frozenset(("more_activity", "repeat_activity"))
_ACTIVITY_CONTEXT = frozenset(("activity", "followup", "location", "dock_enjoyment",
                               "enjoyment")) | ACTIVITY_PROGRESSION
_SKEPTICAL = re.compile(r"(?:yang bener|yang benar|beneran|serius(?: nih)?|masa sih)")
_ACTIVITY_DRIFT = re.compile(
    r"\b(?:ngopi|kopi|coffee|meme|memes|sunset|matahari terbenam|"
    r"laut|ombak|pantai|dermaga|pelabuhan|santai romantis)\b", re.I)
_ROUTINE_ACTIVITY_REPLY = re.compile(
    r"\b(?:(?:ngebaca|membaca|mengolah|memproses|menganalisis) data|"
    r"(?:nunggu(?:in)?|menunggu) (?:pertanyaan|perintah|instruksi)|"
    r"siap (?:untuk )?(?:ngebantu|membantu|ngasih jawaban|memberi jawaban))\b", re.I
)


def activity_followup(text):
    """Recognize only short replies that can refer to an immediate activity turn."""
    if type(text) is not str or len(text) > 40 or any(ord(c) < 32 for c in text):
        return ""
    normalized = " ".join(text.casefold().strip(" .!?").split())
    if normalized in ("apakah seru", "seru nggak", "seru gak", "seru", "itu seru nggak"):
        return "enjoyment"
    if normalized in ("boleh", "boleh dong", "iya boleh"):
        return "agreement"
    if _MORE_ACTIVITY.fullmatch(normalized):
        return "more_activity"
    if _DOCK_ENJOYMENT.fullmatch(normalized):
        return "dock_enjoyment"
    if _SKEPTICAL.fullmatch(normalized):
        return "skeptical"
    return ""


def continues_activity(kind, previous_kind):
    if kind in ("activity", "repeat_activity", "dock_enjoyment"):
        return True
    return (kind in ("enjoyment", "agreement", "skeptical", "more_activity")
            and previous_kind in _ACTIVITY_CONTEXT)


def is_repeated_activity(previous_kind):
    return previous_kind in _ACTIVITY_CONTEXT


def activity_reply_is_grounded(reply):
    """Reject known off-topic claims and generic service lines in activity chat."""
    normalized = " ".join(reply.split())
    return (len(reply) <= 220 and _ACTIVITY_DRIFT.search(normalized) is None
            and _ROUTINE_ACTIVITY_REPLY.search(normalized) is None)


def activity_fallback(kind, *, previous_reply=None):
    replies = {
        "activity": "Lagi santai di sini. Kalau pengin ngobrol, aku nyimak.",
        "more_activity": "Belum ada kegiatan lain. Ide iseng: tombol mute paling dramatis itu namanya apa?",
        "repeat_activity": "Masih di sini. Kalau jeda ini punya judul episode, mungkin Jeda Tanpa Drama.",
        "enjoyment": "Lumayan. Lagi santai tuh ada enaknya juga.",
        "agreement": "Boleh yang mana? Aku belum nangkep maksudmu.",
        "dock_short": "Lumayan. Jeda sebentar di dock, enak juga.",
        "dock_enjoyment": "Lumayan. Dock desktop itu bangku VIP-ku. Kapasitasnya satu avatar.",
        "skeptical": "Bener. Enak buat jeda sebentar, tapi ya tetap cuma santai.",
    }
    reply = phrase(f"presence.chat.{kind}", replies[kind])
    if reply == previous_reply and kind in ACTIVITY_PROGRESSION:
        alternative = {
            "more_activity": "Masih santai. Aku punya ide lain: kasih judul film buat harimu sejauh ini.",
            "repeat_activity": "Masih santai. Episode ini kayaknya sengaja nggak punya adegan kejar-kejaran.",
        }
        return phrase(f"presence.chat.{kind}_alt", alternative[kind])
    return reply


# Source-verified positions only. No simulated access to any window content.
_SEATS = {
    "dock": ("di atas dock", "di dock"),
    "taskbar": ("di tepi taskbar", "di atas taskbar"),
    "window": ("di tepi sebuah jendela", "di atas jendela desktop"),
    "explorer_window": ("di atas jendela File Explorer", "di tepi File Explorer"),
    "desktop_icon": ("di atas salah satu ikon desktop", "di ikon desktop"),
    "desktop": ("di desktop", "di bagian bawah desktop"),
}
_OTHER = {
    "idle": ("Lagi diam santai di desktop.", "Sekarang aku sedang idle di layar."),
    "floating": ("Lagi melayang di desktop.", "Aku sedang mengambang di layar."),
    "falling": ("Sedang turun mencari pijakan.", "Aku lagi jatuh menuju permukaan desktop."),
    "walking": ("Aku lagi berjalan kecil di desktop.", "Sedang jalan-jalan sebentar di layar."),
    "dangling": ("Aku sedang dalam pose menggantung.", "Lagi bergelantungan sebentar."),
    "dancing": ("Aku lagi dalam animasi menari.", "Pose-ku sedang menari."),
    "moving": ("Aku sedang berpindah posisi.", "Masih bergerak ke tempat berikutnya."),
    "sleeping": ("Aku lagi dalam pose tidur.", "Sekarang pose-ku lagi istirahat."),
}
_ENDINGS = (
    " Sambil nemenin obrolanmu dari sini.",
    " Lagi menikmati jeda sebentar, enak juga.",
    " Masih betah di sini, nggak buru-buru pindah.",
    " Kalau kamu ngobrol, aku tetap nyambung kok.",
)

_DOCK_ACTIVITY = (
    "Lagi duduk di dock. Kursinya imajiner, betahnya beneran.",
    "Duduk santai di dock. Anggap aja ini bangku favoritku.",
    "Masih di dock, kaki lagi ambil cuti sebentar.",
    "Lagi nangkring di dock. Tempat kecil, tapi pas buat santai.",
    "Lagi duduk di dock. Kalau diajak ngobrol, aku bisa sambil duduk.",
    "Aku duduk di dock dulu. Bahkan avatar boleh punya jam istirahat.",
)


def grounded_avatar_reply(text, scene, *, request_id, recent_presence=False,
                          previous_reply=None):
    """A short truthful LOCAL response; never an LLM prompt or cloud payload."""
    kind = question_type(text, recent_presence=recent_presence)
    if (not kind or type(scene) is not tuple or len(scene) != 2 or
        not valid_scene(scene[0], scene[1]) or
        type(request_id) is not str or _ID.fullmatch(request_id) is None):
        return None
    pose, surface = scene
    digest = hashlib.sha256(request_id.encode("ascii")).digest()
    if kind == "activity" and (pose, surface) == ("seated", "dock"):
        bank = snapshot()
        start = digest[0] % len(_DOCK_ACTIVITY)
        replies = [
            phrase(f"presence.dock.{index + 1}", default, bank=bank)
            for index, default in enumerate(_DOCK_ACTIVITY)
        ]
        for reply in replies[start:] + replies[:start]:
            if reply != previous_reply:
                return reply
        return replies[start]
    if pose in ("seated", "lying") and surface in _SEATS:
        location = _SEATS[surface][digest[0] % 2]
        lines = (("Lagi duduk santai " + location + ".",
                  "Aku masih nangkring " + location + ".") if pose == "seated"
                 else ("Lagi rebahan santai " + location + ".",
                       "Aku sedang selonjoran " + location + "."))
    elif pose == "sleeping" and surface in _SEATS:
        location = _SEATS[surface][digest[0] % 2]
        lines = ("Lagi dalam pose tidur " + location + ".",
                 "Aku sedang istirahat " + location + ".")
    else:
        lines = _OTHER.get(pose)
    if not lines:
        return None
    base = lines[digest[0] % len(lines)]
    if kind == "location":
        return base
    if kind == "followup":
        return "Ada, kok. " + base + _ENDINGS[digest[1] % len(_ENDINGS)]
    return base + _ENDINGS[digest[1] % len(_ENDINGS)]
