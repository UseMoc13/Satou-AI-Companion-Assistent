"""v5.12: explicit, foreground, consent-gated research for one queue job.

No background worker, hidden fallback, cloud model or fact promotion.
All live HTTP is delegated to the existing search_with_consent path.
"""
from __future__ import annotations

from copy import copy
from pathlib import Path
import sqlite3

from satou.memory.knowledge import KnowledgeStore
from satou.research.public_query import public_query_from_claim
from satou.research.queue import ResearchQueueStore
from satou.research.source_quality import format_source_audit
from satou.tools.knowledge_manager import maybe_store_web_sources
from satou.tools.web_manager import search_with_consent
from satou.tools.web_search import SearchError, search_web


def _enabled(settings) -> bool:
    return (getattr(settings, "research_mode", "off") == "hybrid"
            and getattr(settings, "research_local_queue", False)
            and getattr(settings, "knowledge_enabled", False)
            and getattr(settings, "knowledge_claims_enabled", False)
            and getattr(settings, "research_web_mode", "off") == "manual"
            and getattr(settings, "web_search_mode", "off") == "manual")


def run_research_job(settings, job_id: int, *, search_fn=search_web,
                     approve=input, emit=print) -> None:
    """Run at most one web request; permission belongs only to this call.

    Research job state remains needs_web_permission even after consent;
    local evidence is saved only using the EXISTING knowledge opt-in.
    """
    if not _enabled(settings):
        emit("[Satou] Riset web antrean nonaktif. Perlu mode hybrid, "
             "queue lokal, Knowledge/Claims, dan kedua mode web manual.")
        return
    if (type(job_id) is not int or job_id < 1
            or type(getattr(settings, "research_max_web_requests_per_run", 0)) is not int
            or settings.research_max_web_requests_per_run < 1):
        emit("[Satou] ID job atau batas permintaan riset tidak valid.")
        return
    data_dir = getattr(settings, "data_dir", None)
    if data_dir is None:
        emit("[Satou] Direktori Knowledge Store belum tersedia.")
        return

    try:
        queue = ResearchQueueStore(KnowledgeStore(Path(data_dir)))
        job = queue.get(job_id)
        if job.state != "needs_web_permission":
            emit("[Satou] Job belum layak riset web. Jalankan /research-local "
                 f"{job_id}, atau selesaikan tinjauan manusia terlebih dahulu.")
            return
        # local_check checks policy, exact claim fingerprint, and privacy,
        # without changing the state of an already locally checked job.
        if not queue.local_check(job_id)["web_required"]:
            raise ValueError("Alasan klaim memerlukan tinjauan manusia")
        claim, _ = queue._claim(job.claim_id)
        query = public_query_from_claim(claim)
    except (ValueError, TypeError, OSError, sqlite3.Error):
        emit("[Satou] Job tidak dapat dijalankan: cek status, "
             "versi klaim, dan privasi. Tidak ada akses internet.")
        return

    # A private copy prevents modifying Settings, which may be a frozen
    # dataclass. Disable fallback to enforce ONE network request maximum,
    # even when the normal /search command has a fallback provider.
    one_provider = copy(settings)
    object.__setattr__(one_provider, "web_fallback_provider", "off")

    def checked_search(search_query: str, **kwargs):
        # The operator can cancel/change the job during the permission
        # prompt; recheck immediately before the actual network request.
        try:
            current = queue.get(job_id)
            if current.state != "needs_web_permission":
                raise ValueError("Job sudah tidak aktif")
            if not queue.local_check(job_id)["web_required"]:
                raise ValueError("Bukti kini perlu review manusia")
            current_claim, _ = queue._claim(current.claim_id)
            if public_query_from_claim(current_claim) != query:
                raise ValueError("Klaim berubah")
        except (ValueError, TypeError, OSError, sqlite3.Error):
            raise SearchError("Job dibatalkan atau berubah sebelum permintaan") from None
        try:
            return search_fn(search_query, **kwargs)
        except (SearchError, ValueError, OSError, RuntimeError):
            # Never expose provider exception messages or credentials.
            raise SearchError("Permintaan riset web gagal") from None

    emit(f"[Satou] Job #{job_id}: kueri hanya dari candidate publik.")
    emit("  Pencarian ini hanya berjalan atas perintah ini; "
         "provider meminta YA untuk HTTP, tanpa izin tersimpan.")
    try:
        results = search_with_consent(
            query, one_provider, search_fn=checked_search,
            approve=approve, emit=emit,
        )
    except (ValueError, TypeError, OSError, sqlite3.Error):
        emit("[Satou] Pencarian tidak dapat diproses dengan aman.")
        return
    if not results:
        emit("[Satou] Tidak ada hasil riset yang dipakai; "
             "job tidak berubah dan bisa dicoba kembali secara manual.")
        return

    for index, source in enumerate(results, 1):
        emit(f"  [{index}] {source.title[:160]}")
        emit(f"      {source.url[:500]}")
        emit(f"      {source.snippet[:550]}")

    for line in format_source_audit(results):
        emit(line)

    if getattr(settings, "knowledge_auto_save", False):
        try:
            added = maybe_store_web_sources(settings, results)
            if added is None:
                emit("[Satou] Knowledge Store tidak menyimpan hasil.")
            else:
                emit(f"[Satou] Knowledge Store: {added[0]} sumber/catatan baru, "
                     f"{added[1]} relasi sumber baru.")
        except (ValueError, TypeError, OSError, RuntimeError, sqlite3.Error):
            emit("[Satou] Penyimpanan sumber gagal tanpa mengubah review lama.")
    else:
        emit("[Satou] Hasil hanya ditampilkan; tidak disimpan karena "
             "SATOU_KNOWLEDGE_AUTO_SAVE=false.")
    emit("[Satou] Job tetap needs_web_permission, semua klaim tetap "
         "candidate. Hasil web bukan verifikasi fakta.")
