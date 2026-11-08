"""Satou v5.17-E3: conservative, opt-in one-claim grounded response.

This is a *deterministic, read-only pilot*, NOT a new LLM prompt, general
semantic fact checker, automatic RAG answer, or voice pipeline. A generated
citation refers ONLY to an existing claim/evidence pair with the current
fingerprint and a current, explicit E2 human "supports_quote" revision.

A successful review proves neither source credibility nor world truth.
Absent/stale/contradictory review, stale source, mismatching topic or unsafe
text -> abstain without a model call or invented citation.
"""
from __future__ import annotations

import re
import sqlite3
import time
import unicodedata
from contextlib import closing
from dataclasses import dataclass

from satou.research.human_evidence_ledger import (
    HumanEvidenceLedger, _snapshot, _latest, _table_exists, _positive_id,
)
from satou.tools.evidence_ledger_manager import _safe_excerpt

# Strict single-claim matching; intentionally rejects many reasonable
# paraphrases rather than risk unsupported question/claim relations.
_WORDS = re.compile(r"[^\W_]+", re.UNICODE)
_STOP = frozenset({
    "apa", "apakah", "adalah", "itu", "ini", "yang", "di", "ke", "dari",
    "dalam", "dengan", "untuk", "sebagai", "sebuah", "seorang", "dan",
    "atau", "mengenai", "tentang", "jelaskan", "menurut", "sumber",
    "klaim", "fakta", "benar", "benarkah", "bahwa", "berdasarkan",
    "pada", "the", "is", "a", "an", "of", "what", "does", "did",
})
_NEGATION = frozenset({"tidak", "bukan", "belum", "tanpa", "never", "not", "no"})
_REASON = {
    "disabled": "Grounded Answer E3 OFF (default); tidak ada DB/model diakses.",
    "knowledge_off": "Knowledge Store OFF; E3 tidak dapat memeriksa bukti.",
    "bad_input": "Gunakan pertanyaan singkat yang relevan dan ID positif.",
    "no_evidence": "Pasangan klaim dan bukti tidak tersedia atau skema belum siap.",
    "no_review": "Belum ada penilaian manusia E2 untuk pasangan ini.",
    "stale_review": "Isi klaim atau sumber berubah; penilaian E2 perlu ditinjau ulang.",
    "not_support": "Keputusan manusia terbaru tidak menyatakan kutipan mendukung klaim.",
    "source_expired": "Catatan sumber kedaluwarsa; perlu pemeriksaan ulang.",
    "inconsistent": "Bukti tidak memiliki kutipan terhubung yang sesuai atau tautan sumber.",
    "conflicting": "Ada penilaian manusia terbaru yang bertentangan pada klaim ini.",
    "claim_status": "Status kandidat klaim tidak layak dijawab secara tegas.",
    "ambiguous_claim": "Klaim terlalu panjang/majemuk untuk kontrak satu-klaim E3.",
    "topic_mismatch": "Pertanyaan tidak cocok secara ketat dengan satu klaim tersebut.",
    "unsafe_display": "Klaim memuat teks yang tidak aman untuk ditampilkan.",
    "db_error": "Data lokal tidak dapat dibaca; tidak ada klaim dipromosikan.",
}


@dataclass(frozen=True)
class GroundedResult:
    eligible: bool
    code: str
    response: str
    citation: str | None = None


def _deny(code: str) -> GroundedResult:
    return GroundedResult(False, code,
        "[Satou E3] Belum cukup bukti untuk menjawab dengan pasti. "
        + _REASON[code] + " Tidak ada sitasi diberikan.")


def _terms(raw: str) -> set[str]:
    clean = unicodedata.normalize("NFKC", raw).casefold()
    return {word for word in _WORDS.findall(clean)
            if len(word) >= 2 and word not in _STOP}


def _matches(question: str, claim: str) -> bool:
    if not (12 <= len(question) <= 240) or any(
        ord(ch) < 32 or ord(ch) == 127 for ch in question
    ):
        return False
    qs = _terms(question)
    cs = _terms(claim)
    # An explicit negative clause may invert the factual meaning.
    if _NEGATION.intersection(qs) and not _NEGATION.intersection(cs):
        return False
    # All substantive query terms must be covered literally by the claim;
    # at least two anchors avoid a match solely on a game/person name.
    return len(qs) >= 2 and qs <= cs


def _single_claim_text(claim: str) -> str | None:
    if not (4 <= len(claim) <= 260):
        return None
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in claim):
        return None
    # Multiple independent sentences/clauses are excluded from the pilot.
    core = claim.rstrip(" .")
    if any(mark in core for mark in ("\n", ";", "?", "!", ". ")):
        return None
    if re.search(r"(?i)\b(?:dan juga|serta|while|whereas)\b", core):
        return None
    if re.search(r"[\u202a-\u202e\u2066-\u2069]", core):
        return None
    safe = _safe_excerpt(core, 260)
    if "[redacted]" in safe.casefold() or "…" in safe:
        return None
    # Prevent a stored fake citation from posing as the generated E3 ID.
    if re.search(r"\[(?:E[0-9]*|Bukti):[^]]+\]", safe, re.IGNORECASE):
        return None
    return safe


def _current_contradiction(db, claim_id: int, selected_evidence_id: int) -> bool:
    # Scan a bounded number of other E2 reviewed links. Beyond the bound,
    # refuse rather than claim absence of contradictory human evaluations.
    rows = db.execute(
        "SELECT DISTINCT e.id FROM knowledge_claim_evidence e "
        "JOIN knowledge_human_evidence_ledger h "
        "ON h.claim_evidence_id=e.id AND h.claim_id=e.claim_id "
        "WHERE e.claim_id=? AND e.id !=? ORDER BY e.id LIMIT 65",
        (claim_id, selected_evidence_id),
    ).fetchall()
    if len(rows) > 64:
        return True
    for (eid,) in rows:
        latest = _latest(db, claim_id, int(eid))
        if latest is None or latest[1] != "contradicts_quote":
            continue
        snapshot = _snapshot(db, claim_id, int(eid))
        if snapshot is not None and latest[2] == snapshot.fingerprint:
            return True
    return False


def grounded_status(settings) -> tuple[str, ...]:
    active = bool(getattr(settings, "grounded_answer_enabled", False))
    if not active:
        return ("[Satou E3] Grounded Answer: OFF (default).",
                "  Aktifkan SATOU_GROUNDED_ANSWER_ENABLED=true secara eksplisit.",
                "  Status tidak membuka database, Ollama, browser, atau GPU.")
    return (
        "[Satou E3] Grounded Answer: ON (eksperimen satu klaim, read-only).",
        "  Memerlukan review E2 supports_quote versi TERKINI, sumber fresh, "
        "dan kecocokan ketat pertanyaan.",
        "  Hanya satu klaim per jawaban; tanpa LLM, cloud, web, memory, "
        "atau pengubahan TaskFrame.",
        "  Review manusia TIDAK sama dengan verifikasi fakta independen.",
    )


def grounded_answer(settings, claim_id: int, evidence_id: int,
                    question: str, *, now: int | None = None) -> GroundedResult:
    """One explicit source-grounded atomic answer; default fail-closed.

    Read all data within one SQLite read transaction. A later source edit
    cannot retroactively alter the citation version described in the reply.
    There are no model requests, SQL writes or implicit source selection.
    """
    if not getattr(settings, "grounded_answer_enabled", False):
        return _deny("disabled")
    if not getattr(settings, "knowledge_enabled", False):
        return _deny("knowledge_off")
    try:
        _positive_id(claim_id)
        _positive_id(evidence_id)
        if type(question) is not str or not question.strip() or len(question) > 240:
            return _deny("bad_input")
    except ValueError:
        return _deny("bad_input")

    try:
        stamp = int(time.time()) if now is None else int(now)
        ledger = HumanEvidenceLedger(settings)
        with closing(ledger._ro()) as db:
            db.execute("BEGIN")
            snap = _snapshot(db, claim_id, evidence_id)
            if snap is None:
                return _deny("no_evidence")
            if not _table_exists(db):
                return _deny("no_review")
            latest = _latest(db, claim_id, evidence_id)
            if latest is None:
                return _deny("no_review")
            if snap.fingerprint != latest[2]:
                return _deny("stale_review")
            if latest[1] != "supports_quote":
                return _deny("not_support")
            if (snap.source_count < 1 or not snap.quote_in_excerpt
                    or "untrusted_url" in snap.source_hosts):
                return _deny("inconsistent")
            row = db.execute(
                "SELECT c.status,k.fresh_until FROM knowledge_claims c "
                "JOIN knowledge_claim_evidence e ON e.claim_id=c.id "
                "JOIN knowledge_items k ON k.id=e.knowledge_id "
                "WHERE c.id=? AND e.id=?",
                (claim_id, evidence_id),
            ).fetchone()
            if row is None:
                return _deny("no_evidence")
            if row[0] not in ("candidate", "supported"):
                return _deny("claim_status")
            if int(row[1]) <= stamp:
                return _deny("source_expired")
            if _current_contradiction(db, claim_id, evidence_id):
                return _deny("conflicting")
            safe_claim = _single_claim_text(snap.claim)
            if safe_claim is None:
                return _deny("ambiguous_claim")
            if not _matches(question.strip(), safe_claim):
                return _deny("topic_mismatch")
            # Citation is assembled exclusively from the matched database
            # pair and its current SHA-256 fingerprint, never from an LLM,
            # user-entered citation, or a copied web excerpt.
            citation = f"[E3:{claim_id}:{evidence_id}:{snap.fingerprint[:16]}]"
            reply = (
                "[Satou E3] Menurut satu kutipan tersimpan yang telah "
                "dinilai mendukung oleh peninjau manusia, klaim kandidatnya: "
                f"{safe_claim}. {citation}\n"
                "Catatan: sumber belum diverifikasi secara independen. "
                "Ini bukan kepastian fakta atau hasil pencarian web langsung."
            )
            return GroundedResult(True, "scoped_human_support", reply, citation)
    except (sqlite3.Error, ValueError, OSError, TypeError, OverflowError):
        return _deny("db_error")
