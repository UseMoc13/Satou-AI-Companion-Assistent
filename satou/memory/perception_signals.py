"""D2D2A: private, narrow perception signals from explicit user statements.

A perception is a *hypothesis*, never an approved fact, diagnosis, emotion
classification or instruction to the dialogue model. The only supported
signals have finite code names and static labels. No user text is stored.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from satou.memory.topic_engagement import is_safe_activity_utterance

# Avoid treating negation, hearsay, a speculative example, or a question
# as a current autobiographical assertion. False negatives are deliberate.
_UNCERTAIN = re.compile(
    r"\b(?:mungkin|kayaknya|sepertinya|misalnya|contohnya|andaikan|"
    r"jika|kalau|katanya|dulu|kemarin|sebelumnya|pernah|"
    r"bukan|tidak|nggak|enggak|gak|ga|tak|belum)\b", re.I
)
_SELF = re.compile(r"\b(?:aku|saya|gue|gw)\b", re.I)
_PROJECT = re.compile(r"\b(?:proyek|projek|project)(?:ku|nya)?\b", re.I)
_COURSE = re.compile(r"\b(?:kuliah|perkuliahan|kampus|tugas\s+kuliah)\b", re.I)
_DOING = re.compile(
    r"\b(?:sedang|lagi|masih|ngerjain|mengerjakan|membuat|"
    r"mengembangkan|bikin|menyelesaikan|lanjut|kerjain)\b", re.I
)
_BUSY = re.compile(r"\b(?:sibuk|banyak\s+kerjaan|padat\s+(?:banget|jadwal))\b", re.I)
_ACADEMIC_RELATION = re.compile(
    r"\b(?:proyek|projek|project)(?:ku|nya)?\b[^.!?]{0,60}"
    r"\b(?:untuk|tugas|dari|mata\s+kuliah)\b[^.!?]{0,24}"
    r"\b(?:kuliah|kampus|universitas)\b", re.I
)
_COURSEWORK = re.compile(
    r"\b(?:tugas\s+kuliah|tugas\s+kampus|skripsi)\b", re.I
)
# A correction only acts on a current user statement and may lower/remove
# active perceptions. It cannot change confirmed Memory Library facts.
_NO_LONGER_BUSY = re.compile(
    r"\b(?:sudah|udah|sekarang|kini)\s+(?:nggak|gak|ga|tidak|tak)\s+"
    r"sibuk(?:\s+lagi)?\b|"
    r"\b(?:sekarang|sudah|udah)\s+(?:lebih\s+)?santai\b|"
    r"\b(?:nggak|gak|tidak|tak)\s+sibuk\s+lagi\b", re.I,
)
_PROJECT_DONE = re.compile(
    r"\b(?:proyek|projek|project)(?:ku|nya)?\s+"
    r"(?:sudah|udah|telah)\s+(?:selesai|kelar|beres)\b|"
    r"\b(?:aku|saya)\s+(?:sudah|udah)\s+"
    r"(?:menyelesaikan|selesai(?:\s+(?:mengerjakan|ngerjain))?)\s+"
    r"(?:proyek|projek|project)(?:ku|nya)?\b", re.I
)

LABELS = {
    "busy_recently": ("Aktivitas", "Mungkin sedang cukup sibuk"),
    "project_in_progress": ("Proyek", "Mungkin sedang mengerjakan proyek"),
    "academic_project": ("Perkuliahan", "Mungkin mengerjakan proyek terkait kuliah"),
    "coursework_in_progress": ("Perkuliahan", "Mungkin mengerjakan tugas kuliah"),
    "busy_with_project": ("Proyek", "Mungkin sedang sibuk mengerjakan proyek"),
}
EVIDENCE = {
    "busy_recently": "pengguna_menyebut_sibuk",
    "project_in_progress": "pengguna_menyebut_mengerjakan_proyek",
    "academic_project": "pengguna_menghubungkan_proyek_kuliah",
    "coursework_in_progress": "pengguna_menyebut_mengerjakan_tugas_kuliah",
    "busy_with_project": "pengguna_menyebut_sibuk_dan_proyek_dalam_pesan_sama",
}
# All entries are predefined; no text from the prompt enters a DB field.
SUPPORTED_KEYS = frozenset(LABELS)


@dataclass(frozen=True)
class PerceptionSignals:
    observations: tuple[str, ...] = ()
    corrections: tuple[str, ...] = ()


def detect_perception_signals(text: str) -> PerceptionSignals:
    """Narrow deterministic candidate extraction, NOT free-form LLM inference."""
    if not is_safe_activity_utterance(text):
        return PerceptionSignals()
    phrase = " ".join(text.split())
    if len(phrase) > 400:
        return PerceptionSignals()
    # Quotations, questions, hypotheticals and hearsay are not direct
    # corrections either. Recognize direct negative forms separately.
    if ("?" in phrase or any(c in phrase for c in ('"', "'", ";", "\n", "\r"))
            or re.search(r"\b(?:mungkin|kayaknya|sepertinya|misalnya|"
                         r"contohnya|andaikan|jika|kalau|katanya)\b", phrase, re.I)):
        return PerceptionSignals()
    if _NO_LONGER_BUSY.search(phrase) and (
            _SELF.search(phrase) or re.search(r"^(?:sekarang|sudah|udah)\b", phrase, re.I)):
        return PerceptionSignals(corrections=("busy_recently", "busy_with_project"))
    if _SELF.search(phrase) and _PROJECT_DONE.search(phrase):
        return PerceptionSignals(corrections=(
            "project_in_progress", "busy_with_project", "academic_project"))
    if not _SELF.search(phrase) or _UNCERTAIN.search(phrase):
        return PerceptionSignals()

    busy = bool(_BUSY.search(phrase))
    project = bool(_PROJECT.search(phrase) and _DOING.search(phrase))
    study = bool(_COURSE.search(phrase) and _DOING.search(phrase))
    results = []
    if busy:
        results.append("busy_recently")
    if project:
        results.append("project_in_progress")
    if project and _ACADEMIC_RELATION.search(phrase):
        results.append("academic_project")
    if study and _COURSEWORK.search(phrase):
        results.append("coursework_in_progress")
    if busy and project:
        results.append("busy_with_project")
    return PerceptionSignals(observations=tuple(results))
