"""Lightweight safety rules for search-needed prompts and source grounding.

These rules do NOT browse, initiate network traffic, execute tools, or invent
facts. Their purpose is to keep small local models from claiming they searched
when the user actually asked a normal non-search chat question.
"""
from __future__ import annotations

import re

# Suggest existing consent-gated /research on obviously time-sensitive queries.
_TIMELY = re.compile(
    r"\b(?:terbaru|terkini|update terbaru|berita|news|"
    r"tanggal rilis|kapan rilis|rilis(?:\s+di)?\s+tahun\s+berapa|release date|"
    r"menurut (?:search )?google|hasil (?:pencarian|search)|"
    r"harga (?:sekarang|terbaru|saat ini))\b",
    re.IGNORECASE,
)
_RELEASE = re.compile(r"\b(?:tanggal rilis|kapan rilis|rilis|release date|peluncuran|launch date)\b", re.I)
_DLC = re.compile(r"\b(?:dlc|expansion|ekspansi|konten tambahan)\b", re.I)
_NO_DATE = re.compile(r"(?:belum ada|tidak ada|belum memiliki|tidak memiliki|belum diumumkan).{0,85}(?:tanggal|jadwal|rilis|peluncuran)", re.I | re.S)
_MONTHS = (
    "january", "february", "march", "april", "may", "june", "july",
    "august", "september", "october", "november", "december",
    "januari", "februari", "maret", "mei", "juni", "juli", "agustus",
    "oktober", "november", "desember",
)
_MONTH = "(?:" + "|".join(_MONTHS) + ")"
_DATE = re.compile(
    rf"\b(?:{_MONTH}\s+\d{{1,2}},?\s+20\d{{2}}|\d{{1,2}}\s+{_MONTH}\s+20\d{{2}})\b",
    re.IGNORECASE,
)


# Flexible, but bounded, natural phrasing: "kapan Arknights rilis?",
# "kapan game tersebut dirilis?", "di tahun berapa game X rilis?".
# This only suggests browsing; the CLI still requires uppercase YA.
_RELEASE_QUESTION = re.compile(
    r"\b(?:kapan(?:\s+[\w:-]+){1,8}\s+(?:di)?rilis|"
    r"(?:kapan|tahun\s+berapa|tanggal\s+berapa).{0,90}"
    r"\b(?:rilis|dirilis|diluncurkan)|"
    r"\b(?:rilis|dirilis|peluncuran).{0,60}\b(?:tahun|tanggal)\b)",
    re.I,
)


def should_offer_web_search(question: str) -> bool:
    """Only a recommendation; no request may be sent by this function."""
    return bool(
        isinstance(question, str)
        and (_TIMELY.search(question) or _RELEASE_QUESTION.search(question))
    )


def guard_research_answer(question: str, results, answer: str) -> str:
    """Fail safely for an obvious source/answer conflict on release dates.

    If the small model denies the existence of *any* date or introduces
    an unsupported year, present directly traceable excerpts instead.
    Distinguish a DLC request from the base game's launch: a source about
    the original title does NOT prove an expansion's release date.
    """
    # Small local models can stop exactly after a new section heading.
    # Do not save an unfinished heading as though it were a conclusion.
    # Markdown headings may put the final ** after the colon.
    # Match actual newline characters rather than a literal backslash-n.
    answer = re.sub(
        r"(?:\n|^)\s*(?:\*\*)?(?:kesimpulan|ringkasan|catatan)"
        r"\s*:\s*(?:\*\*)?\s*$",
        "", answer.strip(), flags=re.I,
    ).strip()
    if not _RELEASE.search(question):
        return answer
    # If the source explicitly marks the DLC date as TBC/TBA, do not
    # substitute dates for the base game or a soundtrack from other sources.
    if _DLC.search(question):
        for index, result in enumerate(results[:5], 1):
            excerpt = str(result.snippet)
            if (re.search(r"\brelease\s+date\s*:\s*(?:TBC|TBA|TBD)\b", excerpt, re.I)
                    and re.search(r"\b(?:dlc|expansion|ekspansi)\b",
                                  result.title + " " + excerpt, re.I)):
                year = re.search(
                    r"(?:confirmed release year\s*:\s*|set to release in\s+)(20\d{2})",
                    excerpt, re.I,
                )
                year_info = (
                    f" Cuplikan menyebut rencana tahun {year.group(1)}, "
                    "tetapi bukan tanggal peluncuran yang pasti."
                    if year else ""
                )
                return (
                    f"Menurut sumber [{index}] {result.title}, tanggal pasti "
                    f"rilis DLC masih TBC (belum diumumkan).{year_info} "
                    f"Sumber: {result.url}. Verifikasi dengan pengumuman resmi."
                )
    dated = []
    for index, result in enumerate(results[:5], 1):
        excerpt = " ".join(str(result.snippet).split())
        match = _DATE.search(excerpt)
        if match:
            dated.append((index, match.group(0), result.title, result.url))
    if not dated:
        return answer
    source_years = set(re.findall(r"20\d{2}", " ".join(
        (result.title + " " + result.snippet) for result in results[:5]
    )))
    answer_years = set(re.findall(r"20\d{2}", answer))
    contradiction = bool(_NO_DATE.search(answer))
    unsupported_year = bool(answer_years - source_years)
    # An answer to a DLC question must address the DLC specifically.
    # Game launch dates from snippets alone cannot prove the expansion date.
    has_dlc_caveat = bool(re.search(
        r"(?:dlc|ekspansi|konten tambahan).{0,160}"
        r"(?:belum|tidak (?:ada|diketahui|dapat|cukup)|belum pasti|tidak bisa)",
        answer, re.I | re.S
    ) or re.search(
        r"(?:belum|tidak (?:ada|diketahui|dapat|cukup)).{0,160}"
        r"(?:dlc|ekspansi|konten tambahan)",
        answer, re.I | re.S
    ))
    if _DLC.search(question) and not has_dlc_caveat:
        contradiction = True
    if not contradiction and not unsupported_year:
        return answer
    # Do not imply that the date of a game is also the date of its DLC.
    if _DLC.search(question):
        prefix = (
            "Hasil pencarian di bawah menyebut tanggal peluncuran game, "
            "tetapi tidak cukup untuk memastikan tanggal rilis DLC terbaru. "
            "Jangan menyamakan tanggal game utama dengan tanggal ekspansi."
        )
    else:
        prefix = (
            "Jawaban model bertentangan dengan cuplikan sumber, sehingga "
            "aku menampilkan informasi sumber secara langsung:"
        )
    source_lines = [
        f"[{index}] {title} — cuplikan menyebut {date}. {url}"
        for index, date, title, url in dated[:3]
    ]
    return prefix + "\n" + "\n".join(source_lines) + (
        "\nIni hanya bukti dari cuplikan pencarian; periksa sumber resmi untuk konfirmasi."
    )
