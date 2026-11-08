"""v5.16 phase 1 — local manual preview of possible factual LLM statements.

Deterministic conservative first pass. The model answer is NOT evidence;
no semantic entailment, database writes, model calls, web calls, claim
promotion, research queue or background worker may occur in this module.

Stores ONLY approved candidate sentences in an expiring in-RAM buffer,
never complete answers or prompts. Invalid/private input fails closed.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Callable

MAX_ANSWER_CHARS = 8000
MAX_STATEMENTS = 60
MAX_CANDIDATES = 5
MIN_CANDIDATE_CHARS = 25
MAX_CANDIDATE_CHARS = 240
PREVIEW_TTL_SECONDS = 300

_PRIVATE = re.compile(
    r"(?:\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b|"
    r"\b(?:api[_ -]?key|access[_ -]?token|secret|password|passwd|"
    r"bearer|authorization)\s*(?:[:=]|\bis\b)\s*\S+|"
    r"\b[A-Za-z]:\\(?:Users|Documents|Desktop|AppData)\\|"
    r"\b(?:\d[ -]?){12,19}\b|"
    r"(?<!\w)(?:\+62|0)8\d{8,12}\b|"
    r"\b(?:nama|alamat|nomor|email|telepon|rekening)\s+"
    r"(?:saya|pengguna|user|kamu|anda)\b|"
    r"\b(?:my\s+(?:name|address|phone|password|account))\b|"
    r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_]{16,})\b|"
    r"\b(?:nomor\s+)?(?:rekening|ktp|nik|passport|paspor)\b)",
    re.IGNORECASE | re.ASCII,
)
_UNCERTAIN = re.compile(
    r"\b(?:menurut (?:saya|aku)|saya rasa|aku rasa|"
    r"mungkin|kemungkinan|sepertinya|tampaknya|diduga|"
    r"diperkirakan|prediksi|rumor|konon|belum (?:pasti|diketahui)|"
    r"could|might|maybe|probably|apparently|rumou?r|"
    r"estimat(?:e|ed)|predicted|not (?:confirmed|known))\b",
    re.IGNORECASE | re.ASCII,
)
_OPINION = re.compile(
    r"\b(?:terbaik|terburuk|terindah|favorit|menakjubkan|"
    r"sempurna|harus|sebaiknya|seharusnya|aku akan|"
    r"i (?:think|believe|will)|best|worst|should|must)\b",
    re.IGNORECASE | re.ASCII,
)
_DEICTIC = re.compile(
    r"^(?:ini|itu|tersebut|dia|mereka|hal ini|game ini|"
    r"produk tersebut|this|that|it|they|there)\b",
    re.IGNORECASE | re.ASCII,
)
_QUESTION_START = re.compile(
    r"^(?:apakah|kapan|siapa|berapa|bagaimana|mengapa|kenapa|"
    r"di mana|dimana|adakah|benarkah|"
    r"who|what|when|where|why|how|"
    r"is|are|was|were|do|does|did|can|could|would|should)\b",
    re.IGNORECASE | re.ASCII,
)

_FACT_VERB = re.compile(
    r"\b(?:dirilis|rilis|diluncurkan|diperkenalkan|didirikan|"
    r"dibuat|dikembangkan|diumumkan|diresmikan|dibangun|"
    r"diterbitkan|lahir|meninggal|terjadi|berlangsung|"
    r"memiliki|berjumlah|mencapai|tercatat|berlokasi|"
    r"terletak|merupakan|adalah|berasal|"
    r"released|launched|founded|published|announced|"
    r"introduced|built|developed|occurred|has|have|"
    r"is|was|are|located)\b",
    re.IGNORECASE | re.ASCII,
)
_DATE_OR_VALUE = re.compile(
    r"\b(?:18|19|20)\d{2}\b|"
    r"\b\d{1,3}(?:[.,]\d{1,3})*\s*"
    r"(?:persen|%|juta|miliar|triliun|ribu|million|billion|"
    r"km|meter|m|kg|gb|mb|orang|tahun|bulan|hari|unit|"
    r"pulau|negara|bahasa|pengguna)\b",
    re.IGNORECASE | re.ASCII,
)
_LOCATION_VERB = re.compile(
    r"\b(?:terletak|berlokasi|berada di|located in|based in)\b",
    re.IGNORECASE | re.ASCII,
)
_HAS_ENTITY = re.compile(r"[A-Z][a-zA-Z]{2,}")
_CITATION = re.compile(r"(?:\s*\[[0-9]{1,2}\])+\s*$")
_MARKDOWN_PREFIX = re.compile(r"^\s*(?:[-*]\s+|[0-9]{1,2}[.)]\s+)")
_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'“])")
_UNSAFE_MARKUP = re.compile(
    r"(?:https?://|www\.|<[^>]+>|!\[|\]\(|"
    r"\b(?:ignore previous|abaikan instruksi|system prompt)\b)",
    re.IGNORECASE | re.ASCII,
)


@dataclass(frozen=True)
class CandidatePreview:
    origin: str
    candidates: tuple[str, ...]
    omitted: int
    checked_statements: int
    # v5.16 phase 2.1: optional metadata counts only, no raw withheld text.
    grounding_mode: bool = False
    held: int = 0
    resolved: int = 0
    decomposed: int = 0
    # v5.16 phase 2.2: facet counts only, original compound text not stored.
    atomic_guard_mode: bool = False
    atomic_splits: int = 0
    atomic_withheld: int = 0


def extract_answer_candidates(
    answer: str, origin: str = "chat",
    *, allow_atomic_developer_identity: bool = False,
) -> CandidatePreview | None:
    """Heuristic preview from a complete LLM answer. False negatives are OK.

    None means refused (oversize/sensitive/malformed). Empty candidates
    means acceptable public answer, but no securely anchored statement.
    """
    if (type(answer) is not str or not answer.strip()
            or len(answer) > MAX_ANSWER_CHARS
            or type(origin) is not str
            or origin not in {"chat", "fast", "cloud", "web"}):
        return None
    # No terminal control/bidirectional spoofing is ever echoed in CLI.
    if (_PRIVATE.search(answer) or any(
            (ord(ch) < 32 and ch not in "\n\r\t")
            or ord(ch) in (0x7f, 0x202a, 0x202b, 0x202c, 0x202d,
                           0x202e, 0x2066, 0x2067, 0x2068, 0x2069)
            for ch in answer)):
        return None

    candidates: list[str] = []
    seen: set[str] = set()
    checked = 0
    omitted = 0
    inside_code = False
    for raw_line in answer.splitlines()[:150]:
        if raw_line.startswith(("    ", "\t")):
            continue
        line = raw_line.strip()
        if line.startswith((chr(96) * 3, "~~~")):
            inside_code = not inside_code
            continue
        if (inside_code or not line or line.startswith(("#", ">", "|"))
                or _UNSAFE_MARKUP.search(line)):
            continue
        line = _MARKDOWN_PREFIX.sub("", line)
        line = line.replace("**", "").replace("__", "")
        line = _CITATION.sub("", line).strip()
        for statement in _SPLIT.split(line):
            if checked >= MAX_STATEMENTS:
                break
            checked += 1
            raw_candidate = statement.strip(" \t\"“”'")
            # A question is not a factual assertion, even if it
            # contains a release year and an apparent factual verb.
            if (raw_candidate.rstrip().endswith("?")
                    or _QUESTION_START.match(raw_candidate)):
                continue
            candidate = raw_candidate.rstrip(".!? \t")
            candidate = " ".join(candidate.split())
            if not MIN_CANDIDATE_CHARS <= len(candidate) <= MAX_CANDIDATE_CHARS:
                continue
            if (candidate.endswith(":") or "?" in candidate
                    or _UNSAFE_MARKUP.search(candidate)
                    or _UNCERTAIN.search(candidate)
                    or _OPINION.search(candidate)
                    or _DEICTIC.match(candidate)):
                continue
            if not _FACT_VERB.search(candidate):
                continue
            anchored = bool(
                _DATE_OR_VALUE.search(candidate)
                or (_LOCATION_VERB.search(candidate)
                    and _HAS_ENTITY.search(candidate))
            )
            if not anchored and allow_atomic_developer_identity:
                # Only a strict "Title dikembangkan oleh Team/Studio X"
                # identity may omit a date. No general subject guessing.
                from satou.research.atomic_claim_quality import (
                    is_atomic_developer_identity,
                )
                anchored = is_atomic_developer_identity(candidate)
            if not anchored:
                continue
            fingerprint = candidate.casefold()
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            if len(candidates) < MAX_CANDIDATES:
                candidates.append(candidate)
            else:
                omitted += 1
        if checked >= MAX_STATEMENTS:
            break
    return CandidatePreview(origin, tuple(candidates), omitted, checked)


class AnswerCandidateSession:
    """Only candidate sentences and timestamp of last full LLM answer."""

    def __init__(self, clock: Callable[[], float] | None = None,
                 ttl_seconds: int = PREVIEW_TTL_SECONDS):
        if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= 3600:
            raise ValueError("Invalid answer candidate TTL")
        self._clock = clock if clock is not None else time.monotonic
        self._ttl = ttl_seconds
        self._preview: CandidatePreview | None = None
        self._created: float | None = None

    def clear(self) -> None:
        self._preview = None
        self._created = None

    def capture(self, answer: str, origin: str,
                *, grounding_enabled: bool = False,
                atomic_guard_enabled: bool = False) -> None:
        self.clear()
        if grounding_enabled:
            # Lazy import: grounding imports this module's candidate schema.
            from satou.research.claim_grounding import ground_answer_candidates
            preview = ground_answer_candidates(answer, origin)
            if atomic_guard_enabled:
                from satou.research.atomic_claim_quality import (
                    atomic_guard_preview,
                )
                preview = atomic_guard_preview(preview)
        else:
            preview = extract_answer_candidates(answer, origin)
        if preview is not None:
            self._preview = preview
            self._created = self._clock()

    def get(self) -> CandidatePreview | None:
        if self._preview is None or self._created is None:
            return None
        now = self._clock()
        if now < self._created or now - self._created > self._ttl:
            self.clear()
            return None
        return self._preview


def format_candidate_preview(preview: CandidatePreview | None,
                             limit: int = MAX_CANDIDATES) -> tuple[str, ...]:
    if type(limit) is not int or not 1 <= limit <= MAX_CANDIDATES:
        raise ValueError("Limit preview harus 1-5")
    if preview is None:
        return (
            "[Satou] Tidak ada preview kandidat jawaban yang aman dan aktif. "
            "Pastikan fitur diaktifkan, jawaban LLM selesai, dan konten tidak privat.",
        )
    lines = [
        "[Satou] Kandidat klaim dari jawaban LLM terakhir "
        f"({preview.origin}; preview lokal saja).",
    ]
    if preview.grounding_mode:
        lines.append(
            "  Grounding konservatif: "
            f"{preview.decomposed} kalimat dipisah, "
            f"{preview.resolved} referen/subject disalin dari jawaban model "
            f"yang sama, {preview.held} klausa ditahan/tidak memenuhi syarat."
        )
        lines.append(
            "  Subjek dari jawaban model BELUM diverifikasi. "
            "Klausa tertahan tidak boleh otomatis dikirim ke worker."
        )
    if preview.atomic_guard_mode:
        lines.append(
            "  Atomic Quality Guard: "
            f"{preview.atomic_splits} klaim komposit diuraikan; "
            f"{preview.atomic_withheld} klausa/atribut ditahan."
        )
        lines.append(
            "  Identitas pengembang dan tahun ditinjau TERPISAH. "
            "Genre/kategori yang tidak cukup berjangkar tidak "
            "otomatis dianggap terverifikasi."
        )
    if not preview.candidates:
        lines.append(
            "  Tidak ditemukan kalimat faktual berjangkar tanggal/angka/lokasi. "
            "Ini bukan berarti jawaban benar, salah, atau bebas klaim."
        )
    for i, candidate in enumerate(preview.candidates[:limit], 1):
        lines.append(f"  {i}. [UNVERIFIED, belum memiliki evidence] {candidate}")
    undisplayed = max(0, len(preview.candidates) - limit) + preview.omitted
    if undisplayed:
        lines.append(
            f"  {undisplayed} kandidat lain tidak ditampilkan (batas preview)."
        )
    lines.extend((
        "  Deteksi heuristik dapat melewatkan klaim atau salah memilih kalimat.",
        "  Jawaban model bukan bukti sumber; tidak membuat knowledge claim, "
        "job, audit, pencarian web, atau penulisan file/SQLite.",
        "  Jangan memperlakukan label UNVERIFIED sebagai hasil fact-check.",
    ))
    return tuple(lines)
