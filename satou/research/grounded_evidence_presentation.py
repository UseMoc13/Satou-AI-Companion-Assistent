"""Satou v5.17-E3b: opt-in, human-readable evidence presentation.

Deliberately NO LLM paraphrasing. This layer frames an EXISTING, bounded
E3-eligible candidate and its exact stored evidence quote with fixed
Indonesian language templates. It is not claim verification, web research,
or an auto-grounding hook for ordinary text/voice/streaming.

Access needs BOTH separate E3 and E3b flags. Two-step gate rechecks
the fingerprint and E2 human decision within an SQLite read transaction
after E3's eligibility decision; if anything changed, abstain safely.
"""
from __future__ import annotations

import re
import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass

from satou.research.grounded_answer_contract import (
    _current_contradiction, _matches, _single_claim_text, grounded_answer,
)
from satou.research.human_evidence_ledger import (
    HumanEvidenceLedger, _latest, _snapshot, _table_exists,
)
from satou.tools.evidence_ledger_manager import _safe_excerpt

_FORGED_CITATION = re.compile(r"\[(?:E\d*|Bukti):[^]]+\]", re.IGNORECASE)
_BIDI = re.compile(r"[\u202a-\u202e\u2066-\u2069]")
_MAX_QUOTE_CHARS = 220
_URL_LIKE = re.compile(r"(?i)(?:https?://|www\\.)")


@dataclass(frozen=True)
class GroundedPresentation:
    eligible: bool
    code: str
    response: str
    citation: str | None = None


def _abstain(code: str) -> GroundedPresentation:
    return GroundedPresentation(
        False, code,
        "[Satou E3b] Belum cukup bukti untuk menyusun jawaban berbasis kutipan. "
        "Tidak ada sitasi yang diberikan.",
        None,
    )


def presentation_status(settings) -> tuple[str, ...]:
    enabled = getattr(settings, "grounded_presentation_enabled", False) is True
    if not enabled:
        return (
            "[Satou E3b] Evidence Presentation: OFF (default).",
            "  SATOU_GROUNDED_PRESENTATION_ENABLED=false.",
            "  Status tidak membuka DB, model, browser, atau sensor GPU.",
        )
    e3_enabled = getattr(settings, "grounded_answer_enabled", False) is True
    if not e3_enabled:
        return (
            "[Satou E3b] Evidence Presentation: ON, tetapi E3 OFF.",
            "  E3b membutuhkan SATOU_GROUNDED_ANSWER_ENABLED=true juga.",
            "  Tidak ada akses DB atau model saat membaca status.",
        )
    return (
        "[Satou E3b] Evidence Presentation: ON, E3: ON (eksperimen read-only).",
        "  /grounded-brief: bingkai klaim tunggal tanpa parafrase model.",
        "  /grounded-panel: tampilkan kutipan lokal terbatas dan hostname sumber.",
        "  Hanya untuk pasangan klaim-bukti dengan E2 supports_quote terkini.",
        "  Human review tidak membuktikan fakta atau independensi sumber.",
    )


def _safe_quote(quote: str) -> str | None:
    if type(quote) is not str or not 1 <= len(quote) <= _MAX_QUOTE_CHARS:
        return None
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in quote):
        return None
    if (_BIDI.search(quote) or _FORGED_CITATION.search(quote)
            or _URL_LIKE.search(quote)):
        return None
    safe = _safe_excerpt(quote, _MAX_QUOTE_CHARS)
    if not safe.strip() or "[redacted]" in safe.casefold() or "…" in safe:
        return None
    return safe


def grounded_presentation(
    settings, claim_id: int, evidence_id: int, question: str,
    *, style: str = "brief", now: int | None = None,
) -> GroundedPresentation:
    """One-shot explicit local source panel; all paths fail closed.

    E3b never fetches external sources, auto-verifies, persists any state,
    accesses private conversation history, invokes an LLM, or changes the
    existing human ledger. On refusal NO claim/quote/host is disclosed.
    """
    if style not in ("brief", "panel"):
        return _abstain("invalid_style")
    if getattr(settings, "grounded_presentation_enabled", False) is not True:
        return _abstain("disabled")
    if getattr(settings, "grounded_answer_enabled", False) is not True:
        return _abstain("e3_disabled")
    if getattr(settings, "knowledge_enabled", False) is not True:
        return _abstain("knowledge_off")
    try:
        clock = int(time.time()) if now is None else int(now)
        # Run E3's entire eligibility policy first. Do not reproduce or
        # loosen its matching, decision or expiry gates in this layer.
        gate = grounded_answer(
            settings, claim_id, evidence_id, question, now=clock,
        )
        if not gate.eligible or not gate.citation:
            return _abstain(gate.code)

        # Reacquire a fresh, consistent SQLite snapshot and check that the
        # exact ID/fingerprint cited by E3 is STILL current. This closes
        # the cross-read snapshot race if the original source changed.
        ledger = HumanEvidenceLedger(settings)
        with closing(ledger._ro()) as db:
            db.execute("BEGIN")
            snap = _snapshot(db, claim_id, evidence_id)
            if snap is None or not _table_exists(db):
                return _abstain("changed")
            latest = _latest(db, claim_id, evidence_id)
            if (latest is None or latest[1] != "supports_quote"
                    or latest[2] != snap.fingerprint):
                return _abstain("changed")
            citation = f"[E3:{claim_id}:{evidence_id}:{snap.fingerprint[:16]}]"
            if gate.citation != citation:
                return _abstain("changed")
            if (not snap.quote_in_excerpt or snap.source_count < 1
                    or "untrusted_url" in snap.source_hosts
                    or _current_contradiction(db, claim_id, evidence_id)):
                return _abstain("changed")
            row = db.execute(
                "SELECT c.status,k.fresh_until FROM knowledge_claims c "
                "JOIN knowledge_claim_evidence e ON e.claim_id=c.id "
                "JOIN knowledge_items k ON k.id=e.knowledge_id "
                "WHERE c.id=? AND e.id=?",
                (claim_id, evidence_id),
            ).fetchone()
            if (row is None or row[0] not in ("candidate", "supported")
                    or int(row[1]) <= clock):
                return _abstain("changed")
            claim = _single_claim_text(snap.claim)
            if claim is None or not _matches(question, claim):
                return _abstain("changed")
            # Avoid accidental exposure of complete URLs copied into
            # candidate claims; E3b displays no full URL in any role.
            if _URL_LIKE.search(claim):
                return _abstain("unsafe_claim")
            quote = _safe_quote(snap.quote)
            if quote is None:
                return _abstain("unsafe_quote")
            hosts = tuple(snap.source_hosts)
            source_count = snap.source_count

        # At this point, all presented text is derived from the same
        # explicitly selected, version-consistent local snapshot. No model
        # gets to rewrite, expand, or invent a citation. The original
        # candidate wording is kept verbatim within the fixed framing.
        brief = (
            "[Satou E3b] Berdasarkan satu kutipan yang hubungan dengan "
            "klaimnya telah ditinjau manusia, catatan tersebut menyebut: "
            f"{claim}. {citation}\n"
            "Ini masih klaim kandidat; kebenaran dan independensi "
            "sumber belum diverifikasi."
        )
        if style == "brief":
            return GroundedPresentation(True, "bounded_brief", brief, citation)

        # Explicit panel command may show bounded local quote and hostnames.
        # Hostnames and URL counts do NOT imply corroboration or trust.
        shown_hosts = ", ".join(hosts[:3])
        if len(hosts) > 3:
            shown_hosts += f" (+{len(hosts)-3} domain lain)"
        panel = (
            brief + "\n"
            f"  Bukti lokal (kutipan, belum diverifikasi): “{quote}”\n"
            f"  Hostname tercatat: {shown_hosts or '(tidak diketahui)'}\n"
            f"  Tautan ke item sumber: {source_count} "
            "(bukan jumlah sumber independen).\n"
            f"  Referensi internal: {citation}. "
            "Gunakan /evidence-ledger-inspect untuk melihat konteks tersimpan."
        )
        return GroundedPresentation(True, "bounded_panel", panel, citation)
    except (sqlite3.Error, ValueError, TypeError, OSError, OverflowError):
        return _abstain("db_error")
