"""Explicit CLI for manual source-pair dependency reviews.

Read/list actions remain local and do not invoke the consent prompt.
Only /dependency-review A B DECISION may create a version, after YA.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from satou.memory.knowledge import KnowledgeStore
from satou.research.dependency_review import (
    DECISIONS, DependencyReviewStore,
)


def _store(settings) -> DependencyReviewStore | None:
    if not getattr(settings, "knowledge_enabled", False):
        return None
    data_dir = getattr(settings, "data_dir", None)
    if data_dir is None:
        return None
    return DependencyReviewStore(KnowledgeStore(Path(data_dir)))


def _date(stamp: int) -> str:
    if not 0 < stamp < 4102444800:
        return "tidak_tersedia"
    return datetime.fromtimestamp(stamp, timezone.utc).strftime("%Y-%m-%d")


def dependency_review_stats(settings) -> list[str]:
    try:
        store = _store(settings)
        if store is None:
            return ["[Satou] Knowledge Store belum diaktifkan."]
        info = store.stats()
        return [
            "[Satou] Manual Dependency Review (LOKAL, bukan fact check):",
            f"  Pasangan kandidat pada 20 URL terbaru: {info['candidates']}",
            f"  Pasangan pernah direview: {info['pairs_reviewed']} "
            f"| versi review: {info['revisions']}",
            "  Riwayat review manusia adalah anotasi manual_unverified.",
        ]
    except (sqlite3.Error, ValueError, TypeError, OSError):
        return ["[Satou] Statistik dependency review tidak dapat dibaca."]


def dependency_review_list(settings, limit: int = 20) -> list[str]:
    try:
        store = _store(settings)
        if store is None:
            return ["[Satou] Knowledge Store belum diaktifkan."]
        total, entries = store.list_candidates(limit)
        lines = [
            "[Satou] Pasangan sumber KANDIDAT untuk review manual (baca-saja):",
            f"  Total pasangan kandidat pada 20 URL terbaru: {total}; "
            f"ditampilkan: {len(entries)}",
        ]
        for entry in entries:
            edge = entry.snapshot
            state = ("stale_review" if entry.stale
                     else entry.decision)
            lines.append(
                f"  Pair #{edge.source_a}/#{edge.source_b} "
                f"| signal={','.join(edge.reasons)} "
                f"| review={state} | version={entry.version}"
            )
        if not entries:
            lines.append("  Belum ada kandidat pasangan.")
        lines.append(
            "  /dependency-review-show SOURCE_A SOURCE_B untuk melihat riwayat."
        )
        return lines
    except (sqlite3.Error, ValueError, TypeError, OSError):
        return ["[Satou] List dependency review gagal. Batas harus 1-20."]


def dependency_review_show(settings, source_a: int,
                           source_b: int, limit: int = 10) -> list[str]:
    try:
        store = _store(settings)
        if store is None:
            return ["[Satou] Knowledge Store belum diaktifkan."]
        current, history = store.show(source_a, source_b, limit)
        a, b = sorted((source_a, source_b))
        lines = [
            f"[Satou] Review manual pair #{a}/#{b} "
            "(bukan fakta, tanpa source text):",
        ]
        if current:
            lines.append(
                "  Sinyal kandidat sekarang: " + ",".join(current.reasons)
            )
        else:
            lines.append(
                "  Tidak ada sinyal kandidat pada 20 URL terbaru. "
                "Riwayat lama tidak membuktikan hubungan saat ini."
            )
        if not history:
            lines.append("  Belum ada review tersimpan.")
        for row in history:
            stale = bool(
                current is None or current.fingerprint != row.pair_fingerprint
            )
            lines.append(
                f"  v{row.version} | {row.decision} "
                f"| {','.join(row.reasons)} | {_date(row.reviewed_at)} UTC "
                f"| {'STALE' if stale else 'current'}"
            )
        lines.append(
            "  Keputusan manual adalah hipotesis; tidak memverifikasi "
            "ketergantungan, independensi, atau claim.status."
        )
        return lines
    except (sqlite3.Error, ValueError, TypeError, OSError):
        return ["[Satou] Review pair gagal. Gunakan dua Source ID berbeda."]


def dependency_review_write(settings, source_a: int, source_b: int,
                            decision: str, *, approve=input, emit=print) -> None:
    if not getattr(settings, "knowledge_enabled", False):
        emit("[Satou] Knowledge Store belum diaktifkan.")
        return
    if not getattr(settings, "dependency_review_enabled", False):
        emit(
            "[Satou] Manual Dependency Review nonaktif. "
            "Set SATOU_DEPENDENCY_REVIEW_ENABLED=true lalu restart."
        )
        return
    try:
        store = _store(settings)
        if store is None:
            raise ValueError("Storage tidak tersedia")
        preview = store.preview(source_a, source_b, decision)
    except (sqlite3.Error, ValueError, TypeError, OSError):
        emit(
            "[Satou] Review ditolak: perlu dua Source ID dari kandidat "
            "/provenance-clusters 20 dan keputusan valid: "
            + ", ".join(sorted(DECISIONS))
        )
        return
    if not preview.changed:
        emit("[Satou] Keputusan sama dengan versi terbaru; tidak menyimpan.")
        return
    pair = preview.snapshot
    emit(
        f"[Satou] Preview review pair #{pair.source_a}/#{pair.source_b} "
        f"-> {decision} (v{preview.expected_version+1})."
    )
    emit("  Sinyal kandidat: " + ",".join(pair.reasons))
    emit(
        "  Ini PENILAIAN MANUAL, bukan verifikasi fakta atau "
        "independensi sumber. Status klaim tidak berubah."
    )
    try:
        answer = approve("Simpan review lokal? ketik YA: ")
    except (KeyboardInterrupt, EOFError, OSError):
        answer = None
    if answer != "YA":
        emit("[Satou] Review dibatalkan. Tidak ada perubahan database.")
        return
    try:
        written = store.commit(preview, approved=True)
    except (sqlite3.Error, ValueError, TypeError, OSError):
        emit(
            "[Satou] Review tidak disimpan: pasangan/sinyal/versi berubah "
            "selama persetujuan. Periksa lagi sebelum mencoba."
        )
        return
    if written:
        emit(
            f"[Satou] Pair #{pair.source_a}/{pair.source_b} "
            f"review v{preview.expected_version+1} disimpan lokal "
            "(manual_unverified)."
        )
    else:
        emit("[Satou] Tidak ada perubahan review tersimpan.")
