"""Satou E2 local CLI: explicit human assessment, never automatic truth.

No new web/model calls. Read commands do not mutate any database.
The review command is doubly gated: a default-OFF setting plus
exact uppercase YA after bounded local-only inspection.
"""
from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timezone

from satou.research.human_evidence_ledger import (
    HumanEvidenceLedger, DECISIONS, EvidenceSnapshot,
)

_MAX_DISPLAY = 360
_PRIVATE = re.compile(
    r"(?i)(?:[\w.+-]+@[\w.-]+\.[a-z]{2,}|"
    r"(?:api[_ -]?key|access[_ -]?token|password|secret)\s*[:=]\s*\S+|"
    r"[a-z]:\\(?:users|windows)\\\S+|"
    r"https?://[^\s]+[?][^\s]+)"
)
_CONTROLS = re.compile(r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")


def _safe_excerpt(raw: str, max_length: int = _MAX_DISPLAY) -> str:
    # Human explicitly opted to see local excerpts on screen. Still hide
    # obvious credentials, personal emails, ANSI controls and URL query params.
    t = _CONTROLS.sub(" ", raw)
    t = _PRIVATE.sub("[redacted]", t)
    t = " ".join(t.split())
    return t[:max_length] + ("…" if len(t) > max_length else "")


def _show(s: EvidenceSnapshot, emit, *, include_content: bool) -> None:
    emit(
        f"[Satou] E2 pasangan klaim #{s.claim_id} / bukti #{s.evidence_id}"
        f" | sumber terhubung: {s.source_count} URL"
        " (bukan bukti independensi)."
    )
    emit("  Kutipan cocok dalam excerpt lokal: "
         + ("ya" if s.quote_in_excerpt else "TIDAK"))
    emit("  Fingerprint versi bukti: " + s.fingerprint[:16])
    if include_content:
        emit("  Menampilkan cuplikan tersimpan **di terminal lokal**. "
             "Jangan bagikan log tanpa memeriksa informasi sensitif.")
        emit("  Klaim kandidat: " + _safe_excerpt(s.claim, 230))
        emit("  Kutipan terkait: " + _safe_excerpt(s.quote, 250))
        emit("  Konteks tersimpan: " + _safe_excerpt(s.excerpt, 350))
        emit("  Domain tercatat: " +
             (", ".join(s.source_hosts[:5]) if s.source_hosts else "-"))
    emit("  Penilaian hubungan klaim-kutipan bukan VERIFIKASI FAKTA "
         "atau sertifikasi kredibilitas penerbit.")


def evidence_ledger_status(settings) -> list[str]:
    if not getattr(settings, "knowledge_enabled", False):
        return ["[Satou] E2 ledger tidak tersedia; Knowledge OFF."]
    try:
        total, unique, stale = HumanEvidenceLedger(settings).status()
        return [
            "[Satou] E2 Human Evidence Ledger (metadata baca-saja):",
            f"  Riwayat review: {total} | pasangan direview: {unique} "
            f"| versi terbaru tidak sesuai bukti aktif: {stale}.",
            "  Write: " + (
                "diizinkan hanya dengan YA per review"
                if getattr(settings, "evidence_ledger_write_enabled", False)
                else "OFF (default)"
            ),
            "  Review manusia = penilaian terbatas, bukan fakta BENAR.",
        ]
    except (ValueError, sqlite3.Error, OSError, TypeError):
        return ["[Satou] E2 ledger tidak dapat dibaca; "
                "tidak ada review dibuat atau fakta ditandai benar."]


def evidence_ledger_inspect(settings, claim_id: int, evidence_id: int,
                            *, emit=print) -> None:
    if not getattr(settings, "knowledge_enabled", False):
        emit("[Satou] Knowledge Store OFF.")
        return
    try:
        result = HumanEvidenceLedger(settings).inspect(claim_id, evidence_id)
        _show(result, emit, include_content=True)
    except (ValueError, sqlite3.Error, OSError, TypeError):
        emit("[Satou] Pair tidak dapat diperiksa. "
             "Gunakan Claim ID dan Evidence ID yang sudah tertaut.")


def evidence_ledger_history(settings, claim_id: int, evidence_id: int,
                            limit: int = 10, *, emit=print) -> None:
    if not getattr(settings, "knowledge_enabled", False):
        emit("[Satou] Knowledge Store OFF.")
        return
    try:
        records = HumanEvidenceLedger(settings).history(claim_id, evidence_id, limit)
        emit(f"[Satou] E2 review history klaim #{claim_id} / bukti #{evidence_id}"
             " (baca-saja):")
        if not records:
            emit("  Belum ada penilaian manusia tersimpan.")
        for r in records:
            dt = datetime.fromtimestamp(r.reviewed_at, timezone.utc)
            state = "sesuai versi saat ini" if r.current else "HISTORIS/stale"
            emit(f"  v{r.version} | {r.decision} | {state} | "
                 f"{dt:%Y-%m-%d %H:%M} UTC")
        emit("  Tidak memengaruhi status kandidat klaim.")
    except (ValueError, sqlite3.Error, OSError, TypeError, OverflowError):
        emit("[Satou] Riwayat E2 tidak tersedia; tidak ada perubahan.")


def evidence_ledger_review(settings, claim_id: int, evidence_id: int,
                           decision: str, *, approve=input, emit=print) -> None:
    if not getattr(settings, "knowledge_enabled", False):
        emit("[Satou] Knowledge Store OFF.")
        return
    if not getattr(settings, "evidence_ledger_write_enabled", False):
        emit("[Satou] Human Evidence Ledger write OFF (default). "
             "Aktifkan SATOU_EVIDENCE_LEDGER_WRITE_ENABLED=true "
             "secara eksplisit dan restart Satou jika ingin review manual.")
        return
    try:
        ledger = HumanEvidenceLedger(settings)
        preview = ledger.preview(claim_id, evidence_id, decision)
    except (ValueError, sqlite3.Error, OSError, TypeError):
        emit("[Satou] Preview review ditolak. "
             "Periksa pasangan tertaut dan keputusan: "
             + ", ".join(sorted(DECISIONS)))
        return
    if not preview.changed:
        emit("[Satou] Review sama dengan versi bukti aktif; tidak menulis.")
        return
    _show(preview.snapshot, emit, include_content=True)
    emit(f"  Keputusan manusia: {decision} "
         f"(riwayat v{preview.expected_version + 1}).")
    emit("  Keputusan ini BUKAN fakta terverifikasi; "
         "tidak mengubah status klaim, sumber, atau memory.")
    try:
        answer = approve("Simpan penilaian manusia untuk versi ini? ketik YA: ")
    except (KeyboardInterrupt, EOFError, OSError):
        answer = None
    if answer != "YA":
        emit("[Satou] E2 review dibatalkan. Tidak menulis data.")
        return
    try:
        changed = ledger.commit(preview, approved=True)
    except (ValueError, sqlite3.Error, OSError, TypeError):
        emit("[Satou] E2 commit ditolak: "
             "bukti atau versi review berubah saat persetujuan. "
             "Periksa ulang sumber; tidak ada klaim dipromosikan.")
        return
    if changed:
        emit(f"[Satou] E2 riwayat v{preview.expected_version+1} "
             "disimpan lokal (human_unverified).")
    else:
        emit("[Satou] E2 tidak ada perubahan.")
