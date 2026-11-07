"""Conservative result validation for local Qwen research summaries.

This is lexical evidence matching, NOT a factual entailment checker.
Only removes plainly unsupported numbers and invalid [N] citations.
"""
from __future__ import annotations

import re


def validate_web_answer(answer: str, results: list) -> str:
    """Prefer a verifiable excerpt when an answer invents numeric facts."""
    if not isinstance(answer, str):
        return ""
    text = answer.strip()
    if not results or not text:
        return text
    # Citation targets must exist among displayed results.
    refs = [int(n) for n in re.findall(r"\[(\d{1,2})\]", text)]
    wrong_refs = any(n < 1 or n > len(results) for n in refs)
    evidence = " ".join(r.title + " " + r.snippet for r in results)
    # Year claims are high-impact and easy to compare reliably. Do not
    # compare every number: dates can be written 2026/11/15 in sources
    # but "15 November 2026" by Qwen; banner numbers and star ratings
    # also have different notation.
    source_years = set(re.findall(r"(?<!\d)20\d{2}(?!\d)", evidence))
    answer_years = set(re.findall(r"(?<!\d)20\d{2}(?!\d)",
                                      re.sub(r"\[\d+\]", "", text)))
    unsupported = answer_years - source_years
    if not wrong_refs and not unsupported:
        return text
    lines = [
        "Ada rincian tahun atau sitasi dalam jawaban model yang tidak didukung "
        "cuplikan sumber. Berikut bukti pencarian yang tersedia:"
    ]
    for i, row in enumerate(results[:3], 1):
        lines.append(f"[{i}] {row.title} — {row.snippet[:250]} ({row.url})")
    lines.append("Periksa sumber langsung untuk memastikan detail yang tidak tercantum.")
    return "\n".join(lines)
