"""Satou v5.13 phase 3: local-only, read-only source dependency *candidates*.

An edge is an audit signal, not evidence that two publishers share an
origin. Repeated wording can occur in independently published material.
Connected components are navigation groups, NOT proof that every pair in
a component is related. No facts or review statuses are updated.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

from satou.memory.knowledge import KnowledgeStore
from satou.research.source_quality import _shared_window, _tokens

MAX_CLUSTER_SOURCES = 20
_EDGE_REASONS = (
    "same_knowledge_item",
    "shared_12_word_run",
    "manual_possible_reprint",
    "manual_possible_citation",
)


@dataclass(frozen=True)
class DependencyEdge:
    source_a: int
    source_b: int
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class SourceClusterAudit:
    inspected: int
    total_saved_sources: int
    groups: tuple[tuple[int, ...], ...]
    edges: tuple[DependencyEdge, ...]
    same_hostname_pairs: tuple[tuple[int, int], ...]
    source_hosts: tuple[tuple[int, str], ...]
    stale_annotations_ignored: int
    ambiguous_manual_links_ignored: int


def _source_fingerprint(source_id: int, knowledge_id: int,
                        url: str, title: str) -> str:
    """Same version-bound digest as manual provenance registry."""
    payload = json.dumps(
        [knowledge_id, url, title],
        ensure_ascii=False, separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _url_key(value: str) -> str | None:
    """Comparable URL without query/fragment; never fetch or print it."""
    try:
        parsed = urlsplit(value)
        if (parsed.scheme.lower() != "https" or not parsed.hostname
                or parsed.username is not None or parsed.password is not None):
            return None
        hostname = parsed.hostname.casefold().rstrip(".")
        port = parsed.port
        if port not in (None, 443):
            return None
        return urlunsplit((
            "https", hostname, parsed.path or "/", "", ""
        ))
    except (ValueError, AttributeError):
        return None


def _components(ids: tuple[int, ...],
                edges: tuple[DependencyEdge, ...]) -> tuple[tuple[int, ...], ...]:
    """Include only groups with at least one edge; preserve each edge reason."""
    parent = {value: value for value in ids}

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for edge in edges:
        root_a, root_b = find(edge.source_a), find(edge.source_b)
        parent[max(root_a, root_b)] = min(root_a, root_b)
    groups: dict[int, list[int]] = {}
    for source_id in ids:
        groups.setdefault(find(source_id), []).append(source_id)
    return tuple(sorted(
        (tuple(sorted(members)) for members in groups.values()
         if len(members) > 1),
        key=lambda members: members[0],
    ))


def audit_source_clusters(knowledge: KnowledgeStore, *,
                          limit: int = 20) -> SourceClusterAudit:
    """Compare the newest N saved URLs, bounded at 20; strictly read-only."""
    if type(limit) is not int or not 1 <= limit <= MAX_CLUSTER_SOURCES:
        raise ValueError("Jumlah sumber harus 1-20")
    with knowledge._connect() as db:
        total = int(db.execute(
            "SELECT COUNT(*) FROM knowledge_sources"
        ).fetchone()[0])
        # Newest source links first so a bounded scan includes recent research.
        rows = db.execute(
            "SELECT s.id,s.knowledge_id,s.url,s.source_title,k.excerpt "
            "FROM knowledge_sources s "
            "JOIN knowledge_items k ON k.id=s.knowledge_id "
            "ORDER BY s.id DESC LIMIT ?", (limit,)
        ).fetchall()
        # Never instantiate ProvenanceRegistry: its initializer creates tables.
        exists = bool(db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' "
            "AND name='knowledge_source_provenance'"
        ).fetchone())
        annotations = []
        if rows and exists:
            ids = [int(row[0]) for row in rows]
            placeholders = ",".join("?" for _ in ids)
            annotations = db.execute(
                "SELECT p.source_id,p.original_url,p.relationship,"
                "p.source_fingerprint FROM knowledge_source_provenance p "
                "JOIN (SELECT source_id,MAX(version) AS version "
                "FROM knowledge_source_provenance "
                f"WHERE source_id IN ({placeholders}) "
                "GROUP BY source_id) latest ON "
                "latest.source_id=p.source_id "
                "AND latest.version=p.version",
                ids,
            ).fetchall()

    rows = sorted(rows, key=lambda row: int(row[0]))
    source_ids = tuple(int(row[0]) for row in rows)
    by_id = {int(row[0]): row for row in rows}
    tokenized = {
        int(row[0]): _tokens(str(row[4])) for row in rows
    }
    url_index: dict[str, list[int]] = {}
    for sid, _, url, _, _ in rows:
        key = _url_key(str(url))
        if key is not None:
            url_index.setdefault(key, []).append(int(sid))
    edges: dict[tuple[int, int], set[str]] = {}
    same_hostname: list[tuple[int, int]] = []

    def add_edge(a: int, b: int, reason: str) -> None:
        if a == b:
            return
        edges.setdefault((min(a, b), max(a, b)), set()).add(reason)

    for i, left in enumerate(rows):
        for right in rows[i + 1:]:
            a, ka, url_a, _, _ = left
            b, kb, url_b, _, _ = right
            a, b = int(a), int(b)
            ha = (urlsplit(str(url_a)).hostname or "").casefold()
            hb = (urlsplit(str(url_b)).hostname or "").casefold()
            # Identical host by itself is not evidence of content dependence.
            if ha and ha == hb:
                same_hostname.append((a, b))
            if ka == kb:
                # Multiple URLs pointing to one saved excerpt. Count as
                # one stored item, not multiple independent confirmations.
                add_edge(a, b, "same_knowledge_item")
            elif _shared_window(tokenized[a], tokenized[b]):
                add_edge(a, b, "shared_12_word_run")

    stale = ambiguous = 0
    for sid, original_url, relation, recorded_fp in annotations:
        sid = int(sid)
        row = by_id.get(sid)
        if row is None:
            continue
        _, kid, url, source_title, _ = row
        if recorded_fp != _source_fingerprint(
            sid, int(kid), str(url), str(source_title)
        ):
            stale += 1
            continue
        if relation not in ("possible_reprint", "possible_citation"):
            continue
        if not original_url:
            continue
        target_key = _url_key(str(original_url))
        candidates = url_index.get(target_key, []) if target_key else []
        if len(candidates) != 1:
            # May refer to a URL not in the 20-row window. Or the same
            # URL may have several stored versions with ambiguous origin.
            ambiguous += 1
            continue
        target_id = candidates[0]
        if target_id != sid:
            add_edge(sid, target_id, "manual_" + str(relation))

    edge_rows = tuple(
        DependencyEdge(a, b, tuple(
            reason for reason in _EDGE_REASONS if reason in flags
        ))
        for (a, b), flags in sorted(edges.items())
    )
    return SourceClusterAudit(
        inspected=len(rows),
        total_saved_sources=total,
        groups=_components(source_ids, edge_rows),
        edges=edge_rows,
        same_hostname_pairs=tuple(same_hostname),
        source_hosts=tuple(
            (int(row[0]), re.sub(
                r"[^a-z0-9.-]", "?", (
                    urlsplit(str(row[2])).hostname or "unknown"
                ).casefold()
            )[:100]) for row in rows
        ),
        stale_annotations_ignored=stale,
        ambiguous_manual_links_ignored=ambiguous,
    )


def format_cluster_audit(result: SourceClusterAudit) -> list[str]:
    """No raw snippets, personal context, source URLs or metadata claims."""
    lines = [
        "[Satou] Kandidat klaster dependensi sumber LOKAL (BUKAN verifikasi):",
        f"  URL total: {result.total_saved_sources} "
        f"| URL diperiksa: {result.inspected} (paling baru; maks. 20)",
        f"  Klaster kandidat: {len(result.groups)} "
        f"| pasangan indikasi: {len(result.edges)}",
    ]
    if result.total_saved_sources > result.inspected:
        lines.append(
            "  Audit parsial: sumber lebih lama tidak diperiksa pada putaran ini."
        )
    for sid, host in result.source_hosts:
        lines.append(f"  Source #{sid} | {host}")
    for i, group in enumerate(result.groups, 1):
        lines.append(
            f"  Klaster #{i} (hipotesis): "
            + ", ".join(f"source #{sid}" for sid in group)
        )
    if not result.groups:
        lines.append("  Tidak ada klaster kandidat pada sampel ini.")
    for edge in result.edges:
        lines.append(
            f"  Edge source #{edge.source_a} - source #{edge.source_b}: "
            + ", ".join(edge.reasons)
        )
    if result.same_hostname_pairs:
        lines.append(
            "  Pasangan hostname sama: "
            + ", ".join(
                f"#{a}/#{b}" for a, b in result.same_hostname_pairs[:12]
            )
            + (" (sebagian)" if len(result.same_hostname_pairs) > 12 else "")
        )
        lines.append(
            "  Hostname sama saja TIDAK membentuk klaster dependensi."
        )
    if result.stale_annotations_ignored:
        lines.append(
            "  Anotasi kedaluwarsa diabaikan: "
            f"{result.stale_annotations_ignored}"
        )
    if result.ambiguous_manual_links_ignored:
        lines.append(
            "  Rujukan manual belum ditemukan/ambigu: "
            f"{result.ambiguous_manual_links_ignored}"
        )
    lines.extend([
        "  Klaster adalah komponen terhubung antar-INDIKASI; pasangan "
        "dalam klaster belum tentu saling berkaitan langsung.",
        "  manual_* berasal dari anotasi pengguna yang belum diverifikasi.",
        "  Redaksi identik, URL sama-item, atau sitasi manual bukan bukti "
        "penerbit saling menyalin maupun konfirmasi independen.",
        "  Audit baca-saja: tidak mengubah klaim, review, sumber, "
        "provenance, atau research queue; tanpa akses internet.",
    ])
    return lines
