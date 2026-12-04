"""H39-NE1F12: deterministic local prose guard for technical Capri replies.

Qwen can ignore a "no table" instruction. Convert Markdown pipe tables to
readable bullets ONLY for technical explanations without an explicit request
for a table. Run BEFORE publishing, caching Guided answers, or speaking.
No model rerun, tool, network, file I/O or privacy routing change.
This is a presentation pass, not factual validation.
"""
from __future__ import annotations

import re

from satou.core.capri_technical_style_h39ne1f5 import technical_turn_kind

_TABLE_REQUEST = re.compile(
    r"\b(?:"
    r"(?:buat(?:kan)?|tampilkan|gunakan|menggunakan|pakai|sertakan|dalam|bentuk|format|"
    r"berupa|jadikan|susun|kasih|beri)\s+(?:(?:bentuk|format|sebuah|"
    r"suatu|sebagai|berupa|dalam)\s+){0,2}(?:tabel|table)|"
    r"(?:tabel|table)\s+(?:perbandingan|komparasi|ringkasan|markdown|format)|"
    r"(?:as|in)\s+(?:a\s+)?table|"
    r"tabulasikan|tabulasi"
    r")\b",
    re.I,
)
_BR = re.compile(r"<br\s*/?>", re.I)
_RULE = re.compile(r":?-{3,}:?")
_FENCE = re.compile(r"^ {0,3}([\x60]{3,}|~{3,})")
_MAX_FORMAT_CHARS = 40000


def _cells(raw: str) -> list[str] | None:
    """Split pipes except escaped pipes and pipes inside inline code spans."""
    value = raw.strip()
    if value.startswith("|"):
        value = value[1:]
    if value.endswith("|") and not value.endswith(r"\|"):
        value = value[:-1]
    cells: list[str] = []
    part: list[str] = []
    index = 0
    separators = 0
    code_run = 0
    while index < len(value):
        char = value[index]
        if char == "\\" and index + 1 < len(value):
            part.extend((char, value[index + 1]))
            index += 2
            continue
        if char == "\x60":
            end = index + 1
            while end < len(value) and value[end] == "\x60":
                end += 1
            count = end - index
            if code_run == 0:
                code_run = count
            elif code_run == count:
                code_run = 0
            part.append(value[index:end])
            index = end
            continue
        if char == "|" and code_run == 0:
            cells.append("".join(part).strip())
            part = []
            separators += 1
        else:
            part.append(char)
        index += 1
    cells.append("".join(part).strip())
    return cells if separators and 2 <= len(cells) <= 8 else None


def _clean(cell: str) -> str:
    return _BR.sub("; ", cell).strip()


def _table_block(headers: list[str], rows: list[list[str]]) -> list[str]:
    rendered: list[str] = []
    for row in rows:
        heading = _clean(row[0]) or "Butir"
        styled_heading = (heading if heading.startswith("**") and heading.endswith("**")
                          else f"**{heading}**")
        if len(headers) == 2:
            value = _clean(row[1])
            rendered.append(f"- {styled_heading}" + (f": {value}" if value else ""))
            continue
        rendered.append(f"- {styled_heading}")
        for title, value in zip(headers[1:], row[1:]):
            normalized = _clean(value)
            if normalized:
                rendered.append(f"  - {_clean(title)}: {normalized}")
    return rendered


def flatten_markdown_tables(answer: str) -> str:
    """Convert valid GFM tables outside code fences without inventing facts."""
    if type(answer) is not str or len(answer) > _MAX_FORMAT_CHARS or "|" not in answer:
        return answer
    lines = answer.splitlines(keepends=True)
    output: list[str] = []
    index = 0
    fence_char = ""
    fence_length = 0
    while index < len(lines):
        line = lines[index]
        plain = line.rstrip("\r\n")
        match = _FENCE.match(plain)
        if fence_char:
            output.append(line)
            if (match is not None and match.group(1)[0] == fence_char and
                    len(match.group(1)) >= fence_length and
                    not plain[match.end():].strip()):
                fence_char = ""
                fence_length = 0
            index += 1
            continue
        if match is not None:
            fence_char = match.group(1)[0]
            fence_length = len(match.group(1))
            output.append(line)
            index += 1
            continue
        header = _cells(plain)
        divider = (_cells(lines[index + 1].rstrip("\r\n"))
                   if header is not None and index + 1 < len(lines) else None)
        if (header is None or divider is None or len(header) != len(divider) or
                not all(_RULE.fullmatch(cell) for cell in divider) or
                not all(cell.strip() for cell in header)):
            output.append(line)
            index += 1
            continue
        cursor = index + 2
        data: list[list[str]] = []
        while cursor < len(lines):
            row = _cells(lines[cursor].rstrip("\r\n"))
            if row is None or len(row) != len(header):
                break
            data.append(row)
            cursor += 1
        if not data:
            output.append(line)
            index += 1
            continue
        newline = "\r\n" if line.endswith("\r\n") else "\n"
        if output and output[-1].strip():
            output.append(newline)
        output.extend(item + newline for item in _table_block(header, data))
        if cursor < len(lines) and lines[cursor].strip():
            output.append(newline)
        index = cursor
    return "".join(output)


def technical_prose_required(settings, user_text: str) -> bool:
    """Small, fail-closed and current-turn-only presentation classification."""
    return (
        getattr(settings, "character_id", None) == "capri" and
        type(user_text) is str and
        bool(technical_turn_kind(user_text)) and
        _TABLE_REQUEST.search(user_text) is None
    )


def prose_for_capri_technical_answer(settings, user_text: str, answer: str) -> str:
    """Format once, before sharing answer with Chat, Guided and audio."""
    if type(answer) is not str or not technical_prose_required(settings, user_text):
        return answer
    return flatten_markdown_tables(answer)
