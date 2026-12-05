"""H39-NE1F.7: local, bounded, one-shot Capri guided speech interaction.

The full original answer is displayed before the initial spoken question.
An existing answer is held in RAM for at most four minutes. A short human
choice via typed chat or verified F9 transcript chooses a spoken rendition;
it NEVER authorizes tools, calls a provider, reads files, or uploads content.
No invented conclusions: prefer an explicit conclusion from the answer,
otherwise use a short extractive passage without a meta-dialogue or new LLM.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from satou.voice.capri_chat_speech_h39ne1f6 import _spoken_preview

PROMPT = (
    "Jawaban lengkapnya sudah ada di chat. "
    "Mau aku bacakan kesimpulannya, penjelasan lengkap, atau cuplikannya?"
)
_TTL_SECONDS = 240.0
_MAX_ANSWER_CHARS = 12000  # Match managed ChatPanel wire display cap.
_MIN_ANSWER_CHARS = 500  # Include substantial technical replies, not only essays
_DIRECT_EXPLANATION = re.compile(
    r"(?i)\b(?:apa itu|jelaskan|penjelasan|terangkan|paparkan|uraikan|"
    r"bagaimana cara|gimana cara|apa versi|versi berapa|kesimpulannya)\b"
)
_HEADING = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:\d{1,2}[.)]\s*)?"
    r"(?:kesimpulan|ringkasan|intinya|conclusion)"
    r"\s*(?::|[-–—])?\s*(.*)$", re.I,
)
_NEXT_HEADING = re.compile(r"^\s*#{1,6}\s+")
_WHITESPACE = re.compile(r"\s+")

_CONCLUSION = frozenset({
    "kesimpulan", "kesimpulannya", "hasil kesimpulan",
    "hasil kesimpulannya", "ringkasan", "ringkasannya",
    "aku mau kesimpulan", "saya mau kesimpulan",
    "yang kesimpulan", "kesimpulan saja", "kesimpulan dulu",
    "singkat", "yang singkat", "mau kesimpulan", "pilih kesimpulan",
})
_PREVIEW = frozenset({
    "cuplikan", "cuplikannya", "mau cuplikan", "pilih cuplikan",
    "jelaskan cuplikan", "cuplikan saja", "sekilas",
    "aku mau cuplikan", "saya mau cuplikan",
    "yang cuplikan", "cuplikan dulu", "boleh cuplikan",
})
_FULL = frozenset({
    "lengkap", "full", "semua", "selengkapnya", "penjelasan lengkap",
    "jelaskan lengkap", "jelaskan full", "baca lengkap", "baca semua",
    "baca semuanya", "mau lengkap", "versi lengkap", "lanjut lengkap",
    "aku mau lengkap", "saya mau lengkap", "yang lengkap",
    "penjelasan lengkapnya", "jelaskan semuanya", "yang full",
    "jelaskan secara lengkap", "jelaskan dengan lengkap",
    "jelaskan lebih lengkap", "jelaskan selengkapnya",
    "tolong jelaskan secara lengkap", "tolong jelaskan dengan lengkap",
    "bacakan secara lengkap", "bacakan penjelasan lengkapnya",
    "bacakan semuanya", "bacakan versi lengkap",
    "baca seluruh penjelasan", "jelaskan seluruhnya",
    "uraikan secara lengkap", "terangkan secara lengkap",
    "lebih lengkap", "jelaskan lebih rinci", "penjelasan lebih lengkap",
})
_YES = frozenset({
    "ya", "iya", "yes", "boleh", "boleh lanjut", "lanjut",
    "mau", "mau full", "mau lengkap", "iya mau", "ya mau",
    "iya boleh", "oke", "ok", "silakan",
    "ya boleh", "iya lanjutkan", "iya jelaskan lengkap",
})
FOLLOW_UP = "Mau aku lanjutkan penjelasan lengkapnya?"
# Fail closed if the user references an explanation after its bounded
# Guided session has expired/not been created. Never let an ungrounded
# "jelaskan secara lengkap" be answered from unrelated cloud/persona history.
_ORPHAN_FULL = frozenset({
    "jelaskan secara lengkap", "jelaskan dengan lengkap",
    "jelaskan lebih lengkap", "jelaskan selengkapnya",
    "tolong jelaskan secara lengkap", "tolong jelaskan dengan lengkap",
    "penjelasan lengkap", "penjelasan lengkapnya", "jelaskan lengkap",
    "versi lengkap", "versi lengkapnya", "lebih lengkap",
    "bacakan penjelasan lengkapnya", "bacakan secara lengkap",
})
_ORPHAN_REPLY = (
    "Aku perlu tahu topik yang mau dilanjutkan supaya tidak salah sambung. "
    "Mau penjelasan lengkap tentang apa?"
)


def contextless_guided_followup(settings, text: str) -> str:
    """Fixed local clarification for an orphaned, exact full-answer request.

    Caller MUST first attempt the active Guided session. Not a new model
    prompt, not memory retrieval, and never an authorization to use tools.
    """
    if not guided_enabled(settings) or type(text) is not str or len(text) > 110:
        return ""
    normalized = _WHITESPACE.sub(" ", text.strip().casefold().strip(" \t.,!?"))
    return _ORPHAN_REPLY if normalized in _ORPHAN_FULL else ""


_NO = frozenset({
    "tidak", "nggak", "gak", "ga", "ngga", "enggak",
    "tidak usah", "nggak usah", "gak usah", "cukup",
    "udah cukup", "sudah cukup", "nanti", "skip", "batal",
    "gak dulu", "nggak dulu",
})


@dataclass(frozen=True)
class GuidedSpeechSession:
    answer: str
    stage: str
    expires_at: float


@dataclass(frozen=True)
class GuidedSpeechResolution:
    displayed: str
    spoken: str
    next_session: GuidedSpeechSession | None
    choice: str


def guided_enabled(settings) -> bool:
    return (
        getattr(settings, "character_id", None) == "capri"
        and getattr(settings, "capri_chat_speech_mode", "") == "guided"
    )


def _guided_preview(answer: str) -> str:
    """Make a safe spoken excerpt even from a long single-paragraph reply.

    The shared preview helper intentionally ignores lines >700 characters;
    a natural paragraph can be longer than that without being an unsafe blob.
    Only this Guided path gets the bounded text fallback. Never read links,
    source code, shell commands or machine-formatted content as speech.
    """
    if type(answer) is not str:
        return ""
    original = _spoken_preview(answer)
    if original:
        if len(original) <= 260:
            return original
        clipped = original[:259].rsplit(" ", 1)[0].rstrip(" ,;:.")
        return clipped + "." if clipped else ""
    if ("\n" in answer or "http://" in answer.lower()
            or "https://" in answer.lower()
            or "`" in answer or "|" in answer):
        return ""
    lead = answer.strip()
    if not lead or lead.startswith(("SELECT ", "INSERT ", "UPDATE ", "DELETE ",
                                    ">>>", "$ ", "{", "[")):
        return ""
    candidate = lead[:600].rsplit(" ", 1)[0].strip()
    spoken = _spoken_preview(candidate) if candidate else ""
    if len(spoken) <= 260:
        return spoken
    clipped = spoken[:259].rsplit(" ", 1)[0].rstrip(" ,;:.")
    return clipped + "." if clipped else ""


def start_guided_speech(settings, answer: str, *, now: float,
                        user_text: str | None = None):
    """Return (fixed opening question, bounded RAM-only session), or None."""
    if (not guided_enabled(settings) or type(answer) is not str or
            not _MIN_ANSWER_CHARS <= len(answer) <= _MAX_ANSWER_CHARS or
            type(now) not in (int, float) or now < 0):
        return None
    # Reject a short duplicated filler answer without excluding substantial
    # multi-paragraph technical replies or long cached answers.
    if user_text is None and len(answer) < 1000:
        sentences = [
            _WHITESPACE.sub(" ", part.strip().casefold())
            for part in re.split(r"(?<=[.!?])\\s+", answer)
            if len(part.strip()) >= 12
        ]
        if len(sentences) >= 8 and max(sentences.count(item) for item in set(sentences)) >= 8:
            return None
    # Direct explanations are normally spoken directly. A structured,
    # genuinely long technical answer may still offer local Guided choices.
    if type(user_text) is str and _DIRECT_EXPLANATION.search(user_text):
        from satou.core.capri_technical_prose_h39ne1f12 import technical_prose_required
        structured = bool(re.search(
            r"(?m)^\s*(?:#{1,6}\s|[-*]\s|\d+[.)]\s)", answer
        ))
        if not technical_prose_required(settings, user_text) or not structured:
            return None
    if not _guided_preview(answer):
        return None
    return PROMPT, GuidedSpeechSession(answer, "choose", float(now) + _TTL_SECONDS)


def _choice(text: str, stage: str) -> str:
    if type(text) is not str or not 1 <= len(text) <= 90 or "\n" in text or "\r" in text:
        return ""
    choice = _WHITESPACE.sub(" ", text.strip().casefold().strip(" \t.,!?"))
    if stage == "choose":
        if choice in {"1", "opsi 1", "opsi satu", "pilihan 1", "pilihan satu"}:
            return "conclusion"
        if choice in {"2", "opsi 2", "opsi dua", "pilihan 2", "pilihan dua"}:
            return "full"
        if choice in {"3", "opsi 3", "opsi tiga", "pilihan 3", "pilihan tiga"}:
            return "preview"
        if choice in _CONCLUSION:
            return "conclusion"
        if choice in _PREVIEW:
            return "preview"
        if choice in _FULL:
            return "full"
        if choice in _NO:
            return "decline"
    elif stage == "full_offer":
        if choice in {"1", "opsi 1", "opsi satu", "pilihan 1", "pilihan satu"}:
            return "full"
        if choice in {"2", "opsi 2", "opsi dua", "pilihan 2", "pilihan dua"}:
            return "decline"
        if choice in _FULL or choice in _YES:
            return "full"
        if choice in _NO:
            return "decline"
    return ""


def _conclusion_from_answer(answer: str) -> str:
    """Only extract explicit conclusion/ringkasan heading from original text."""
    lines = answer.splitlines()
    for index, raw in enumerate(lines):
        match = _HEADING.fullmatch(raw)
        if match is None:
            continue
        selected = [match.group(1)] if match.group(1).strip() else []
        for line in lines[index + 1:index + 7]:
            if _NEXT_HEADING.match(line):
                break
            if line.strip():
                selected.append(line)
            if len(selected) >= 3:
                break
        result = _spoken_preview("\n".join(selected))
        if result:
            return result
    return ""


def extract_companion_conclusion(answer: str) -> str:
    """Short extractive answer, no model, no invented facts or follow-up offer."""
    if type(answer) is not str or not answer.strip():
        return ""
    explicit = _conclusion_from_answer(answer)
    if explicit:
        return explicit[:280]
    for line in reversed(answer.splitlines()):
        clean = _WHITESPACE.sub(" ", line.strip().strip("*_# ")).strip()
        if (re.match(r"(?i)^(?:jadi|singkatnya|intinya|kesimpulannya|"
                     r"secara ringkas|secara keseluruhan)\b", clean)
                and 20 <= len(clean) <= 300
                and "https://" not in clean):
            return clean
    # Keep the wording of the existing answer rather than asking the model
    # to invent a fresh 'conclusion' or reading a disclaimer aloud.
    preview = _guided_preview(answer)
    sentences = re.split(r"(?<=[.!?])\s+", preview)
    short = " ".join(sentences[:2]).strip()
    if len(short) > 260:
        short = short[:260].rsplit(" ", 1)[0].rstrip(" ,;:.") + "."
    return short


def resolve_guided_speech(settings, session, text: str, *, now: float):
    """Consume a short, exact human choice; None lets normal chat proceed.

    Caller ALWAYS clears the old pending session when this returns None.
    A non-matching utterance is a fresh user request, not an instruction.
    No session survives expiration, config opt-out or character switch.
    """
    if (not guided_enabled(settings) or
            not isinstance(session, GuidedSpeechSession) or
            session.stage not in {"choose", "full_offer"} or
            type(now) not in (int, float) or
            now > session.expires_at or now < 0):
        return None
    choice = _choice(text, session.stage)
    if not choice:
        return None
    if choice == "decline":
        message = "Oke, penjelasan lengkapnya tetap ada di chat."
        return GuidedSpeechResolution(message, message, None, choice)
    if choice == "full":
        # The selected old answer IS the visible reply. Do not overwrite the
        # detailed technical text/markdown with an unrelated "Oke, aku
        # bacakan..." acknowledgement. No provider/model request is needed.
        return GuidedSpeechResolution(
            session.answer, session.answer, None, choice,
        )
    if choice == "preview":
        message = _guided_preview(session.answer)
        structured = ("\n" in session.answer or bool(
            re.search(r"(?m)^\s*(?:#{1,6}\s|[-*]\s|\d+[.)]\s|\\|)", session.answer)
        ))
        if not structured:
            return GuidedSpeechResolution(message, message, None, choice)
        spoken = message + "\n\n" + FOLLOW_UP if message else FOLLOW_UP
        next_session = GuidedSpeechSession(
            session.answer, "full_offer", session.expires_at,
        )
        return GuidedSpeechResolution(
            spoken, spoken, next_session, choice,
        )
    explicit = _conclusion_from_answer(session.answer)
    if explicit:
        message = explicit + "\n\n" + FOLLOW_UP
        next_session = GuidedSpeechSession(
            session.answer, "full_offer", session.expires_at,
        )
        return GuidedSpeechResolution(message, message, next_session, choice)
    if re.search(r"(?i)\b(?:postgresql|postgres|sql|query\s+plan|indeks)\b",
                 session.answer):
        excerpt = _guided_preview(session.answer)
        message = (
            "Aku belum menulis kesimpulan khusus. Ini cuplikan dari jawaban tadi, "
            "bukan kesimpulan baru: " + excerpt + "\n\n" + FOLLOW_UP
        )
        next_session = GuidedSpeechSession(
            session.answer, "full_offer", session.expires_at,
        )
        return GuidedSpeechResolution(message, message, next_session, choice)
    message = extract_companion_conclusion(session.answer)
    return GuidedSpeechResolution(message, message, None, choice)
