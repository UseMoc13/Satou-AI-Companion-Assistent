"""Conservative contextual expansion for an internet search.

Uses only previous USER messages. Does not reuse assistant replies or private
SQLite memories, and never sends context without showing the final query.
"""
from __future__ import annotations

import re

_GAME = re.compile(r"\b(?i:game|gim|permainan)\s+([A-Za-z][A-Za-z0-9:_'-]{2,}(?:\s+[A-Z][A-Za-z0-9:_'-]+){0,2})")
_FOLLOWUP = re.compile(
    r"\b(?:banner|operator|karakter|character|patch|update|event|rilis|"
    r"release|dlc|selanjutnya|berikutnya|tersebut|itu|kapan|tahun berapa)\b", re.I
)
_STOP = frozenset({"apa", "itu", "yang", "mirip", "dengan", "tentang", "kapan", "rilis", "adalah"})
# Recognize a clearly named current topic *before* inheriting older context.
# These generic patterns support games, libraries, software, books and people.
_TOPIC_PHRASE = re.compile(
    r"^\\s*(?:apa\\s+itu|jelaskan(?:\\s+tentang)?|ceritakan(?:\\s+tentang)?|"
    r"mengenai|tentang|tanggal\\s+rilis|kapan\\s+rilis|release\\s+date)"
    r"\\s+(?:game\\s+|gim\\s+|permainan\\s+)?(.+?)\\s*[?.!]*$", re.I
)
_TOPIC_TITLE = re.compile(r"\\b[A-Z][a-z]{2,}(?:\\s+[A-Z][a-z]{2,}){1,3}\\b")
_TOPIC_STOP = frozenset({
    "apa", "kapan", "siapa", "berapa", "cari", "tolong", "jelaskan",
    "apakah", "bisa", "game", "genre", "tanggal", "tahun", "apa itu",
    "banner", "operator", "november", "desember", "januari", "februari",
    "maret", "april", "mei", "juni", "juli", "agustus", "september",
    "oktober", "tersebut", "berikutnya", "selanjutnya", "rilisnya",
})


def _has_explicit_topic(question: str) -> bool:
    """Whether the question independently identifies its object.

    Follow-up pronouns such as 'rilisnya?' are not an object, while 'apa
    itu Hollow Knight' or 'kapan Hollow Knight rilis?' are. No title
    dictionary is maintained, and no previous assistant output is trusted.
    """
    if _GAME.search(question):
        return True
    match = _TOPIC_PHRASE.search(question)
    if match:
        subject = match.group(1).strip(" ?.!,")
        if subject and subject.casefold() not in _TOPIC_STOP and not re.fullmatch(
            r"(?:ini|itu|tersebut|yang\\s+berikutnya|berikutnya|selanjutnya|rilisnya)",
            subject, re.I,
        ):
            return True
    # Remove question-start words before looking for capitalized names.
    normalized = re.sub(r"^\\s*(?:apa|kapan|siapa|jelaskan|tolong|apakah)\\s+",
                        "", question, flags=re.I)
    candidates = _TOPIC_TITLE.findall(normalized)
    if any(c.split()[0].casefold() not in _TOPIC_STOP for c in candidates):
        return True
    # Explicit single-token names often occur before the release predicate.
    starter = re.match(r"^\\s*([A-Z][a-zA-Z0-9_-]{3,})\\s+.*"
                       r"\\b(?:rilis|release|banner|jadwal)\\b", question)
    return bool(starter and starter.group(1).casefold() not in _TOPIC_STOP)


def resolve_search_context(question: str, history) -> tuple[str, str]:
    """Return (search question, explicit previous user game title or '')."""
    if (not isinstance(question, str) or not _FOLLOWUP.search(question)
            or not isinstance(history, (list, tuple))):
        return question, ""
    # "DLC Hollow Knight Silksong" already names the desired subject.
    # Never mix it with a different game mentioned previously.
    explicit_dlc = re.search(
        r"\b(?:dlc|expansion|ekspansi)\s+([A-Za-z][A-Za-z0-9_-]{2,})",
        question, re.I,
    )
    if explicit_dlc and explicit_dlc.group(1).casefold() not in {
        "baru", "terbaru", "berikutnya", "selanjutnya", "rilis", "untuk",
    }:
        return question, ""
    # A newly specified topic always overrides earlier game discussions.
    # This prevents cross-topic queries (and needless paid provider fallbacks).
    if _has_explicit_topic(question):
        return question, ""
    for turn in reversed((history or [])[-12:]):
        if not isinstance(turn, dict) or turn.get("role") != "user":
            continue
        previous = str(turn.get("content", ""))
        match = _GAME.search(previous)
        if not match:
            continue
        title = match.group(1).strip().rstrip(".,?!")
        if not title or title.lower() in _STOP:
            continue
        # If the current question already specifies that title, do not append.
        if re.search(r"(?<!\w)" + re.escape(title) + r"(?!\w)", question, re.I):
            return question, ""
        # Do not force history into a question naming a different game.
        current_game = _GAME.search(question)
        if current_game:
            return question, ""
        return (question.strip() + " " + title).strip(), title
    return question, ""
