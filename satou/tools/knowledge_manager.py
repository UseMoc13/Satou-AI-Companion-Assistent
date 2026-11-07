"""User-visible, entirely local knowledge utilities for Satou v5.8."""
from __future__ import annotations

from pathlib import Path

from satou.memory.knowledge import KnowledgeStore


def _store(settings) -> KnowledgeStore | None:
    if not getattr(settings, "knowledge_enabled", False):
        return None
    directory = getattr(settings, "data_dir", None)
    if directory is None:
        return None
    return KnowledgeStore(Path(directory))


def knowledge_stats(settings) -> list[str]:
    store = _store(settings)
    if store is None:
        return [
            "[Satou] Knowledge Store: nonaktif atau direktori data belum tersedia.",
            "Aktifkan SATOU_KNOWLEDGE_ENABLED=true di .env bila ingin memakai fitur ini.",
        ]
    stats = store.stats()
    return [
        "[Satou] Knowledge Store lokal (bukti web, bukan fakta terverifikasi):",
        f"  Catatan unik: {stats['items']} | sumber: {stats['sources']}",
        f"  Masih dalam masa kesegaran: {stats['fresh']} | perlu verifikasi: {stats['stale']}",
        "  Data tersimpan terpisah dari memori pribadi dan search cache.",
    ]


def knowledge_search(settings, question: str) -> list[str]:
    store = _store(settings)
    if store is None:
        return ["[Satou] Knowledge Store belum diaktifkan."]
    hits = store.search(question, limit=3)
    if not hits:
        return ["[Satou] Tidak ditemukan cuplikan web tersimpan yang relevan."]
    import time
    now = int(time.time())
    lines = ["[Satou] Referensi lokal (cuplikan eksternal belum diverifikasi):"]
    for i, hit in enumerate(hits, 1):
        freshness = "perlu verifikasi ulang" if hit.fresh_until <= now else "tersimpan"
        lines.append(f"  [{i}] {hit.title} ({freshness}; {hit.source_count} sumber)")
        lines.append(f"      {hit.url}")
        lines.append(f"      {hit.excerpt[:220]}")
    lines.append("[Satou] Pencarian lokal ini tidak memanggil layanan internet.")
    return lines


def maybe_store_web_sources(settings, results) -> tuple[int, int] | None:
    """Only opt-in save of already-approved and filtered source snippets."""
    if not (getattr(settings, "knowledge_enabled", False)
            and getattr(settings, "knowledge_auto_save", False)):
        return None
    store = _store(settings)
    if store is None:
        return None
    return store.add_sources(
        results,
        fresh_days=int(getattr(settings, "knowledge_fresh_days", 30)),
    )
