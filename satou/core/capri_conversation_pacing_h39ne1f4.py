"""H39-NE1F.4 — Capri's privacy-safe conversational length and ambiguity cues.

This is NOT a classifier of the user's mental state. It emits only prewritten
public prompt fragments and a fixed output-token budget. It does not read
avatar state, personal profile, device info, files, or local memories, and
does not modify the model reply or bypass provider/privacy approval.
"""
from __future__ import annotations

import re

_BARE_EVALUATION = re.compile(
    r"^(?:(?:menurutku|menurut\s+(?:aku|saya)|kayaknya|sepertinya)\s+)?"
    r"(?:(?:kita\s+)?(?:perlu|harus|sebaiknya)\s+)?"
    r"evaluasi(?:\s+(?:dulu|sebentar|lagi|aja|saja))?[.!? ]*$",
    re.I,
)
_DOCK_CONTEXT = re.compile(
    r"^(?:(?:aku|saya|kamu|capri)\s+)?"
    r"(?:(?:lagi|sedang)\s+)?"
    r"(?:duduk|rebahan|nangkring|bertengger)\s+"
    r"(?:santai\s+)?di\s+(?:atas\s+)?dock(?:\s+(?:desktop|aplikasi))?"
    r"[.!? ]*$",
    re.I,
)
_SUGGESTION = re.compile(
    r"^(?:(?:kamu|capri)\s+)?"
    r"(?:ada\s+saran|punya\s+saran|ada\s+ide|punya\s+ide"
    r"|saran\s+dong|ide\s+dong)(?:\s+(?:nih|nggak|gak|ga))?[!?. ]*$",
    re.I,
)
_BORE = re.compile(r"\b(?:bosan|bosen|gabut|jenuh)\b", re.I)
_CELEBRATE = re.compile(
    r"^(?:hore|yeay|yay|akhirnya|asik|yes)[!,. ]+"
    r"(?:akhirnya\s+)?(?:aku\s+)?(?:berhasil|selesai|beres|bisa)"
    r"(?:\s+(?:juga|nih|dong))?[!,. ]*$",
    re.I,
)
_COMFORT = re.compile(
    r"^(?:(?:aku|saya)\s+)?(?:lagi|sedang|merasa)?\s*"
    r"(?:sedih|capek|lelah|kecewa|cemas)(?:\s+(?:hari\s+ini|banget|nih))?"
    r"[.!? ]*$",
    re.I,
)
_COMFORT_STORY = re.compile(
    r"^(?:aku|saya)\s+(?:(?:lagi|sedang|merasa)\s+)?"
    r"(?:kecewa|sedih|capek|lelah|cemas)\s+karena\b", re.I,
)
_FOUND_BUG = re.compile(
    r"^akhirnya\s+bug\b[^?]*\b(?:ketemu|ditemukan|ketahuan)"
    r"(?:\s+juga)?[!. ]*$", re.I,
)
_HELP_REQUEST = re.compile(
    r"\b(?:tolong|bantu|gimana|bagaimana|kenapa|solusi|saran|diagnosis)\b", re.I,
)
_TECHNICAL = re.compile(
    r"\b(?:kode|python|database|server|error|bug|program|skrip|"
    r"evaluasi\s+(?:sistem|aplikasi|kode|proyek|project|hasil)|"
    r"analisis|penelitian|privasi|keamanan|kontrak|"
    r"file|folder|password|token|rahasia|api)\b", re.I,
)

# All values below are CONSTANT, PUBLIC, and do not interpolate user text.
_HINTS = {
    "evaluate_target": (
        "Objek evaluasi belum jelas. Jangan analisis topik sebelumnya "
        "atau buat daftar. Tanyakan apa yang ingin dievaluasi dalam satu kalimat."
    ),
    "avatar_activity": (
        "Sedang merespons di chat. Pakai aku-kamu dan selipkan satu humor kering "
        "soal situasinya. Jangan mengaku punya kegiatan fisik atau posisi."
    ),
    "repeat_activity": (
        "Pertanyaan aktivitas diulang. Jawab jujur dan beri satu celetukan baru "
        "yang nyambung, tanpa mengarang aktivitas atau mengulang balasan tadi."
    ),
    "more_activity": (
        "Akui singkat kalau tak ada kegiatan lain. Buka satu topik kecil yang konkret atau "
        "beri celetukan baru, tanpa peran customer service atau klaim aksi."
    ),
    "dock_enjoyment": (
        "Dock berarti dock aplikasi desktop, tempat avatar duduk. Jawab singkat "
        "soal jeda santai; jangan beralih ke dermaga atau mengarang pemandangan."
    ),
    "activity_enjoyment": (
        "Tanggapi soal serunya kegiatan yang baru dibahas. Boleh biasa aja. "
        "Pakai humor kering kalau pas, tanpa pujian gombal."
    ),
    "skeptical": "Jawab keraguannya: luruskan, beri alasan baru atau akui ragu. Jangan ulang pujian.",
    "activity_agreement": "Jika tadi ada ajakan, teruskan. Jika tidak, tanya singkat maksud 'boleh'.",
    "dock_ambiguous": (
        "Kata 'dock' kemungkinan dock aplikasi desktop, bukan dermaga. "
        "Jangan karang laut, cuaca, akses desktop atau posisi avatar. "
        "Ini pernyataan santai, bukan permintaan lokasi: balas satu kalimat "
        "natural, jangan bertanya OS, negara atau dock yang mana."
    ),
    "suggest_after_boredom": (
        "Pengguna meminta saran setelah menyatakan bosan. "
        "Berikan SATU kegiatan konkret yang bisa langsung dicoba, "
        "bukan daftar atau menu topik. Cukup 1-2 kalimat."
    ),
    "celebration": (
        "Sambut kabar baik spesifik dalam 1-2 kalimat. Bedakan bug ditemukan "
        "dari bug diperbaiki. Hindari ejekan, tebakan, atau tawaran bantuan."
    ),
    "boredom": (
        "Pengguna hanya bilang bosan: tanggapi santai dan playful "
        "dalam 1-2 kalimat. Jangan langsung menawarkan menu pilihan "
        "atau bertanya terus; tunggu jika pengguna minta saran."
    ),
    "comfort": (
        "Balas dengan empati singkat; jangan mengarang sebab kesedihan. "
        "Jangan paksa curhat, daftar solusi, atau bercanda soal kondisi rentan."
    ),
    "casual": (
        "Untuk obrolan santai, jawab 1-2 kalimat natural, "
        "pakai aku-kamu. Boleh satu lelucon tentang detail situasinya, tanpa pujian rutin."
    ),
}

# B/C also retain the core critique/tone contract; they need shorter
# fixed captions so the complete system prompt never exceeds 550 characters.
_SHORT_HINTS = {
    "evaluate_target": (
        "Evaluasi belum jelas: tanya objeknya dalam satu kalimat; jangan membuat daftar."
    ),
    "dock_ambiguous": (
        "Soal dock aplikasi desktop, bukan dermaga: jangan bahas laut, "
        "tanya OS/lokasi, atau klaim melihat posisi avatar."
    ),
    "suggest_after_boredom": (
        "Setelah bosan, beri SATU kegiatan konkret dalam 1-2 kalimat; jangan daftar."
    ),
    "celebration": "Sambut kabarnya singkat. Bug ditemukan belum tentu diperbaiki. Hindari ejekan dan tebakan.",
    "avatar_activity": "Sedang merespons di chat. Aku-kamu, humor kering; jangan karang aksi atau posisi.",
    "repeat_activity": "Aktivitas ditanya lagi. Beri satu sudut baru; jangan karang aksi.",
    "more_activity": "Kalau tak ada kegiatan lain, lempar satu ide konkret tanpa mengarang aksi.",
    "dock_enjoyment": "Dock aplikasi desktop untuk avatar. Jawab singkat soal santainya, tanpa pemandangan fiktif.",
    "activity_enjoyment": "Tanggapi soal serunya kegiatan yang baru dibahas. Boleh biasa aja; hindari gombal.",
    "skeptical": "Beri alasan baru atau akui ragu. Jangan ulang pujian.",
    "activity_agreement": "Teruskan ajakan tadi, atau tanya maksud 'boleh'.",
    "boredom": "Bosan: tanggapi playful 1-2 kalimat, tanpa menu atau pertanyaan rutin.",
    "comfort": "Akui perasaannya. Hindari menebak penyebab atau menawarkan solusi rutin.",
    "casual": "Obrolan santai: aku-kamu, satu humor situasional jika pas.",
}


_RESTRAINED_HINTS = {
    "avatar_activity": "Sedang merespons di chat. Jawab singkat tanpa mengarang aksi atau posisi.",
    "repeat_activity": "Jawab singkat dengan sudut baru dan tanpa mengarang tindakan.",
    "more_activity": "Akui jika tidak ada kegiatan dan beri satu topik percakapan yang relevan.",
    "activity_enjoyment": "Tanggapi soal serunya kegiatan yang baru dibahas dengan jujur.",
    "casual": "Tanggapi detail pesan dengan singkat dan hangat.",
}


def public_compact_hint(text: str, *, previous_user: str = "",
                        dialogue_tone: str = "normal") -> str:
    """Short public instruction for B/C persona variants."""
    mode = conversation_mode(text, previous_user=previous_user)
    if dialogue_tone in ("formal", "tegas") and mode in _RESTRAINED_HINTS:
        return _RESTRAINED_HINTS[mode]
    return _SHORT_HINTS.get(mode, "")


# 192 is a soft provider generation budget; does not override safety policy.
_SOCIAL_BUDGET = 192
_NORMAL_BUDGET = 256


def conversation_mode(text: str, *, previous_user: str = "") -> str:
    """Return a fixed mode only for short, standalone conversational turns.

    previous_user must originate from the SAME independently consented cloud
    chat session, never local Satou history or manually saved user memories.
    It is read for a boolean category only and is not echoed into prompts.
    """
    if type(text) is not str or not 1 <= len(text) <= 150:
        return ""
    t = text.strip()
    if (not t or "\n" in t or "\r" in t
            or t.startswith(("/", "!", ">", '"', "'", chr(96), "{", "["))):
        return ""
    from satou.core.capri_avatar_presence_h39ne1f2 import (
        activity_followup, continues_activity, is_repeated_activity, question_type,
    )
    previous_kind = question_type(previous_user) or activity_followup(previous_user)
    if question_type(t) == "activity":
        return "repeat_activity" if is_repeated_activity(previous_kind) else "avatar_activity"
    followup = activity_followup(t)
    if followup in ("skeptical", "dock_enjoyment"):
        return followup
    if continues_activity(followup, previous_kind):
        return "more_activity" if followup == "more_activity" else f"activity_{followup}"
    if _BARE_EVALUATION.fullmatch(t):
        return "evaluate_target"
    if _DOCK_CONTEXT.fullmatch(t):
        return "dock_ambiguous"
    if _SUGGESTION.fullmatch(t):
        if (type(previous_user) is str
                and len(previous_user) <= 450
                and _BORE.search(previous_user)):
            return "suggest_after_boredom"
        return ""
    if _COMFORT.fullmatch(t) or (
            _COMFORT_STORY.match(t) and "?" not in t and not _HELP_REQUEST.search(t)):
        return "comfort"
    if _CELEBRATE.fullmatch(t) or (_FOUND_BUG.fullmatch(t) and not _HELP_REQUEST.search(t)):
        return "celebration"
    if _TECHNICAL.search(t):
        return ""
    if _BORE.search(t) and len(t) <= 75 and "?" not in t:
        return "boredom"
    from satou.core.social_turn_policy_h39 import social_turn_type
    if social_turn_type(t, character_id="capri") in (
            "greeting", "idle_chat", "presence_check", "shared_news"):
        return "casual"
    return ""


def public_conversation_hint(text: str, *, previous_user: str = "",
                             dialogue_tone: str = "normal") -> str:
    """Never returns raw user input or derived private facts."""
    mode = conversation_mode(text, previous_user=previous_user)
    if dialogue_tone in ("formal", "tegas") and mode in _RESTRAINED_HINTS:
        return _RESTRAINED_HINTS[mode]
    return _HINTS.get(mode, "")


def cloud_completion_budget(text: str, *, previous_user: str = "",
                            character_id: str = "capri") -> int:
    """Only Capri's short social turns have an optional smaller budget."""
    if character_id != "capri":
        return _NORMAL_BUDGET
    mode = conversation_mode(text, previous_user=previous_user)
    # Do not tighten completion budget for distress/support: avoid reducing
    # potentially essential empathetic context or crisis signposting.
    if mode == "comfort":
        return _NORMAL_BUDGET
    return _SOCIAL_BUDGET if mode else _NORMAL_BUDGET
