"""H39-B3.14: bounded, stateless social conversation planner.

Derives a *turn purpose* from the current user prompt and an immediately
preceding safe assistant reply. Never makes tool decisions, rewrites generated
text, saves memory, or assumes model text to be factual evidence.
"""
from __future__ import annotations

from dataclasses import dataclass

from satou.core.personality_runtime import (
    _SIMPLE_GREETING, _BORE_STATEMENT, _GAME_RECOMMENDATION_QUESTION,
    _CHOICE_FOLLOWUP, _safe_recent_game_clarification,
    _UNSAFE_ASSISTANT_REFERENCE, _NAMED_GAME_TITLE,
)


@dataclass(frozen=True)
class SocialTurnPlan:
    purpose: str
    last_choice: str = "unknown"  # unknown, clarification, named_choice
    question_budget: int = 0

    def guidance(self) -> str:
        if self.purpose == "greet":
            return (
                "\nGILIRAN INI HANYA SALAM: Balas sapaan santai tanpa "
                "membawa topik sebelumnya atau wajib bertanya."
            )
        if self.purpose == "acknowledge_boredom":
            return (
                "\nGILIRAN INI PENGGUNA BOSAN: Reaksi seperti teman; "
                "cukup komentar ringan, tanpa wawancara atau menu aktivitas."
            )
        if self.purpose == "explore_game":
            return (
                "\nGILIRAN INI MINTA REKOMENDASI GAME: Ambil satu langkah "
                "saja: rekomendasikan satu game ATAU tanya satu preferensi. "
                "Jangan menggabungkan keduanya atau mengulang basa-basi "
                "tentang bosan. Tidak ada preferensi pengguna yang "
                "boleh diasumsikan."
            )
        if self.purpose == "explain_game" and self.last_choice == "clarification":
            return (
                "\nGILIRAN INI MEMINTA ALASAN — KONTEKS REFERENSI: "
                "Balasan sebelumnya hanya bertanya preferensi, belum "
                "memilih judul. Akui dengan natural bahwa belum memilih; "
                "jangan mengarang judul atau bertanya lagi."
            )
        if self.purpose == "explain_game" and self.last_choice == "named_choice":
            return (
                "\nGILIRAN INI MEMINTA ALASAN — KONTEKS REFERENSI: "
                "Jelaskan alasan game yang benar-benar disebut pada "
                "balasan terakhir, tanpa mengulang saran atau bertanya. "
                "Jangan mengarang preferensi pengguna."
            )
        if self.purpose == "explain_game":
            return (
                "\nGILIRAN INI MEMINTA ALASAN — KONTEKS REFERENSI: "
                "Referensi pilihan belum dapat dipastikan. Jangan "
                "mengarang pilihan sebelumnya; boleh meminta penegasan "
                "singkat bila perlu."
            )
        return ""


def _recent_safe_assistant_reply(history: list[dict]) -> str:
    if not isinstance(history, list) or len(history) < 2:
        return ""
    # Require the actual last two stored turns to be user then assistant;
    # no topic search, distant turns, or other character contexts.
    earlier, last = history[-2:]
    if not (
        isinstance(earlier, dict) and earlier.get("role") == "user"
        and isinstance(last, dict) and last.get("role") == "assistant"
        and isinstance(last.get("content"), str)
    ):
        return ""
    reply = last["content"].strip()
    if (
        not reply or len(reply) > 240 or "\n" in reply or "\r" in reply
        or "://" in reply or "www." in reply.lower()
        or _UNSAFE_ASSISTANT_REFERENCE.search(reply)
    ):
        return ""
    return reply


def plan_social_turn(history: list[dict], prompt: str) -> SocialTurnPlan:
    """Construct exactly one turn purpose, without copying raw private text."""
    if not isinstance(prompt, str):
        return SocialTurnPlan("none")
    if _SIMPLE_GREETING.fullmatch(prompt):
        return SocialTurnPlan("greet")
    if _BORE_STATEMENT.fullmatch(prompt):
        return SocialTurnPlan("acknowledge_boredom")
    if _GAME_RECOMMENDATION_QUESTION.fullmatch(prompt):
        return SocialTurnPlan("explore_game", question_budget=1)
    if _CHOICE_FOLLOWUP.fullmatch(prompt):
        reply = _recent_safe_assistant_reply(history)
        if reply:
            if _safe_recent_game_clarification(reply):
                return SocialTurnPlan("explain_game", "clarification")
            if _NAMED_GAME_TITLE.search(reply):
                return SocialTurnPlan("explain_game", "named_choice")
        return SocialTurnPlan("explain_game", "unknown", question_budget=1)
    return SocialTurnPlan("none")
