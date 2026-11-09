"""E5g-b: conservative offline English-vs-Indonesian TTS phrase routing.

Classifies *already cleaned* speech chunks. No LLM, network, downloads,
user-language inference or raw text storage. Ambiguous and mixed-language
chunks stay on the existing Indonesian Piper voice.
"""
from __future__ import annotations

import re

_WORDS = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")

# Use common grammar words, NOT isolated technical names such as Python,
# Java, Windows and framework (common in ordinary Indonesian sentences).
_ENGLISH = frozenset({
    "a", "an", "the", "and", "or", "is", "are", "was", "were",
    "will", "would", "could", "should", "can", "can't", "cannot",
    "i", "you", "your", "we", "they", "them", "this", "that",
    "these", "those", "it", "its", "with", "without", "from",
    "between", "into", "about", "because", "while", "there",
    "here", "when", "where", "what", "why", "how", "which",
    "please", "explain", "means", "mean", "does", "do", "did",
    "has", "have", "had", "not", "don't", "isn't", "of", "to",
    "language", "programming", "different", "difference", "works",
    "use", "used", "using", "computer", "code", "example", "simple",
    "love", "hello", "thanks", "thank",
})
_INDONESIAN = frozenset({
    "yang", "dan", "atau", "ini", "itu", "adalah", "dengan",
    "dari", "untuk", "dalam", "pada", "sebagai", "seperti",
    "bisa", "tidak", "bukan", "juga", "lebih", "karena",
    "saya", "aku", "kamu", "kita", "mereka", "apa", "bagaimana",
    "jelaskan", "perbedaan", "bahasa", "saat", "sebuah", "suatu",
    "adanya", "namun", "tetapi", "jadi", "kalau", "maka",
})


def speech_phrase_language(text: str) -> str:
    """Choose 'en' only for clearly English complete phrases.

    Never infer an English voice from one English technical word.
    A sentence containing regular Indonesian function words
    deliberately stays Indonesian, even if it contains 1-3 English
    terms. No probabilistic model and no individual-word swapping.
    """
    if type(text) is not str or not text or len(text) > 1000:
        return "id"
    words = [m.group().casefold() for m in _WORDS.finditer(text)]
    if len(words) < 3:
        return "id"
    english = sum(w in _ENGLISH for w in words)
    indonesian = sum(w in _INDONESIAN for w in words)
    if indonesian:
        return "id"
    if english >= 3 and english * 2 >= len(words):
        return "en"
    # Very short English clauses ("I love Python") can have only two
    # markers, but require at least one unambiguous English function word.
    if (len(words) <= 4 and english >= 2 and
            english * 2 >= len(words) and
            any(w in {"i", "you", "we", "the", "is", "are",
                      "how", "what", "your", "please"} for w in words)):
        return "en"
    return "id"
