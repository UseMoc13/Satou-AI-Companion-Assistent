"""E5g-d2: opt-in, offline contextual Whisper hints and selective review.

No LLM, network, audio, storage, user-phrase persistence, model training,
or automatic transcript rewriting. Domain hints are curated static strings.
Unconfirmed Whisper output is NEVER used as an authoritative topic signal.
"""
from __future__ import annotations

import re

TOPIC_AUTO = "auto"
TOPIC_NONE = "none"
TOPIC_PROGRAMMING = "programming"
TOPIC_GAMES = "games"
ALLOWED_TOPICS = frozenset({
    TOPIC_AUTO, TOPIC_NONE, TOPIC_PROGRAMMING, TOPIC_GAMES,
})

# A deliberately small and public built-in vocabulary, not user memory.
# User-specific additions need the separately approved E5g-e lexicon.
_TOPIC_TERMS: dict[str, tuple[str, ...]] = {
    TOPIC_PROGRAMMING: (
        "Java", "JavaScript", "Node.js", "HTML", "CSS", "GitHub",
        "PostgreSQL", "Laravel",
    ),
    TOPIC_GAMES: (
        "Hollow Knight", "Silksong", "Team Cherry", "Dead Cells",
        "Blasphemous", "Ori",
    ),
}
MAX_HINTS = 8
MAX_PROMPT_CHARS = 240
MAX_VERIFIED_CHARS = 500
VERIFIED_CONTEXT_TURNS = 2

# These signal topic ONLY when explicitly confirmed with F8 or typed with
# F7. They never become automatic corrections or learned aliases.
_PROGRAM_MARKERS = frozenset({
    "python", "java", "javascript", "pemrograman", "programming",
    "github", "laravel", "postgresql", "html", "css", "nodejs",
    "node", "coding",
})
# A generic "game" or a novel unknown title (e.g. "game ZELE")
# is NOT sufficient to bias Whisper toward Hollow Knight.
_KNOWN_GAME_ANCHORS = (
    "hollow knight", "silksong", "dead cells", "team cherry",
    "blasphemous",
)


def valid_context_topic(topic: object) -> str:
    """Refuse unexpected config values before choosing any hints."""
    if type(topic) is not str or topic not in ALLOWED_TOPICS:
        raise ValueError("SATOU_STT_CONTEXT_TOPIC must be auto, none, programming or games")
    return topic


def topic_from_verified_text(text: object) -> str | None:
    """Derive only a coarse category; do not retain a typed utterance."""
    if type(text) is not str or not text or len(text) > MAX_VERIFIED_CHARS:
        return None
    tokens = set(re.findall(r"[a-z0-9]+", text.casefold()))
    coding = bool(tokens & _PROGRAM_MARKERS)
    folded = text.casefold()
    gaming = any(
        re.search(r"(?<!\w)" + re.escape(anchor) + r"(?!\w)", folded)
        for anchor in _KNOWN_GAME_ANCHORS
    )
    if coding == gaming:  # no clue, or cross-topic / ambiguous
        return None
    return TOPIC_PROGRAMMING if coding else TOPIC_GAMES


def append_topic_hints(base_prompt: object, topic: str | None) -> str:
    """Keep the caller's original prompt verbatim, append bounded hints.

    The user's explicitly supplied initial_prompt is never shortened.
    If there is insufficient room, omit contextual hints entirely.
    """
    if type(base_prompt) is not str:
        return ""
    if topic not in _TOPIC_TERMS or not base_prompt.strip():
        return base_prompt
    if len(base_prompt) >= MAX_PROMPT_CHARS:
        return base_prompt
    # Honor an existing term without duplicating it in the Whisper prompt.
    additions: list[str] = []
    for term in _TOPIC_TERMS[topic]:
        # Exact phrase with token boundaries: Java must not be considered
        # present simply because the prompt includes "JavaScript".
        escaped = re.escape(term.casefold())
        if re.search(r"(?<!\w)" + escaped + r"(?!\w)", base_prompt.casefold()):
            continue
        if len(additions) >= MAX_HINTS:
            break
        candidate = ", ".join(additions + [term])
        proposed = base_prompt.rstrip().rstrip(".") + ". " + candidate + "."
        if len(proposed) > MAX_PROMPT_CHARS:
            break
        additions.append(term)
    if not additions:
        return base_prompt
    return base_prompt.rstrip().rstrip(".") + ". " + ", ".join(additions) + "."


class SessionSTTHints:
    """Ephemeral domain-only state; one instance per explicit voice session."""

    def __init__(self, *, enabled: bool = False, topic: str = TOPIC_AUTO):
        self.enabled = enabled is True
        self.configured_topic = valid_context_topic(topic)
        self._confirmed_topic: str | None = None
        self._remaining = 0

    def note_confirmed(self, text: str) -> None:
        """Called only after F7 typed or F8 explicitly accepted a transcript."""
        if not self.enabled or self.configured_topic != TOPIC_AUTO:
            return
        inferred = topic_from_verified_text(text)
        # No new evidence must not keep an old topic alive forever.
        if inferred is None:
            self._remaining = max(0, self._remaining - 1)
            if self._remaining == 0:
                self._confirmed_topic = None
            return
        self._confirmed_topic = inferred
        self._remaining = VERIFIED_CONTEXT_TURNS

    def prompt_for_next_utterance(self, original: str) -> str:
        """One bounded, deterministic and O(1) hint selection per STT call."""
        if not self.enabled:
            return original
        topic = self.configured_topic
        if topic == TOPIC_AUTO:
            topic = self._confirmed_topic if self._remaining > 0 else TOPIC_NONE
            if self._remaining > 0:
                self._remaining -= 1
                if self._remaining == 0:
                    self._confirmed_topic = None
        return append_topic_hints(original, topic)


# Only specific observed, *meaning-changing* ambiguities. A new, unknown
# proper name is NOT automatically 'wrong', and no guess is a correction.
# The original transcript remains fully intact for F8/F7/F9/ESC.
_JAVA_SCRAPE = re.compile(r"\bjava\s+scrap(?:e|ing)?\b", re.IGNORECASE)
_SUSPECT_COMPARISON = re.compile(r"\b(?:perbedaan|bandingkan|beda)\b", re.IGNORECASE)
_SUSPECT_NOUN = re.compile(r"\b(?:jawabah|jawbah|jafa\s+script)\b", re.IGNORECASE)
_SUSPECT_GAME_VERB = re.compile(
    r"^\s*apakah\s+(?:memutahu|motau|motahu)\s+(?:game|permainan)\b",
    re.IGNORECASE,
)


def selective_review_reason(text: object) -> str | None:
    """Return reason code, NOT an invented correction or confidence score.

    This function is only a limited smoke-tested guard. It does NOT solve
    general Indonesian phonetic misrecognition or unknown proper names.
    """
    if type(text) is not str or len(text) > 500:
        return None
    if _SUSPECT_GAME_VERB.search(text):
        return "ambiguous_game_question"
    if _SUSPECT_COMPARISON.search(text):
        if _SUSPECT_NOUN.search(text) and re.search(
            r"\b(?:python|java|javascript)\b", text, re.IGNORECASE
        ):
            return "ambiguous_comparison_term"
        if _JAVA_SCRAPE.search(text):
            return "ambiguous_java_term"
    return None
