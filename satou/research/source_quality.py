"""Conservative, offline signals of reused web-snippet wording.

Similar snippets across different sites may originate from a single
press release or product description. This is NOT a verification method
and does NOT determine publisher independence or corroboration.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlsplit

from satou.tools.web_search import SearchResult

WINDOW = 12


@dataclass(frozen=True)
class SourceTextAudit:
    total: int
    hostname_count: int
    shared_wording_groups: tuple[tuple[int, ...], ...]
    shared_host_groups: tuple[tuple[int, ...], ...]


def _tokens(value: str) -> tuple[str, ...]:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return tuple(re.findall(r"[\w]+", normalized))[:180]


def _shared_window(left: tuple[str, ...], right: tuple[str, ...]) -> bool:
    """Require 12 consecutive matching words, not mere topical similarity."""
    if len(left) < WINDOW or len(right) < WINDOW:
        return False
    ngrams = {
        left[i:i + WINDOW] for i in range(len(left) - WINDOW + 1)
    }
    return any(
        right[i:i + WINDOW] in ngrams
        for i in range(len(right) - WINDOW + 1)
    )


def _components(count: int, predicate) -> tuple[tuple[int, ...], ...]:
    parents = list(range(count))

    def find(i: int) -> int:
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for i in range(count):
        for j in range(i + 1, count):
            if predicate(i, j):
                parents[find(j)] = find(i)
    groups: dict[int, list[int]] = {}
    for i in range(count):
        groups.setdefault(find(i), []).append(i + 1)
    return tuple(
        tuple(members) for members in groups.values()
        if len(members) >= 2
    )


def audit_source_texts(results: list[SearchResult]) -> SourceTextAudit:
    """Audit at most five public snippets; do not persist or fetch anything."""
    if not isinstance(results, (list, tuple)) or len(results) > 5:
        raise ValueError("Audit sumber memerlukan maksimum lima cuplikan")
    if not all(isinstance(r, SearchResult) for r in results):
        raise ValueError("Sumber audit harus SearchResult")
    hostnames = tuple(
        (urlsplit(row.url).hostname or "").casefold() for row in results
    )
    texts = tuple(_tokens(row.snippet) for row in results)
    return SourceTextAudit(
        total=len(results),
        hostname_count=len(set(hostnames) - {""}),
        shared_wording_groups=_components(
            len(results), lambda i, j: _shared_window(texts[i], texts[j])
        ),
        shared_host_groups=_components(
            len(results), lambda i, j: (
                bool(hostnames[i]) and hostnames[i] == hostnames[j]
            )
        ),
    )


def format_source_audit(results: list[SearchResult]) -> list[str]:
    summary = audit_source_texts(results)
    lines = [
        "[Satou] Audit redaksi sumber LOKAL (bukan verifikasi independensi):",
        f"  Cuplikan diperiksa: {summary.total} | "
        f"hostname berbeda: {summary.hostname_count}",
    ]
    for i, row in enumerate(results, 1):
        host = (urlsplit(row.url).hostname or "hostname_tidak_valid").casefold()
        lines.append(f"  [{i}] {host}")
    for name, groups in (
        ("Kemungkinan redaksi disalin", summary.shared_wording_groups),
        ("Hostname yang sama", summary.shared_host_groups),
    ):
        if groups:
            for members in groups:
                lines.append(
                    f"  {name}: sumber "
                    + ", ".join(f"[{x}]" for x in members)
                )
        else:
            lines.append(f"  {name}: tidak terdeteksi oleh aturan sederhana.")
    lines.extend([
        "  Sumber dengan redaksi sama mungkin berasal dari materi yang sama.",
        "  Hostname berbeda tidak berarti penerbit independen.",
        "  Tidak terdeteksi kemiripan BUKAN bukti independen atau kebenaran.",
        "  Audit ini tidak memperbarui klaim, review, atau metadata sumber.",
    ])
    return lines
