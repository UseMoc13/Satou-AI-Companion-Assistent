"""Conservative entity disambiguation for search queries and snippets.

Never add private memory or use a model-generated query to access the network.
The original user question is retained for Qwen; these transformations only
clarify unambiguous game-title search intents.
"""
from __future__ import annotations

import re
from urllib.parse import urlsplit

# The normal Indonesian possessive suffix makes "rilisnya" a natural
# release-date request too. Reuse this intent across query refinement
# and result filtering; never trigger an additional network request.
_RELEASE_QUESTION = re.compile(
    r"\b(?:tanggal\s+rilis(?:nya)?|kapan.{0,100}rilis(?:nya)?|release\s+date)\b",
    re.I,
)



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
            and _RELEASE_QUESTION.search(q)):
        return '"Hollow Knight" original PC game release date Team Cherry -Silksong'
    return q


def _factual_release_source(result) -> bool:
    """Avoid fan-made fiction and platform-only evidence for a launch date."""
    host = (urlsplit(result.url).hostname or "").lower()
    if "fanon" in host or re.search(r"\bfanon\b", result.title, re.I):
        return False
    snippet = result.snippet.lower()
    # Console port dates do not establish the first PC game's release.
    if re.search(r"\b(nintendo switch|switch version|ps4 version|xbox version)\b", snippet):
        if not re.search(r"\b(pc|windows|steam|initial|original|first released)\b", snippet):
            return False
    return True


def filter_web_results(question: str, results):
    """Remove plainly off-target titles, with no second search/API cost."""
    # The original Arknights mobile/tower-defense title is a different
    # product from Arknights: Endfield. Never infer one release/banner
    # schedule from the other unless Endfield was explicitly requested.
    if (re.search(r"\barknights?\b", question, re.I)
            and not re.search(r"\bendfield\b", question, re.I)
            and re.search(r"\b(rilis|release|tanggal|banner|headhunting|operator)\b",
                          question, re.I)):
        # Search providers sometimes label a result only "Instagram" or
        # "News", hiding the actual product title in the snippet. Exclude
        # those pages when Endfield is their primary topic. An original-game
        # page titled "Arknights" may mention the spin-off in passing; keep it.
        results = [
            row for row in results
            if not (
                re.search(r"\bendfield\b", row.title, re.I)
                or (
                    re.search(r"\barknights\s*:?\s*endfield\b",
                              row.snippet[:300], re.I)
                    and not re.search(r"\barknights\b", row.title, re.I)
                )
            )
        ]
    if _RELEASE_QUESTION.search(question):
        results = [r for r in results if _factual_release_source(r)]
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
            and _RELEASE_QUESTION.search(question)):
        return [
            result for result in results
            if not re.search(r"\bsilksong\b", result.title + " " + result.snippet, re.I)
        ]
    return results
