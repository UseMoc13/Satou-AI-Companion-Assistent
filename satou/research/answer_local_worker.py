"""v5.16 phase 2 — bounded, opt-in background *local evidence discovery*.

This worker NEVER performs fact checking, source entailment, HTTP, tool
calling, LLM inference, or SQLite writes. It lists diagnostic availability
of already-stored source snippets for eligible v5.16 candidate sentences.

Results are metadata only; in-memory candidate strings are held solely
while a bounded job is queued/processing. A match is NEVER proof of truth.
"""
from __future__ import annotations

import hashlib
import re
import sqlite3
import threading
import time
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from satou.memory.knowledge import KnowledgeStore
from satou.research.answer_candidates import (
    CandidatePreview, extract_answer_candidates,
)
from satou.research.conversational_advisor import _ReadOnlyKnowledge

MAX_LOCAL_JOBS = 3
MAX_LOCAL_HITS = 3
JOB_TIMEOUT_SECONDS = 2.5
JOB_BATCH_TTL_SECONDS = 300
STATUSES = frozenset({
    "QUEUED", "RUNNING", "NO_LOCAL_EVIDENCE",
    "POTENTIAL_LOCAL_MATCH_UNVERIFIED",
    "STALE_LOCAL_MATCH_UNVERIFIED",
    "SCOPE_MISMATCH_NEEDS_REVIEW",
    "UNAVAILABLE", "ERROR", "CANCELLED",
})
_TERMINAL = STATUSES - {"QUEUED", "RUNNING"}
_WORD = re.compile(r"[\w]+", re.UNICODE)
_YEAR = re.compile(r"\b(?:18|19|20)\d{2}\b", re.ASCII)
# Candidate prefix before a factual verb is merely a heuristic subject key.
# It is NOT a knowledge claim match or proof of entity identity.
_VERB = re.compile(
    r"\b(?:dirilis|rilis|diluncurkan|diperkenalkan|didirikan|"
    r"dibuat|dikembangkan|diumumkan|diresmikan|diterbitkan|"
    r"lahir|meninggal|terjadi|memiliki|berjumlah|berlokasi|"
    r"terletak|merupakan|adalah|released|launched|founded|"
    r"published|announced|introduced|built|developed|"
    r"occurred|located|was|is|are|has|have)\b",
    re.I | re.ASCII,
)
_STOP = frozenset({
    "pertama", "kali", "sejak", "pada", "tahun", "bulan", "di",
    "sebagai", "sebuah", "untuk", "bernama", "oleh", "dengan",
    "first", "initially", "originally", "the", "an", "a", "in", "of",
    "telah", "sudah", "secara", "resmi", "awalnya", "currently",
})


# Every distinctive scope marker in a candidate must appear in the
# SAME Knowledge item, not split across several unrelated sources.
_PLATFORM = re.compile(
    r"\b(?:windows|macos|linux|android|ios|playstation|xbox|switch)\b",
    re.IGNORECASE | re.ASCII,
)
_MONTH = re.compile(
    r"\b(\d{1,2})\s+"
    r"(januari|january|februari|february|maret|march|"
    r"april|mei|may|juni|june|juli|july|agustus|august|"
    r"september|oktober|october|november|desember|december)"
    r"\s+((?:18|19|20)\d{2})\b",
    re.IGNORECASE | re.ASCII,
)
_MONTH_ALIAS = {
    "januari": "jan", "january": "jan", "februari": "feb", "february": "feb",
    "maret": "mar", "march": "mar", "april": "apr",
    "mei": "may", "may": "may", "juni": "jun", "june": "jun",
    "juli": "jul", "july": "jul", "agustus": "aug", "august": "aug",
    "september": "sep", "oktober": "oct", "october": "oct",
    "november": "nov", "desember": "dec", "december": "dec",
}
_RELEASE = re.compile(
    r"\b(?:dirilis|diluncurkan|rilis|released|launched)\b",
    re.IGNORECASE | re.ASCII,
)
_DEVELOP = re.compile(
    r"\b(?:dikembangkan|dibuat|didirikan|developed|created|founded)\b",
    re.IGNORECASE | re.ASCII,
)
_BY_ORG = re.compile(
    r"\b(?:oleh|by)\s+((?:studio|team)\s+"
    r"[a-z0-9_-]+(?:\s+[a-z0-9_-]+){0,2})\b",
    re.IGNORECASE | re.ASCII,
)


def _date_anchors(value: str) -> set[tuple[str, str, str]]:
    return {(day.zfill(2), _MONTH_ALIAS.get(month.casefold(), month.casefold()), year)
            for day, month, year in _MONTH.findall(value)}


def _matches_scope(candidate: str, source: str) -> bool:
    """Conservative co-occurrence check; NOT a semantic entailment score."""
    # Even a lone development YEAR must appear in the SAME excerpt.
    # A year only in the title/another Knowledge row cannot satisfy it.
    if not set(_YEAR.findall(candidate)).issubset(
        set(_YEAR.findall(source))
    ):
        return False
    need_platform = {x.casefold() for x in _PLATFORM.findall(candidate)}
    got_platform = {x.casefold() for x in _PLATFORM.findall(source)}
    if not need_platform.issubset(got_platform):
        return False
    dates = _date_anchors(candidate)
    if dates and not dates.issubset(_date_anchors(source)):
        return False
    if _RELEASE.search(candidate) and not _RELEASE.search(source):
        return False
    if _DEVELOP.search(candidate) and not _DEVELOP.search(source):
        return False
    organisations = [re.sub(r"\s+", " ", x).casefold()
                     for x in _BY_ORG.findall(candidate)]
    source_words = re.sub(r"\s+", " ", source).casefold()
    if any(org not in source_words for org in organisations):
        return False
    return True


@dataclass(frozen=True)
class LocalCheck:
    index: int
    status: str
    evidence_items: int = 0
    fresh_items: int = 0
    # Do NOT include raw claim/excerpt/URL/title/source IDs in results.


@dataclass(frozen=True)
class LocalCheckSnapshot:
    rows: tuple[LocalCheck, ...]
    active: bool


def _subject_words(candidate: str) -> tuple[str, ...]:
    match = _VERB.search(candidate)
    prefix = candidate[:match.start()] if match else ""
    words = [
        word.casefold() for word in _WORD.findall(prefix)
        if len(word) >= 3 and word.casefold() not in _STOP
    ]
    return tuple(dict.fromkeys(words[:3]))


class _DeadlineKnowledge(_ReadOnlyKnowledge):
    """Existing KnowledgeStore.search via a read-only, interruptible adapter."""

    def __init__(self, directory: Path, deadline: float,
                 cancelled: threading.Event,
                 clock: Callable[[], float]):
        super().__init__(directory)  # no schema creation
        self._deadline = deadline
        self._cancelled = cancelled
        self._clock = clock

    @contextmanager
    def _connect(self):
        # Use parent to preserve mode=ro, path/symlink validation and close.
        with super()._connect() as db:
            # A locked SQLite database should not stall the one worker
            # for the parent's default 3-second busy timeout.
            db.execute("PRAGMA busy_timeout=250")
            db.set_progress_handler(
                lambda: int(self._cancelled.is_set()
                            or self._clock() >= self._deadline),
                500,
            )
            yield db


def check_local_candidate(
    candidate: str, data_dir: Path, cancelled: threading.Event,
    *, clock: Callable[[], float] = time.monotonic,
    max_seconds: float = JOB_TIMEOUT_SECONDS,
) -> LocalCheck:
    """Pure local diagnostic for a *single* candidate (index filled by caller).

    Returns only counts/status, never a verdict of truth or source independence.
    """
    if (type(candidate) is not str or type(max_seconds) not in (float, int)
            or not 0 < max_seconds <= JOB_TIMEOUT_SECONDS):
        return LocalCheck(0, "UNAVAILABLE")
    # Recheck the privacy/uncertainty gate independently of the caller.
    preview = extract_answer_candidates(
        candidate, allow_atomic_developer_identity=True
    )
    if preview is None or preview.candidates != (candidate,):
        return LocalCheck(0, "UNAVAILABLE")
    if cancelled.is_set():
        return LocalCheck(0, "CANCELLED")
    words = _subject_words(candidate)
    if not words:
        return LocalCheck(0, "UNAVAILABLE")

    try:
        store = _DeadlineKnowledge(
            Path(data_dir), clock() + max_seconds, cancelled, clock
        )
        # Only read existing SQLite FTS; no query logging or embedding model.
        # Limit candidates and rerank with existing KnowledgeStore.search.
        hits = KnowledgeStore.search(
            store, candidate, limit=MAX_LOCAL_HITS, include_stale=True
        )
        if cancelled.is_set():
            return LocalCheck(0, "CANCELLED")
        # Do not count unrelated lexical FTS hits as relevant evidence.
        matched = []
        for hit in hits:
            searchable = " ".join(
                _WORD.findall(hit.title.casefold() + " " + hit.excerpt.casefold())
            )
            token_set = set(searchable.split())
            if all(word in token_set for word in words):
                matched.append(hit)
        if not matched:
            return LocalCheck(0, "NO_LOCAL_EVIDENCE")
        anchor_years = set(_YEAR.findall(candidate))
        with_year = (
            [hit for hit in matched
             if anchor_years.issubset(set(_YEAR.findall(
                 hit.excerpt
             )))]
            if anchor_years else matched
        )
        if not with_year:
            # Different years can refer to editions/events; this is NOT
            # a validated factual contradiction.
            return LocalCheck(0, "SCOPE_MISMATCH_NEEDS_REVIEW",
                              evidence_items=len(matched),
                              fresh_items=0)
        # A source saying "Hollow Knight released in 2017" must NOT be
        # treated as coverage for the more detailed "Windows on
        # 24 February 2017" without platform and exact-date anchors.
        # One item must cover ALL these lexical scope markers.
        scoped = [hit for hit in with_year
                  if _matches_scope(
                      candidate, hit.excerpt
                  )]
        if not scoped:
            return LocalCheck(0, "SCOPE_MISMATCH_NEEDS_REVIEW",
                              evidence_items=len(matched), fresh_items=0)
        now = int(time.time())
        fresh = sum(hit.fresh_until > now for hit in scoped)
        status = ("POTENTIAL_LOCAL_MATCH_UNVERIFIED"
                  if fresh else "STALE_LOCAL_MATCH_UNVERIFIED")
        # Two URLs pointing to a single KnowledgeHit count as ONE item.
        return LocalCheck(0, status, len(scoped), fresh)
    except (sqlite3.Error, OSError, ValueError, TypeError):
        return LocalCheck(0, "UNAVAILABLE")
    except Exception:
        # Unexpected worker failure must not leak raw SQLite exceptions.
        return LocalCheck(0, "ERROR")


class LocalVerificationWorker:
    """Single daemon thread with a bounded generation-scoped queue.

    Maximum three candidate statements per completed answer. A new answer,
    manual cancellation or shutdown invalidates old work atomically; a
    running read-only query is interrupted via SQLite progress handler.
    No task/result can survive restart or appear in another Assistant.
    """

    def __init__(self, data_dir: Path,
                 checker: Callable[..., LocalCheck] = check_local_candidate):
        self._directory = Path(data_dir)
        self._checker = checker
        self._condition = threading.Condition()
        self._generation = 0
        self._cancel_event = threading.Event()
        self._pending: deque[tuple[int, str, int]] = deque()
        self._rows: dict[int, LocalCheck] = {}
        self._signature: tuple[bytes, ...] | None = None
        self._batch_created_at: float | None = None
        self._thread: threading.Thread | None = None
        self._stopped = False

    def begin(self, preview: CandidatePreview | None) -> int:
        """Schedule at most 3 validated public candidates (never web)."""
        if (preview is None or preview.origin not in
                {"chat", "fast", "cloud", "web"}):
            self.cancel()
            return 0
        # Reject an injected preview rather than trusting its dataclass.
        accepted = []
        seen: set[str] = set()
        for candidate in preview.candidates[:MAX_LOCAL_JOBS]:
            if type(candidate) is not str:
                self.cancel()
                return 0
            result = extract_answer_candidates(
                candidate, allow_atomic_developer_identity=True
            )
            if result is None or result.candidates != (candidate,):
                self.cancel()
                return 0
            if candidate.casefold() not in seen:
                seen.add(candidate.casefold())
                accepted.append(candidate)
        signature = tuple(
            hashlib.sha256(value.encode("utf-8")).digest()
            for value in accepted
        )
        # Repeating the manual command for the same active answer should
        # not start duplicate work or consume additional CPU/SQLite reads.
        with self._condition:
            if signature and signature == self._signature and self._rows:
                return len(self._rows)
        self.cancel()
        if not accepted:
            return 0
        with self._condition:
            if self._stopped:
                return 0
            generation = self._generation
            self._signature = signature
            self._batch_created_at = time.monotonic()
            self._rows = {
                i: LocalCheck(i, "QUEUED")
                for i in range(1, len(accepted) + 1)
            }
            self._pending.extend(
                (i, candidate, generation)
                for i, candidate in enumerate(accepted, 1)
            )
            if self._thread is None:
                self._thread = threading.Thread(
                    target=self._run, name="satou-local-verifier",
                    daemon=True,
                )
                self._thread.start()
            self._condition.notify_all()
        return len(accepted)

    def _run(self) -> None:
        while True:
            with self._condition:
                while not self._pending and not self._stopped:
                    self._condition.wait()
                if self._stopped:
                    return
                index, candidate, generation = self._pending.popleft()
                if generation != self._generation:
                    continue
                event = self._cancel_event
                self._rows[index] = LocalCheck(index, "RUNNING")
            try:
                value = self._checker(candidate, self._directory, event)
                status = value.status if value.status in _TERMINAL else "ERROR"
                checked = LocalCheck(
                    index, status,
                    min(MAX_LOCAL_HITS, max(0, value.evidence_items)),
                    min(MAX_LOCAL_HITS, max(0, value.fresh_items)),
                )
            except Exception:
                checked = LocalCheck(index, "ERROR")
            with self._condition:
                if (self._stopped or generation != self._generation
                        or event.is_set()):
                    # Do not retain cancelled candidate in worker locals.
                    candidate = ""
                    continue
                self._rows[index] = checked
                self._condition.notify_all()
            # Do not keep raw candidate text in an idle worker stack.
            candidate = ""

    def snapshot(self) -> LocalCheckSnapshot:
        with self._condition:
            if (self._batch_created_at is not None and
                    time.monotonic() - self._batch_created_at >
                    JOB_BATCH_TTL_SECONDS):
                # Drop stale batch metadata and interrupt any remaining IO.
                self._cancel_event.set()
                self._generation += 1
                self._cancel_event = threading.Event()
                self._pending.clear()
                self._rows.clear()
                self._signature = None
                self._batch_created_at = None
                self._condition.notify_all()
            rows = tuple(self._rows[k] for k in sorted(self._rows))
            return LocalCheckSnapshot(
                rows, any(row.status not in _TERMINAL for row in rows)
            )

    def cancel(self) -> None:
        with self._condition:
            self._cancel_event.set()
            self._generation += 1
            self._cancel_event = threading.Event()
            self._pending.clear()
            self._signature = None
            self._batch_created_at = None
            self._rows = {
                index: LocalCheck(index, "CANCELLED")
                if row.status not in _TERMINAL else row
                for index, row in self._rows.items()
            }
            self._condition.notify_all()

    def discard(self) -> None:
        """Forget all previous answer metadata, not only active jobs.

        Used by /reset, preview clear, and new-answer handoff. In contrast,
        cancel() retains safe CANCELLED status for manual inspection.
        """
        with self._condition:
            self._cancel_event.set()
            self._generation += 1
            self._cancel_event = threading.Event()
            self._pending.clear()
            self._rows.clear()
            self._signature = None
            self._batch_created_at = None
            self._condition.notify_all()

    def shutdown(self) -> None:
        """Stop worker and briefly join to release SQLite handles on Windows."""
        self.discard()
        with self._condition:
            self._stopped = True
            self._pending.clear()
            thread = self._thread
            self._condition.notify_all()
        # Not an unlimited wait: a broken backend must not hang CLI exit.
        # Closing SQLite first avoids WinError 32 during temporary DB cleanup.
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=JOB_TIMEOUT_SECONDS + 0.5)

    def wait_idle(self, timeout: float = 3.0) -> bool:
        """Test/UI convenience; no background sleep, only condition wait."""
        end = time.monotonic() + min(5.0, max(0, timeout))
        with self._condition:
            while any(r.status not in _TERMINAL for r in self._rows.values()):
                remaining = end - time.monotonic()
                if remaining <= 0:
                    return False
                self._condition.wait(remaining)
            return True


def format_local_status(snapshot: LocalCheckSnapshot | None) -> tuple[str, ...]:
    if snapshot is None or not snapshot.rows:
        return ("[Satou] Belum ada pemeriksaan lokal untuk jawaban aktif.",)
    lines = [
        "[Satou] Pemeriksaan evidence lokal (diagnostik, BUKAN fact check).",
        "  Sumber berasal dari SQLite tersimpan; tidak ada HTTP, "
        "LLM, penyimpanan klaim atau perubahan database.",
    ]
    for row in snapshot.rows:
        lines.append(
            f"  Kandidat {row.index}: {row.status}; "
            f"item evidence cocok/terindikasi: {row.evidence_items}; "
            f"masih segar: {row.fresh_items}."
        )
    lines.append(
        "  Kemiripan token/tahun bukan bukti kebenaran, pertentangan "
        "faktual, atau independensi sumber. Verifikasi manusia "
        "dan audit evidence tetap diperlukan."
    )
    return tuple(lines)
