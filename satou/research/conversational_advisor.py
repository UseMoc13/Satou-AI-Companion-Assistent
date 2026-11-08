"""Satou v5.15 phase 1 — conservative local conversational research advisor.

Strictly opt-in; only recognizes explicit numeric Claim IDs in supported
research-intent phrases. Never guesses a claim by topic, promotes a fact,
calls an LLM/web provider, executes a suggested command, persists turns,
or creates a missing knowledge DB/table. Public candidate/privacy guard
and all warnings come from the existing v5.14 assessment pipeline.
"""
from __future__ import annotations

import re
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from satou.research.audit_timeline import recommend_next_steps
from satou.research.unified_assessment import assess_claim

_MAX_UTTERANCE = 220
_CLAIM_ID_RE = re.compile(
    r"\b(?:klaim|claim)\s+(?:(?:nomor|id|no\.?)\s*)?#?\s*"
    r"([0-9]{1,9})(?![0-9]|[./-][0-9])\b",
    re.IGNORECASE | re.ASCII,
)
_START_RE = re.compile(
    r"^(?:(?:tolong|coba|bisa|bantu|satou|please|mohon|"
    r"aku|saya|ingin|boleh|dong)\s+)*"
    r"(?:cek|periksa|audit|evaluasi|tinjau|lihat|analisis|"
    r"nilai|apa|apakah|bagaimana|seberapa|butuh|perlukah|"
    r"ada|bukti|sumber|klaim|claim|review)\b",
    re.IGNORECASE,
)
_SIGNAL_RE = re.compile(
    r"\b(?:cek|periksa|audit|evaluasi|tinjau|analisis|"
    r"nilai|bukti|evidence|sumber|source|referensi|"
    r"riset|research|review|kualitas|kurang|kekurangan|"
    r"cukup|valid|verifikasi|terverifikasi|diverifikasi|"
    r"status|independen|independensi|dependensi|"
    r"terpercaya|dukungan|didukung|benar|salah|terbukti|" 
    r"langkah|lanjutan)\b",
    re.IGNORECASE,
)

_FLAG_TEXT = {
    "needs_more_evidence": "Bukti tertaut/review lokal masih terbatas.",
    "possible_source_dependency": "Ada indikasi hubungan antarsumber; bukan bukti penyalinan.",
    "human_review_required": "Ada peringatan yang perlu ditinjau manusia.",
    "audit_partial": "Sebagian evidence/URL berada di luar cakupan audit.",
    "independence_unconfirmed": "Independensi sumber belum bisa disimpulkan.",
}
_ADVICE_TEXT = {
    "review_uncertainties": "Periksa review yang stale, konflik label, atau scope.",
    "inspect_dependency": "Tinjau indikasi hubungan sumber secara manual.",
    "seek_distinct_evidence": "Periksa kemungkinan evidence primer lain secara manual.",
    "inspect_coverage": "Tinjau keterbatasan jendela audit dan timeline.",
    "avoid_independence_claim": "Jangan menyebut sumber independen tanpa bukti.",
}


@dataclass(frozen=True)
class AdvisorIntent:
    claim_id: int
    ambiguous: bool


def parse_research_advisor_intent(text: str) -> AdvisorIntent | None:
    """Only explicit Claim ID, clear leading research intent, bounded text.

    Missing IDs, ordinary conversation, explicit slash/! routes and
    oversized/unstructured utterances are deliberately left untouched.
    Two different Claim IDs never silently select one.
    """
    if type(text) is not str:
        return None
    phrase = " ".join(text.strip().split())
    if (not phrase or len(phrase) > _MAX_UTTERANCE
            or phrase.startswith(("/", "!"))
            or not _START_RE.match(phrase)
            or not _SIGNAL_RE.search(phrase)):
        return None
    ids = tuple(dict.fromkeys(
        int(found) for found in _CLAIM_ID_RE.findall(phrase)
    ))
    if not ids:
        return None
    if len(ids) > 1:
        return AdvisorIntent(0, True)
    return AdvisorIntent(ids[0], False)


class _ReadOnlyKnowledge:
    """Minimal KnowledgeStore-compatible connector: query-only SQLite.

    Unlike KnowledgeStore.__init__, this DOES NOT CREATE base tables,
    FTS indexes or triggers; paths are fixed under the configured data_dir.
    """

    def __init__(self, data_dir: Path):
        root = Path(data_dir)
        if root.is_symlink() or not root.is_dir():
            raise ValueError("Unsafe knowledge directory")
        self.path = root / "satou_knowledge.db"
        if self.path.is_symlink() or not self.path.is_file():
            raise ValueError("Knowledge database unavailable")

    @contextmanager
    def _connect(self):
        filename = self.path.resolve().as_uri() + "?mode=ro"
        db = sqlite3.connect(filename, uri=True, timeout=3)
        try:
            db.execute("PRAGMA query_only=ON")
            yield db
        finally:
            db.close()


def _advice_from_intent(settings, intent: AdvisorIntent) -> str:
    if intent.ambiguous:
        return (
            "Aku menemukan lebih dari satu Claim ID. Sebutkan satu ID "
            "saja untuk audit lokal. Aku tidak menebak klaim mana yang dimaksud."
        )
    cid = intent.claim_id
    if not 1 <= cid <= 999_999_999:
        return "ID klaim tidak valid. Gunakan satu ID numerik positif."
    if not (getattr(settings, "knowledge_enabled", False)
            and getattr(settings, "knowledge_claims_enabled", False)):
        return (
            "Audit lokal belum siap: aktifkan Knowledge Store dan Atomic "
            "Claims dulu. Tidak ada pencarian internet yang dilakukan."
        )
    directory = getattr(settings, "data_dir", None)
    if directory is None:
        return "Direktori Knowledge Store belum dikonfigurasi."
    try:
        store = _ReadOnlyKnowledge(Path(directory))
        audit = assess_claim(store, cid)
        total = audit.claim_evidence.linked_total
        checked = len(audit.claim_evidence.inspected)
        current = sum(
            bool(e.valid_verdicts) for e in audit.claim_evidence.inspected
        )
        lines = [
            f"Audit lokal klaim #{cid} (UNVERIFIED, bukan fact check).",
            f"Evidence tertaut: {total}; diperiksa: {checked}; "
            f"review lokal terkini: {current}; "
            f"URL untuk evidence diperiksa: {audit.linked_urls_total}.",
        ]
        for flag in audit.flags:
            detail = _FLAG_TEXT.get(flag)
            if detail:
                lines.append(detail)
        # A direct dependency candidate suppresses independence_unconfirmed
        # as a flag; this does NOT prove that sources are independent.
        # Two URLs for one item remain just one evidence record.
        if ("possible_source_dependency" in audit.flags
                and "independence_unconfirmed" not in audit.flags):
            lines.append(
                "Independensi sumber belum terverifikasi; kemiripan "
                "atau banyaknya URL bukan bukti independensi."
            )
        advice = recommend_next_steps(audit)
        for action in advice[:3]:
            explanation = _ADVICE_TEXT.get(action.code)
            if explanation:
                lines.append("Saran: " + explanation)
        lines.append(
            f"Detail: /research-assessment {cid} atau "
            f"/research-report {cid} 15. Perintah ini tidak dijalankan otomatis."
        )
        lines.append(
            "Aku tidak memakai web atau model, tidak membuat tugas riset, "
            "dan tidak mengubah database maupun status klaim."
        )
        return "\n".join(lines)
    except (sqlite3.Error, ValueError, TypeError, OSError):
        # Do not expose DB exceptions, raw claim content or source URLs.
        return (
            f"Klaim #{cid} belum dapat diaudit sebagai kandidat publik. "
            "Periksa ID, izin Knowledge/Claims dan data lokal. "
            "Tidak ada pencarian atau perubahan data."
        )


def research_advisor_reply(text: str, settings) -> str | None:
    """Return local-only advisory if enabled and an explicit ID was found.

    None means the ordinary chat/voice/web suggestion flows stay unchanged.
    Even when an ID was found, no claims are loaded unless opt-in is active.
    """
    if not getattr(settings, "research_advisor_enabled", False):
        return None
    intent = parse_research_advisor_intent(text)
    if intent is None:
        return None
    return _advice_from_intent(settings, intent)
