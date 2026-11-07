"""Generic, conservative relevance screening for search snippets.

No network calls and no model classification. Preserve source order and
the title-specific rules in web_intent; only remove obvious noise.
"""
from __future__ import annotations

import re
from urllib.parse import urlsplit

_STOP = frozenset("""
apa apakah bagaimana dengan yang dan atau dari untuk pada dalam suatu sebuah
tentang jelaskan jelasin tolong saya kamu ini itu di ke cari carikan search
google hasil pencarian menurut informasi berita update terbaru terkini
rekomendasi rekomendasikan game gim permainan pc kapan tanggal rilis
release date what when how why who is the of on in for a an please find
""".split())

_NOISE = (
    "fanon", "fanfiction", "wattpad", "pinterest",
)


def relevant_web_results(question: str, results: list):
    """Discard clear entity mismatches, retaining order and fallback when ambiguous.

    Requires at least one meaningful term in a title+snippet, and for an
    unquoted exact title/name query prefers a title match. This is heuristic:
    it does not certify factual accuracy or domain authority.
    """
    terms = [t.casefold() for t in re.findall(r"[^\W_]{3,}", question, re.U)
             if t.casefold() not in _STOP]
    if not terms:
        return list(results)
    unique = set(terms)
    minimum = 1 if len(unique) <= 2 else 2
    kept = []
    for row in results:
        host = (urlsplit(row.url).hostname or "").lower()
        title = row.title.casefold()
        snippet = row.snippet.casefold()
        if any(bad in host for bad in _NOISE):
            continue
        title_matches = sum(bool(re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", title))
                            for t in unique)
        all_matches = sum(bool(re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)",
                                         title + " " + snippet))
                          for t in unique)
        # A name may denote both a video game and an unrelated company.
        # Require at least one gaming context signal for explicitly game queries.
        game_query = bool(re.search(r"\\b(game|gim|permainan|steam|metroidvania)\\b", question, re.I))
        game_context = bool(re.search(
            r"\\b(game|gaming|steam|video game|side.scroll|hack.and.slash|"
            r"metroidvania|nintendo|xbox|playstation|pc game|action game)\\b",
            title + " " + snippet + " " + host, re.I
        ))
        if game_query and not game_context:
            continue
        if title_matches or all_matches >= minimum:
            kept.append(row)
    return kept
