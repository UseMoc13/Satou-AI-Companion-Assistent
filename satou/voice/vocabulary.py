"""Local personal vocabulary for Whisper hints and auditable candidate aliases.

The complete catalog is for lookup; NEVER inject hundreds of unrelated terms
into every audio request. No guessed alias is silently substituted.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "vocabulary" / "custom_vocabulary.json"
MAX_HOTWORDS = 16
MAX_CHARS = 320


def load_vocabulary(path: Path | str = DEFAULT_PATH) -> dict[str, Any]:
    """Load local catalog; return empty hints rather than failing microphone input."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("groups"), dict):
            raise ValueError("Invalid vocabulary schema")
        return data
    except (OSError, ValueError, UnicodeError) as exc:
        print(f"[Satou] Vocabulary unavailable: {exc}")
        return {"groups": {}, "pinned_hotwords": [], "confirmed_aliases": [], "suggested_aliases": []}


def load_personal_vocabulary(
    path: Path | str = DEFAULT_PATH,
    learned_path: Path | str | None = None,
) -> dict[str, Any]:
    """Combine bundled terms with approved local aliases, without editing git data."""
    from satou.voice.vocabulary_learning import DEFAULT_PATH as LEARNED_PATH, read_learned_aliases

    data = load_vocabulary(path)
    overlay = read_learned_aliases(LEARNED_PATH if learned_path is None else learned_path)
    if not overlay:
        return data

    known = {
        term.casefold()
        for group in data.get("groups", {}).values()
        if isinstance(group, list)
        for term in group
        if isinstance(term, str)
    }
    original = [
        item for item in data.get("confirmed_aliases", [])
        if isinstance(item, dict)
    ]
    taken = {item.get("heard", "").casefold() for item in original if isinstance(item.get("heard"), str)}
    for item in overlay:
        if item["canonical"].casefold() in known and item["heard"].casefold() not in taken:
            original.append(item)
            taken.add(item["heard"].casefold())
    data["confirmed_aliases"] = original
    return data


def vocabulary_stats(data: dict[str, Any]) -> dict[str, int]:
    groups = data.get("groups", {})
    return {
        "categories": len(groups),
        "entries": sum(len(v) for v in groups.values() if isinstance(v, list)),
        "pinned": len(data.get("pinned_hotwords", [])),
    }


def whisper_hotwords(
    data: dict[str, Any], *, max_words: int = MAX_HOTWORDS, max_chars: int = MAX_CHARS
) -> str:
    """Use a small explicit allowlist, not the entire catalogue.

    This is deliberately stable and does not learn automatically from unknown speech.
    """
    if max_words <= 0 or max_chars <= 0:
        return ""
    known = {
        phrase.casefold()
        for phrases in data.get("groups", {}).values()
        if isinstance(phrases, list)
        for phrase in phrases
        if isinstance(phrase, str)
    }
    chosen: list[str] = []
    seen: set[str] = set()
    for candidate in data.get("pinned_hotwords", []):
        if not isinstance(candidate, str):
            continue
        term = " ".join(candidate.split())
        folded = term.casefold()
        if not term or folded not in known or folded in seen or "," in term or "\n" in term:
            continue
        trial = ", ".join([*chosen, term])
        if len(trial) > max_chars:
            break
        seen.add(folded)
        chosen.append(term)
        if len(chosen) >= max_words:
            break
    return ", ".join(chosen)


def alias_candidates(text: str, data: dict[str, Any]) -> list[dict[str, str]]:
    """Return *suggestions only*, never change a transcript without user consent.

    Match full phrases at word boundaries; a contextual keyword must be present
    for seeded (unconfirmed) guesses. Confirmed aliases remain explicit suggestions.
    """
    import re

    found: list[dict[str, str]] = []
    seen_aliases: set[str] = set()
    for source, confirmed in (("confirmed_aliases", True), ("suggested_aliases", False)):
        for item in data.get(source, []):
            if not isinstance(item, dict):
                continue
            heard, canonical = item.get("heard"), item.get("canonical")
            if not isinstance(heard, str) or not isinstance(canonical, str) or not heard.strip():
                continue
            if heard.strip().casefold() in seen_aliases:
                continue
            pattern = r"(?<!\w)" + re.escape(heard.strip()) + r"(?!\w)"
            if not re.search(pattern, text, flags=re.IGNORECASE):
                continue
            contexts = item.get("context", [])
            if not confirmed and (
                not isinstance(contexts, list)
                or not any(
                    isinstance(word, str) and re.search(
                        r"(?<!\w)" + re.escape(word) + r"(?!\w)", text, flags=re.IGNORECASE
                    )
                    for word in contexts
                )
            ):
                continue
            seen_aliases.add(heard.strip().casefold())
            found.append({"heard": heard, "canonical": canonical, "source": source})
    return found
