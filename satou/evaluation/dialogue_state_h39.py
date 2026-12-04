"""H39-B3.12: offline dialogue-state diagnostics for a synthetic game exchange.

Heuristics, NOT a model-facing conversation state store or a factual validator.
No writes, model calls, tools, screen capture, or reading private user history.
The known titles are a *test vocabulary*, not recommended games or an ontology.
"""
from __future__ import annotations

from dataclasses import dataclass
import re


# Closed vocabulary of titles occurring in owner evaluation logs and fixtures.
# A game outside this set should be marked "unknown", NOT "no game".
_KNOWN_GAME_TITLES = (
    ("red dead redemption 2", "Red Dead Redemption 2"),
    ("cyberpunk 2077", "Cyberpunk 2077"),
    ("stardew valley", "Stardew Valley"),
    ("hollow knight", "Hollow Knight"),
    ("genshin impact", "Genshin Impact"),
    ("minecraft", "Minecraft"),
    ("arknights", "Arknights"),
    ("valorant", "Valorant"),
    ("celeste", "Celeste"),
    ("stray", "Stray"),
    ("hades", "Hades"),
)
# Standalone "Cyberpunk" may be shorthand, but could refer to another medium.
# Do not infer a specific game title from a genre or fictional world.
_ASK_PREF = re.compile(
    r"\b(?:genre|selera|lebih suka|mau (?:yang|game)|"
    r"pengin (?:yang|game)|santai atau|action atau|underrated)\b", re.I,
)
_CHOICE_CLAIM = re.compile(
    r"\b(?:aku|saya)\s+(?:tadi\s+)?(?:pilih|memilih|menyarankan|"
    r"merekomendasikan|nyaranin)\b", re.I,
)


@dataclass(frozen=True)
class GameChoiceState:
    """Known observations only; unknown is kept distinct from none."""

    kind: str = "not_observed"  # not_observed | clarification | named_choice | unknown
    title: str = ""


def known_game_titles(text: str) -> tuple[str, ...]:
    if not isinstance(text, str):
        return ()
    found = []
    for name, display in _KNOWN_GAME_TITLES:
        pattern = r"(?<!\w)" + re.escape(name) + r"(?!\w)"
        if re.search(pattern, text, re.I):
            found.append(display)
    return tuple(found)


def observe_game_choice(response: str) -> GameChoiceState:
    """Observe a short model answer without inventing unspecified game titles."""
    if not isinstance(response, str):
        raise TypeError("response must be a string")
    games = known_game_titles(response)
    if len(games) == 1:
        return GameChoiceState("named_choice", games[0])
    if len(games) > 1:
        return GameChoiceState("unknown")
    if "?" in response and _ASK_PREF.search(response):
        return GameChoiceState("clarification")
    return GameChoiceState("unknown")


def review_game_followup(
    previous: GameChoiceState, response: str,
) -> tuple[str, ...]:
    """Review a reason answer against *observed* preceding choice state.

    A missing title is unknown, not evidence of a contradiction. Following
    one game recommendation, pronoun-only reasons can be valid.
    """
    if not isinstance(previous, GameChoiceState):
        raise TypeError("previous must be GameChoiceState")
    if not isinstance(response, str):
        raise TypeError("response must be str")
    mentioned = known_game_titles(response)
    flags = []
    if previous.kind == "clarification":
        if mentioned or _CHOICE_CLAIM.search(response):
            flags.append("possible_invented_prior_choice")
    elif previous.kind == "named_choice" and previous.title:
        if mentioned and previous.title not in mentioned:
            flags.append("possible_changed_game_reference")
    if response.count("?") > 1:
        flags.append("multiple_questions_in_followup")
    return tuple(flags)


def review_game_choice_question_count(response: str) -> tuple[str, ...]:
    """A short small-talk clarification is fine; repeated questioning is reviewable."""
    if not isinstance(response, str):
        raise TypeError("response must be str")
    return ("multiple_questions_in_game_choice",) if response.count("?") > 1 else ()
