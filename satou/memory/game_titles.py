"""Conservative game title cleaning shared by memory review and dialogue.

Do not turn references such as "kedua gamenya" into permanent game names.
No external entity inference or silent SQLite migration is performed.
"""
from __future__ import annotations

import re


_ANAPHORA = re.compile(
    r"(?:"
    r"(?:kedua|dua)\s+(?:game|permainan)(?:nya|\s+(?:tersebut|itu|ini))?|"
    r"(?:game|permainan)\s+(?:ini|itu|tersebut|tadi)|"
    r"(?:kedua|dua)[- ]duanya|keduanya|dua-duanya|"
    r"bermain\s+game|main\s+game"
    r")",
    re.IGNORECASE,
)
_TEMPORAL_TAIL = re.compile(
    r"\s+(?:sekarang|saat ini|akhir[- ]akhir ini|belakangan ini)$",
    re.IGNORECASE,
)


def normalize_game_title(value):
    """Normalize names only; pronouns and generic game references fail closed.

    This routine operates on already extracted game-title fragments, not
    complete free-form statements. Trimming adverbs avoids treating a user's
    'main Hollow Knight sekarang' as a brand-new title.
    """
    if type(value) is not str:
        return None
    title = " ".join(value.strip(" .!").split())
    if not title or len(title) > 70 or _ANAPHORA.fullmatch(title):
        return None
    # Reject 'game ini / game tersebut' before stripping 'game'.
    # 'Ini' and 'Tersebut' are pronouns, not game titles.
    # 'main game Hollow Knight' is a common Indonesian construction.
    if title.casefold().startswith("game "):
        remaining = title[5:].strip()
        if remaining and not remaining.casefold().startswith("of "):
            title = remaining
    title = _TEMPORAL_TAIL.sub("", title).strip(" .!")
    if (not title or _ANAPHORA.fullmatch(title)
            or title.casefold() in {"game", "permainan", "bermain game", "main game"}):
        return None
    if title.islower():
        title = title.title()
    return title
