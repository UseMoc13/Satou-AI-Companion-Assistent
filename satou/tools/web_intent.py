"""Conservative entity disambiguation for search queries and snippets.

Never add private memory or use a model-generated query to access the network.
The original user question is retained for Qwen; these transformations only
clarify unambiguous game-title search intents.
"""
from __future__ import annotations

import re


def prepare_web_query(question: str) -> str:
    """Refine only well-defined entities, preserving other user questions."""
    q = question.strip()
    # ICEY is the title of a PC action game, not the company ICEY Games.
    if re.search(r"\bicey\b", q, re.I) and re.search(
        r"\b(game|gim|permainan|steam|pc|google|cari)\b", q, re.I
    ):
        return '"ICEY" 2016 action game PC Steam'
    # Explicit Silksong / DLC requests are never rewritten as base game.
    if (re.search(r"\bhollow knight\b", q, re.I)
            and not re.search(r"\b(silksong|dlc|sekuel|sequel)\b", q, re.I)
            and re.search(r"\b(tanggal rilis|kapan.*rilis|release date)\b", q, re.I)):
        return '"Hollow Knight" original game 2017 release date Team Cherry -Silksong'
    return q


def filter_web_results(question: str, results):
    """Remove plainly off-target titles, with no second search/API cost."""
    if re.search(r"\bicey\b", question, re.I) and re.search(
        r"\b(game|gim|permainan|steam|pc|google|cari)\b", question, re.I
    ):
        return [
            result for result in results
            if re.search(r"\bICEY\b", result.title, re.I)
            and not re.search(
                r"\b(ICEY Games|case unboxer|openbox|roblox|icey gaming)\b",
                result.title + " " + result.snippet, re.I
            )
        ]
    if (re.search(r"\bhollow knight\b", question, re.I)
            and not re.search(r"\b(silksong|dlc|sekuel|sequel)\b", question, re.I)
            and re.search(r"\b(tanggal rilis|kapan.*rilis|release date)\b", question, re.I)):
        return [
            result for result in results
            if not re.search(r"\bsilksong\b", result.title + " " + result.snippet, re.I)
        ]
    return results
