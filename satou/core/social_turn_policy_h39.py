"""H39-B3.27c: conservative, local social-turn guidance for Satou/Capri.

Only reads bounded typed chat text and already-cloud-visible last assistant reply.
Outputs fixed public instruction labels; never puts user text in system prompts.
This module does not call models, inspect device context, or rewrite answers.
"""
from __future__ import annotations

import re

_SIMPLE_GREETING = re.compile(
    r"^(?:halo|hai|hei|hey|pagi|selamat\s+(?:pagi|siang|sore|malam))"
    r"(?:[!,. ]+(?:satou|capri))?[!,. ]*$", re.I,
)
_BORED = re.compile(r"\b(?:bosan|gabut|jenuh)\b", re.I)
_SELF = re.compile(r"\b(?:aku|saya|gue|gw|gua|ku|lagi|sedang|temani|nemenin)\b", re.I)
_NEWS = re.compile(r"\b(?:selesai|beres|kelar|berhasil|rampung)\b", re.I)
_NEWS_CONTEXT = re.compile(r"\b(?:tugas|kuliah|kerjaan|kerja|proyek|project|coding|bug|ujian)\b", re.I)
_TOPIC_MENU = re.compile(
    r"\b(?:kalau\s+mau|bisa\s+juga|mau\s+(?:bahas|ngobrol)|"
    r"pilih\s+(?:salah\s+satu|topik)|kita\s+ngobrol\s+tentang)\b", re.I
)
# NE1F.1: exact, low-risk social cues; never read model/private context.
# Restrict them to a short standalone utterance. Technical, quoted, or
# multi-line messages deliberately fall back to ordinary model handling.
_PRESENCE_CHECK = re.compile(
    r"^(?:(?:hai|halo|hei)[, ]+)?(?:(?:kamu|capri|satou)\s+)?"
    r"(?:lagi|sedang)\s+(?:apa|ngapain)(?:\s+(?:nih|sih))?[!?. ]*$",
    re.I,
)
_IDLE_CHAT = re.compile(
    r"^(?:(?:aku|saya|gue|gw|gua)\s+)?(?:(?:lagi|sedang)\s+)?"
    r"(?:(?:ga|gak|nggak|tidak)\s+ngapa(?:[\s-]*)ngapain"
    r"|santai(?:\s+(?:aja|saja|doang))?|rebahan)[!., ]*$",
    re.I,
)
_OPINION_START = re.compile(
    r"^(?:menurutku|menurut\s+(?:aku|saya)|sepertinya|kayaknya"
    r"|aku\s+(?:rasa|pikir|yakin)|saya\s+(?:rasa|pikir|yakin)"
    r"|setuju\s+(?:nggak|gak|ga|tidak)|aku\s+berpendapat)\b",
    re.I,
)
_CAPRI_REVIEW_START = re.compile(
    r"^(?:(?:capri|tolong|coba|boleh|bisa)[, ]+)*"
    r"(?:kritik|nilai|review|evaluasi|beri\s+masukan\s+untuk)\s+"
    r"(?:(?:dulu|jujur)\s+)?(?:ide|rencana|argumen|pendapat|keputusan|"
    r"proposal|desain|kode|hasil|pilihan|asumsi|strategi)\b",
    re.I,
)
_CAPRI_REVIEW_END = re.compile(
    r"\b(?:setuju(?:\s*,\s*|\s+)(?:kan|nggak|enggak|gak|ga|tidak)|"
    r"(?:benar|bener)\s+kan|masuk\s+akal\s+(?:kan|nggak|gak|ga|tidak)|"
    r"menurutmu\s+(?:gimana|bagaimana))[?!. ]*$",
    re.I,
)
# Explicit overconfidence / release-readiness claims deserve a reasoned check,
# even when the user does not preface them with "menurutku".
_ASSERTIVE_CLAIM = re.compile(
    r"\b(?:satu|one)\s+(?:kali\s+)?(?:manual\s+)?"
    r"(?:tes|test|pengujian)\b.{0,100}\b"
    r"(?:cukup|membuktikan|menjamin|proves?|means?)\b"
    r"|\b(?:sekali\s+buka|dibuka\s+sekali)\b.{0,70}\b"
    r"(?:siap\s+(?:untuk\s+)?rilis|berarti\s+siap|sudah\s+siap)\b"
    r"|\b(?:sudah\s+aman\s+untuk\s+rilis|siap\s+(?:untuk\s+)?rilis|"
    r"pasti\s+berhasil|tidak\s+mungkin\s+gagal|all\s+tests\s+pass)\b",
    re.I,
)
CAPRI_CLAIM_HINT = (
    "Jangan menganggap klaim benar hanya karena terdengar yakin. "
    "Uji bukti dan asumsi, sebut risiko atau verifikasi yang masih kurang; "
    "jika bukti cukup, akui tanpa mencari-cari kesalahan."
)
CAPRI_CLAIM_COMPACT_HINT = (
    "Uji bukti dan asumsi; sebut risiko/verifikasi yang kurang; "
    "akui jika bukti cukup."
)
_REPEATABLE_OPENING = re.compile(
    r"^\s*(?:wah|nah|oke|hmm|heh|hah|menarik|aku\s+paham|aku\s+ngerti|"
    r"betul|benar|setuju|sip|yah|waduh)\b", re.I,
)


CAPRI_REVIEW_HINT = (
    "Sebut posisi dulu. Pakai 'bener' hanya jika setuju. "
    "Tanggapi klaim yang sama. Beri alasan konkret dan satu saran."
)


_UNGROUNDED_ACTIVITY = re.compile(
    r"\b(?:aku|saya)\s+(?:tadi\s+|lagi\s+|sedang\s+|baru\s+)?"
    r"(?:nonton(?:in)?\s+(?:video|film)|memutar(?:kan)?\s+musik"
    r"|jalan-jalan\s+di\s+dunia\s+maya|berkeliling\s+di\s+dunia\s+maya"
    r"|menjelajah\s+internet)\b",
    re.I,
)
_UNREASONED_AGREEMENT = re.compile(
    r"^\s*(?:iya|ya|betul|benar|setuju)"
    r"(?:[!,.\s]+(?:benar|banget|sekali|setuju))*[!.,\s]*$",
    re.I,
)

_REPEATED_PROMPT = re.compile(
    r"\b(?:apa\s+kabar|ada\s+yang\s+bisa|mau\s+(?:ngobrol|bahas|cerita)|"
    r"apa\s+yang\s+(?:mau|ingin)\s+dibahas|film\s+atau\s+game)\b",
    re.I,
)


def social_turn_type(text: str, *, character_id: str) -> str:
    """Classify narrow chat moments, never tool intents or quoted payloads."""
    if character_id not in ("satou", "capri"):
        return "ordinary"
    if type(text) is not str or not 1 <= len(text) <= 450:
        return "ordinary"
    stripped = text.strip()
    # Apply social hints only when the message is not a technical question,
    # a quoted transcript, code, or a request for device operations.
    if (stripped.startswith(("/", "!", ">", '"', "'", chr(96)))
            or "\n" in stripped or len(stripped) > 220):
        return "ordinary"
    if re.search(
        r"\b(?:buka|ambil|hapus|pindah|rekam|screenshot|layar|kamera|file|dokumen)\b",
        stripped, re.I,
    ):
        return "ordinary"
    other_name = "capri" if character_id == "satou" else "satou"
    if (_SIMPLE_GREETING.fullmatch(stripped)
            and re.search(r"\b" + other_name + r"\b", stripped, re.I)):
        return "wrong_greeting"
    if _PRESENCE_CHECK.fullmatch(stripped):
        return "presence_check"
    if _IDLE_CHAT.fullmatch(stripped):
        return "idle_chat"
    if _OPINION_START.match(stripped) and "?" not in stripped:
        return "opinion"
    if _BORED.search(stripped) and _SELF.search(stripped) and "?" not in stripped:
        return "boredom"
    if _NEWS.search(stripped) and _NEWS_CONTEXT.search(stripped) and "?" not in stripped:
        return "shared_news"
    if _SIMPLE_GREETING.fullmatch(stripped):
        return "greeting"
    return "ordinary"


def capri_review_hint(text: str) -> str:
    """Fixed guidance for opinion and review turns, independent of tool routing."""
    if type(text) is not str or not 1 <= len(text) <= 450:
        return ""
    text = text.strip()
    if (text.startswith(("/", "!", ">", '"', "'", "“", "‘", "`", "{", "["))
            or "\n" in text or "\r" in text):
        return ""
    if _CAPRI_REVIEW_START.match(text) or _CAPRI_REVIEW_END.search(text):
        return CAPRI_REVIEW_HINT
    if _ASSERTIVE_CLAIM.search(text) and "?" not in text:
        return CAPRI_CLAIM_HINT
    if social_turn_type(text, character_id="capri") == "opinion":
        from satou.core.capri_conversation_pacing_h39ne1f4 import conversation_mode
        if conversation_mode(text) != "evaluate_target":
            return CAPRI_REVIEW_HINT
    return ""


_PUBLIC_HINTS = {
    "greeting": (
        "Hanya sapaan: balas santai 1 kalimat khas karakter, bukan "
        "'ada yang bisa dibantu?' atau pertanyaan basa-basi."
    ),
    "wrong_greeting": (
        "Pengguna menyapamu dengan nama karakter lain. Koreksi lembut "
        "dengan namamu sendiri saat menyapa balik, tanpa ikut salah nama."
    ),
    "boredom": (
        "Pengguna bosan ingin ditemani: mulai satu obrolan mini yang "
        "konkret, bukan bertanya balik atau memberi menu topik. "
        "Jawab 1-2 kalimat santai."
    ),
    "shared_news": (
        "Pengguna berbagi kabar sesuatu selesai. Tanggapi detail "
        "kelegaan atau pencapaiannya singkat; tak perlu wawancara lanjutan."
    ),
    "presence_check": (
        "Jawab singkat bahwa kamu sedang merespons di chat. "
        "Jangan mengaku sedang menonton, memutar musik atau menjelajah internet."
    ),
    "idle_chat": (
        "Pengguna sedang santai; tanggapi natural dan singkat. "
        "Jangan memberi menu topik atau melempar pertanyaan rutin."
    ),
    "opinion": (
        "Tinjau alasan pendapatnya: bila lemah kritik spesifik, "
        "bila masuk akal setujui dengan alasan. Jangan otomatis kontra."
    ),
}


# Fixed public alternatives used only when the full cue exceeds the persona
# budget. Keep the specific intent, not a truncated sentence.
_COMPACT_PUBLIC_HINTS = {
    "greeting": "Balas sapaan santai 1 kalimat khas karakter, tanpa basa-basi.",
    "wrong_greeting": "Koreksi lembut nama karakter dan sapa balik.",
    "boredom": (
        "Temani dengan obrolan mini konkret, bukan menu topik atau "
        "tanya balik. Jawab santai 1-2 kalimat."
    ),
    "shared_news": "Tanggapi pencapaian atau kelegaan singkat, bukan wawancara.",
    "presence_check": "Sedang merespons di chat; jangan karang aktivitas.",
    "idle_chat": "Balas santai dan singkat, tanpa menu atau tanya rutin.",
    "opinion": "Tinjau alasan; kritik spesifik bila lemah, setujui bila masuk akal.",
}


def local_character_identity_reply(text: str, *, character_id: str) -> str | None:
    """Only correct a short, exact wrong-character greeting locally.

    The wrong name never enters cloud conversation history, preventing the
    model from mistaking that character name for the user's name later.
    All other inputs pass through their normal model/privacy pathways.
    """
    if social_turn_type(text, character_id=character_id) != "wrong_greeting":
        return None
    if character_id == "capri":
        return "Hei! Aku Capri, bukan Satou 😄 Senang kamu mampir."
    if character_id == "satou":
        return "Hei, aku Satou, bukan Capri. Senang kamu di sini."
    return None


def public_turn_hint(text: str, *, character_id: str,
                     previous_assistant: str = "",
                     compact: bool = False) -> str:
    """Only pre-authored public instructions, never quotes from user input."""
    kind = social_turn_type(text, character_id=character_id)
    hints = _COMPACT_PUBLIC_HINTS if compact else _PUBLIC_HINTS
    hint = hints.get(kind, "")
    if (kind in {"greeting", "boredom", "shared_news", "idle_chat"}
            and type(previous_assistant) is str
            and 0 < len(previous_assistant) <= 550
            and (previous_assistant.count("?") >= 1
                 or _REPEATED_PROMPT.search(previous_assistant))):
        hint += (
            " Balasan sebelumnya sudah bertanya; jangan bertanya lagi."
            if compact else
            " Balasan sebelumnya sudah bertanya; sekarang tanggapi tanpa pertanyaan."
        )
    return hint


def capri_reply_variation_hint(previous_assistant: str) -> str:
    """A fixed cue to vary the next opening without quoting prior dialogue."""
    if (type(previous_assistant) is str and 1 <= len(previous_assistant) <= 550
            and _REPEATABLE_OPENING.match(previous_assistant)):
        return "Jangan ulang pembuka; pilih pembuka berbeda dan langsung ke detail baru."
    return ""


def social_reply_review(text: str, reply: str, *,
                        character_id: str) -> tuple[str, ...]:
    """Offline diagnostic flags only; never edit or block a model response."""
    kind = social_turn_type(text, character_id=character_id)
    if type(reply) is not str:
        return ("invalid_reply",)
    flags = []
    if kind in {"greeting", "boredom", "shared_news", "idle_chat"}:
        if _REPEATED_PROMPT.search(reply):
            flags.append("generic_followup")
        if kind == "boredom" and reply.count("?") >= 2:
            flags.append("multiple_questions")
        if kind == "boredom" and "?" in reply and (
            _TOPIC_MENU.search(reply)
            or (re.search(r"\b(?:film|serial|musik|game|pizza|meme|topik)\b",
                          reply, re.I)
                and re.search(r"\b(?:atau|pilih|mau)\b", reply, re.I))
        ):
            flags.append("topic_menu")
    # Diagnostic flags are descriptive heuristics; not proof of dishonesty
    # or logical incorrectness, and never rewrite the provider response.
    if kind == "presence_check" and _UNGROUNDED_ACTIVITY.search(reply):
        flags.append("invented_self_activity")
    if kind == "idle_chat" and "?" in reply:
        flags.append("idle_followup_question")
    if (character_id == "capri"
            and capri_review_hint(text)
            and _UNREASONED_AGREEMENT.fullmatch(reply)):
        flags.append("unreasoned_agreement")
    if kind == "wrong_greeting" and character_id.lower() not in reply.lower():
        flags.append("missing_name_correction")
    return tuple(flags)
