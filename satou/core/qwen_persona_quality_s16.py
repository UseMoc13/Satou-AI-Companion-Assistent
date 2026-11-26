"""S16-A9: local-only, non-persistent Satou response quality *signals*.

These are heuristic review hints, not fact checking or permission decisions.
Only aggregate counts are retained in memory; no user/reply text is logged,
saved, transmitted, or modified by this module.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import re

_MODEL = re.compile(r"(?i)\b(?:qwen(?:3(?:\.5)?)?|alibaba(?:\s+cloud)?|ollama)\b")
_QUESTION = re.compile(r"[?？]\s*$")
_TECH = re.compile(
    r"(?i)\b(?:model|llm|qwen|ollama|alibaba|provider|mesin\s+ai|"
    r"model\s+apa|teknologi\s+(?:apa|ai)|model\s+bahasa)\b"
)
_REPEAT = re.compile(r"(?i)\b(.{4,50}?)\s*[.!?]\s*\1\s*[.!?]")
_CAPABILITY = re.compile(
    r"(?i)(?:aku|saya)\s+(?:sudah|telah|baru\s+saja)\s+"
    r"(?:membuka|menghapus|membaca|mengubah|memindahkan|mengirim|menjalankan)\b"
)
_CATEGORIES = ("unprompted_model_mention", "unsolicited_followup",
               "repeated_phrase", "unsupported_action_claim")


def review_turn(user_text: str, answer: str) -> tuple[str, ...]:
    """Stateless hints; never decide whether a model reply is 'correct'.

    We flag questions in an assistant answer only when the user did not ask
    for interactive follow-up. This is imperfect, so the result is advisory.
    """
    if type(user_text) is not str or type(answer) is not str:
        raise TypeError("Strings required")
    flags = []
    if _MODEL.search(answer) and not _TECH.search(user_text):
        flags.append("unprompted_model_mention")
    wants_dialogue = bool(re.search(
        r"(?i)\b(?:tanya(?:kan)?|bertanya|ngobrol|diskusi|kuis|tebak|latihan\s+wawancara)\b",
        user_text,
    ))
    if _QUESTION.search(answer.rstrip()) and not wants_dialogue:
        flags.append("unsolicited_followup")
    if _REPEAT.search(answer):
        flags.append("repeated_phrase")
    if _CAPABILITY.search(answer):
        flags.append("unsupported_action_claim")
    return tuple(flags)


@dataclass
class QualityTally:
    reviewed: int = 0
    counts: dict[str, int] = field(
        default_factory=lambda: {category: 0 for category in _CATEGORIES}
    )

    def add(self, flags: tuple[str, ...]) -> None:
        if not isinstance(flags, tuple) or any(flag not in _CATEGORIES for flag in flags):
            raise ValueError("Invalid quality flags")
        self.reviewed = min(self.reviewed + 1, 10_000)
        for category in set(flags):
            self.counts[category] = min(self.counts[category] + 1, 10_000)

    def reset(self) -> None:
        self.reviewed = 0
        self.counts = {category: 0 for category in _CATEGORIES}


def report(tally: QualityTally) -> tuple[str, ...]:
    if not isinstance(tally, QualityTally):
        raise TypeError("QualityTally required")
    return (
        f"[S16-A9] Qwen persona QA: {tally.reviewed} respons dianalisis (RAM saja).",
        "[S16-A9] Sebutan model tanpa diminta: "
        f"{tally.counts['unprompted_model_mention']} | pertanyaan penutup: "
        f"{tally.counts['unsolicited_followup']}.",
        "[S16-A9] Pengulangan frasa: "
        f"{tally.counts['repeated_phrase']} | klaim tindakan perangkat: "
        f"{tally.counts['unsupported_action_claim']}.",
        "[S16-A9] Indikator heuristik, bukan verifikasi fakta; isi chat tidak disimpan di audit.",
    )
