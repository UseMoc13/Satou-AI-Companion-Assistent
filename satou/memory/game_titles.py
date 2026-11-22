"""Conservative game-title cleanup shared by review and live dialogue.

Only cosmetic normalization: "game hollow knight" -> "Hollow Knight".
No model inference, internet lookup, fuzzy entity resolution, or DB mutation.
"""


def normalize_game_title(value):
    if type(value) is not str:
        return None
    title = " ".join(value.strip(" .!").split())
    if not title or len(title) > 70:
        return None
    # The Indonesian generic introducer "main game X" is not part of X.
    # Keep legitimate titles that begin "Game of ..." unchanged.
    if title.casefold().startswith("game "):
        remaining = title[5:].strip()
        if remaining and not remaining.casefold().startswith("of "):
            title = remaining
    if not title or title.casefold() in {"game", "bermain game", "main game"}:
        return None
    if title.islower():
        title = title.title()
    return title
