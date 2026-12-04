"""H39-NE1F13: local-only, spoken representation of Markdown/HTML answers.

Chat/Guided retain the ORIGINAL Markdown and its native rich rendering.
Only audio receives this extracted narration. No model call, web, tool,
personal data persistence, or modification to Groq/Qwen privacy routing.

This is not a semantic summarizer or a guarantee that model facts are true.
"""
from __future__ import annotations

from html import unescape
import re

from satou.core.capri_technical_prose_h39ne1f12 import _cells

_FENCE = re.compile(r"^\s{0,3}([\x60]{3,}|~{3,})")
_DIVIDER = re.compile(r":?-{3,}:?")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+")
_LIST = re.compile(r"^\s{0,3}[-*+]\s+")
_NUMBER = re.compile(r"^\s{0,3}(\d{1,2})[.)]\s+")
_LINK = re.compile(r"\[([^\]\r\n]{1,160})\]\((?:https?://|www\.)[^)\s]*\)")
_TAG = re.compile(r"</?[a-z][a-z0-9]*(?:\s+[^<>]{0,140})?\s*/?>", re.I)
_LI = re.compile(r"<\s*/?\s*li\s*>", re.I)
_BR = re.compile(r"<\s*br\s*/?\s*>", re.I)
_PARAGRAPH = re.compile(r"</\s*(?:p|ul|ol)\s*>", re.I)
_URL = re.compile(r"(?:https?://|www\.)\S+", re.I)
_EMPH = re.compile(r"(?<!\w)(?:\*{1,3}|_{1,3}|~{2,3})(?=\S)|(?<=\S)(?:\*{1,3}|_{1,3}|~{2,3})(?!\w)")
_SPACE = re.compile(r"\s+")
_MAX = 24000
_MAX_ROWS = 80


def _say_fragment(fragment: str) -> str:
    """Trim only presentation syntax; leave mathematical/code meaning alone."""
    value = _BR.sub("; ", fragment)
    value = _LI.sub("; ", value)
    value = _PARAGRAPH.sub(". ", value)
    value = _TAG.sub(" ", value)
    value = unescape(value)
    value = _LINK.sub(r"\1", value)
    value = _URL.sub("", value)
    value = value.replace("\x60", "")
    value = _EMPH.sub("", value)
    value = _SPACE.sub(" ", value).strip(" \t;")
    return value


def _table_at(lines: list[str], start: int):
    if start + 2 >= len(lines):
        return None
    header = _cells(lines[start])
    if header is None or not 2 <= len(header) <= 8:
        return None
    divider = _cells(lines[start + 1])
    if (divider is None or len(divider) != len(header) or
            not all(_DIVIDER.fullmatch(x) for x in divider)):
        return None
    rows: list[list[str]] = []
    pos = start + 2
    while pos < len(lines) and len(rows) < _MAX_ROWS:
        row = _cells(lines[pos])
        if row is None or len(row) != len(header):
            break
        rows.append(row)
        pos += 1
    if not rows:
        return None
    return header, rows, pos


def _narrate_table(header: list[str], rows: list[list[str]]) -> list[str]:
    fragments = ["Berikut isi tabelnya."]
    for row in rows:
        lead = _say_fragment(row[0])
        details = []
        for label, cell in zip(header[1:], row[1:]):
            value = _say_fragment(cell)
            if not value:
                continue
            if len(header) == 2:
                details.append(value)
            else:
                details.append(f"{_say_fragment(label)}: {value}")
        if lead and details:
            fragments.append(f"{lead}. {'; '.join(details)}.")
        elif lead:
            fragments.append(f"{lead}.")
        elif details:
            fragments.append("; ".join(details) + ".")
    return fragments


def needs_markdown_narration(text: str) -> bool:
    """Only change audio text when visible Markdown/HTML is actually present.

    Preserve legacy plain-text streaming byte-for-byte (including spacing)
    to avoid a timing/pacing regression for casual speech.
    """
    if type(text) is not str or not text:
        return False
    return (
        any(tag in text for tag in ("**", "__", "```", "<br", "<li", "<ul", "<ol", "</li", "](")) or
        bool(re.search(r"(?m)^\s{0,3}(?:#{1,6}\s+|[-*+]\s+|\|[^\n]*\|)", text))
    )


def markdown_to_speech(text: str) -> str:
    """Bounded Markdown/table -> narration; never return code fences or pipes.

    Code blocks are not read verbatim: describe their availability in chat.
    For short inline code, keep the meaningful text (not Markdown backticks).
    """
    if type(text) is not str or len(text) > _MAX:
        return text
    if not text.strip():
        return ""
    lines = text.splitlines()
    result: list[str] = []
    i = 0
    fence_char = ""
    fence_width = 0
    while i < len(lines):
        raw = lines[i]
        match = _FENCE.match(raw)
        if fence_char:
            if (match is not None and match.group(1)[0] == fence_char and
                    len(match.group(1)) >= fence_width and
                    not raw[match.end():].strip()):
                fence_char = ""
                fence_width = 0
            i += 1
            continue
        if match is not None:
            fence_char, fence_width = match.group(1)[0], len(match.group(1))
            result.append("Contoh kode tersedia di chat.")
            i += 1
            continue
        found = _table_at(lines, i)
        if found is not None:
            headings, rows, i = found
            result.extend(_narrate_table(headings, rows))
            continue
        value = _HEADING.sub("", raw)
        value = _LIST.sub("", value)
        value = _NUMBER.sub(lambda m: m.group(1) + ". ", value)
        value = _say_fragment(value)
        if value and value not in ("---", "***", "___"):
            result.append(value)
        i += 1
    spoken = " ".join(result)
    spoken = re.sub(r"\s+([.!?,;:])", r"\1", spoken)
    return _SPACE.sub(" ", spoken).strip()
