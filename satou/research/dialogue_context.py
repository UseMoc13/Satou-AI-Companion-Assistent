"""v5.15 phase 2 — ephemeral, opt-in, same-session research context.

No disk persistence, model, network, new database or topic inference.
Only a successfully audited *explicit numeric* public candidate Claim ID
may become the active context; an exact, narrow follow-up phrase can use it.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Callable

MAX_CONTEXT_AGE_SECONDS = 300
_MAX_FOLLOWUP_CHARS = 110

# Tight full-string allowlist: prevent broad questions on unrelated topics
# silently resolving to the previous claim. No arbitrary user text is stored.
_KINDS = (
    ("next_steps", (
        "apa langkah berikutnya", "apa langkah selanjutnya",
        "langkah berikutnya apa", "langkah selanjutnya apa",
        "apa yang harus diperiksa berikutnya",
        "apa yang harus dicek berikutnya",
        "apa yang perlu diperiksa selanjutnya",
        "apa yang harus saya lakukan berikutnya",
        "lanjutnya bagaimana",
    )),
    ("gaps", (
        "apa kekurangannya", "apa yang kurang",
        "apa kekurangan buktinya", "apa yang masih kurang",
        "bukti apa yang kurang", "apa kelemahan buktinya",
        "apa keterbatasannya", "kenapa buktinya kurang",
    )),
    ("sources", (
        "bagaimana sumbernya", "bagaimana kualitas sumbernya",
        "apakah sumbernya independen", "apakah sumbernya terpercaya",
        "bagaimana dependensi sumbernya",
        "berapa sumbernya", "berapa evidence nya",
        "berapa buktinya",
    )),
    ("status", (
        "bagaimana statusnya", "apakah sudah terverifikasi",
        "apakah sudah terbukti", "apakah itu benar",
        "bagaimana hasil auditnya", "apa hasil pemeriksaannya",
        "bagaimana reviewnya",
    )),
)
_PHRASES = {phrase: kind for kind, group in _KINDS for phrase in group}


def followup_kind(text: str) -> str | None:
    if type(text) is not str:
        return None
    if (not text or len(text) > _MAX_FOLLOWUP_CHARS
            or text.lstrip().startswith(("/", "!"))):
        return None
    value = " ".join(text.casefold().strip().split())
    value = re.sub(r"[?.!]+$", "", value).strip()
    # Full match against fixed phrases, not substring or semantic guess.
    # Reject mentions of a new claim ID, topic, person or web command.
    return _PHRASES.get(value)


@dataclass(frozen=True)
class ContextLookup:
    claim_id: int | None
    expired: bool


class ResearchDialogueSession:
    """Only a numeric ID + monotonic timestamp, private to one Assistant.

    No saved conversation text, source URLs, claim snippets or author names.
    """

    def __init__(self, *, ttl_seconds: int = MAX_CONTEXT_AGE_SECONDS,
                 clock: Callable[[], float] | None = None):
        if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= 3600:
            raise ValueError("Invalid research context TTL")
        self._clock = clock if clock is not None else time.monotonic
        self._ttl = ttl_seconds
        self._claim_id: int | None = None
        self._updated_at: float | None = None

    def clear(self) -> None:
        self._claim_id = None
        self._updated_at = None

    def remember(self, claim_id: int) -> None:
        if type(claim_id) is not int or not 1 <= claim_id <= 999_999_999:
            raise ValueError("Cannot remember invalid Claim ID")
        self._claim_id = claim_id
        self._updated_at = self._clock()

    def recognizes(self, text: str) -> bool:
        return self._claim_id is not None and followup_kind(text) is not None

    def lookup(self) -> ContextLookup:
        if self._claim_id is None or self._updated_at is None:
            return ContextLookup(None, False)
        if (self._clock() < self._updated_at or
                self._clock() - self._updated_at > self._ttl):
            return ContextLookup(None, True)
        return ContextLookup(self._claim_id, False)


def followup_reply(claim_id: int, kind: str, settings) -> str:
    """Read existing local evidence only; all content is fixed diagnostic text."""
    if (type(claim_id) is not int or not 1 <= claim_id <= 999_999_999
            or kind not in {"next_steps", "gaps", "sources", "status"}):
        raise ValueError("Invalid research context")
    # Reuse precisely the same safety and privacy checks as Phase 1.
    from satou.research.conversational_advisor import (
        _ReadOnlyKnowledge, _FLAG_TEXT, _ADVICE_TEXT,
    )
    from satou.research.unified_assessment import assess_claim
    from satou.research.audit_timeline import recommend_next_steps
    import sqlite3
    from pathlib import Path

    if not (getattr(settings, "knowledge_enabled", False)
            and getattr(settings, "knowledge_claims_enabled", False)):
        return (
            "Konteks audit tidak tersedia: Knowledge/Claims dinonaktifkan. "
            "Sebutkan satu Claim ID setelah fitur aktif."
        )
    directory = getattr(settings, "data_dir", None)
    if directory is None:
        return "Direktori Knowledge Store tidak tersedia. Sebutkan Claim ID lagi."
    try:
        assessment = assess_claim(_ReadOnlyKnowledge(Path(directory)), claim_id)
        flags = tuple(assessment.flags)
        lines = [
            f"Audit lanjutan klaim #{claim_id}: UNVERIFIED (bukan fact check)."
        ]
        if kind == "next_steps":
            advice = recommend_next_steps(assessment)[:3]
            if advice:
                for step in advice:
                    detail = _ADVICE_TEXT.get(step.code)
                    if detail:
                        lines.append("Saran: " + detail)
            else:
                lines.append(
                    "Belum ada saran spesifik dari audit tersimpan; "
                    "review manual tetap diperlukan."
                )
        elif kind == "gaps":
            if flags:
                for flag in flags:
                    detail = _FLAG_TEXT.get(flag)
                    if detail:
                        lines.append(detail)
            else:
                lines.append(
                    "Tidak ada flag diagnostik pada jendela audit terbatas; "
                    "ini tidak berarti klaim terbukti."
                )
        elif kind == "sources":
            inspected = len(assessment.claim_evidence.inspected)
            lines += [
                f"Evidence tertaut: {assessment.claim_evidence.linked_total}; "
                f"diperiksa: {inspected}; URL tertaut yang diperiksa: "
                f"{assessment.linked_urls_total}.",
                "Banyak URL bukan bukti banyaknya evidence independen. "
                "Independensi penerbit/sumber belum dibuktikan.",
            ]
            if "possible_source_dependency" in flags:
                lines.append(
                    "Ada kandidat dependensi antarsumber; hubungan "
                    "tersebut memerlukan review manusia."
                )
        elif kind == "status":
            lines.append(
                f"Evidence tertaut: {assessment.claim_evidence.linked_total}; "
                f"diperiksa: {len(assessment.claim_evidence.inspected)}."
            )
            if flags:
                lines.append("Flag audit: " + ", ".join(flags))
            lines.append(
                "Label review atau kemiripan sumber tidak boleh "
                "menjadi bukti otomatis bahwa klaim benar."
            )
        lines += [
            f"Detail manual: /research-assessment {claim_id} atau "
            f"/research-next-steps {claim_id}. "
            "Perintah tersebut tidak dijalankan otomatis.",
            "Konteks hanya di memori sesi; tidak ada model, HTTP, "
            "task riset, perubahan database atau izin internet.",
        ]
        return "\n".join(lines)
    except (sqlite3.Error, ValueError, OSError, TypeError):
        return (
            "Konteks audit tidak tersedia: klaim mungkin berubah, "
            "sudah bukan kandidat publik atau database tidak siap. "
            "Sebutkan satu Claim ID lagi. Tidak ada perubahan data."
        )
