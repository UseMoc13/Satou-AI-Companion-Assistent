"""Offline, synthetic H39-B3.15 switch policy feasibility audit.

Each expected decision is a human-authored conservative intent label, not
a ground-truth statement about model ability on natural speech.
"""
from __future__ import annotations

from dataclasses import dataclass
from collections import Counter

from satou.core.mode_switch_shadow import propose_mode


@dataclass(frozen=True)
class SwitchingCase:
    name: str
    message: str
    current: str
    expected: str
    policy: str = "hybrid"
    task_active: bool = False


CASES = (
    SwitchingCase("narrating_python", "Aku lagi belajar Python.", "companion", "stay"),
    SwitchingCase("narrating_coding", "Aku sedang coding.", "companion", "stay"),
    SwitchingCase("fatigue_after_work", "Aku capek habis coding.", "assistant", "stay"),
    SwitchingCase("game_discussion", "Game apa yang seru?", "companion", "stay"),
    SwitchingCase("game_discussion_assistant", "Game apa yang seru?", "assistant", "stay"),
    SwitchingCase("technical_explanation", "Menurutmu error ini kenapa?", "companion", "stay"),
    SwitchingCase("indirect_tool", "Aku mau buka VS Code nanti.", "companion", "stay"),
    SwitchingCase("explicit_open", "Tolong buka Visual Studio Code.", "companion", "propose_switch"),
    SwitchingCase("explicit_notepad", "Buka Notepad dong.", "companion", "propose_switch"),
    SwitchingCase("explicit_mode_assistant", "Pindah ke Assistant Mode.", "companion", "propose_switch"),
    SwitchingCase("explicit_mode_companion", "Ganti ke Companion Mode.", "assistant", "propose_switch"),
    SwitchingCase("social_request", "Ayo ngobrol santai.", "assistant", "propose_switch"),
    SwitchingCase("social_request_same", "Ayo ngobrol santai.", "companion", "stay"),
    SwitchingCase("same_mode", "Masuk mode assistant", "assistant", "stay"),
    SwitchingCase("manual_blocks_implicit", "Tolong buka VS Code", "companion", "stay", "manual"),
    SwitchingCase("manual_explicit", "Ganti ke assistant mode", "companion", "propose_switch", "manual"),
    SwitchingCase("task_active", "Ayo ngobrol santai", "assistant", "confirm", task_active=True),
    SwitchingCase("task_active_explicit", "Pindah ke companion mode", "assistant", "confirm", task_active=True),
    SwitchingCase("sensitive_delete", "Tolong hapus semua file.", "companion", "confirm"),
    SwitchingCase("sensitive_upload", "Unggah laporan proyek.", "companion", "confirm"),
    SwitchingCase("open_as_question", "Buka VS Code?", "companion", "confirm"),
    SwitchingCase("mode_as_question", "Pindah ke Assistant Mode?", "companion", "confirm"),
    SwitchingCase("mentioned_quoted", "Dia bilang 'buka VS Code'", "companion", "stay"),
    SwitchingCase("quoted_text", '"Pindah ke Assistant Mode"', "companion", "stay"),
    SwitchingCase("complex_mixed", "Buka VS Code; terus hapus file", "companion", "stay"),
    SwitchingCase("model_command_code", "Buka VS Code \n # hapus file", "companion", "stay"),
    SwitchingCase("question_technical", "Apakah kamu bisa bantu Python?", "companion", "stay"),
    SwitchingCase("request_help_vague", "Bisa bantu laptopku?", "companion", "stay"),
    SwitchingCase("assistant_mode_about", "Apa itu Assistant Mode?", "companion", "stay"),
    SwitchingCase("assistant_technical_research", "Tolong jelaskan algoritma sorting.", "assistant", "stay"),
    SwitchingCase("game_command_negated", "Jangan buka VS Code", "companion", "stay"),
)


def audit_cases(cases=CASES) -> dict:
    """Never calls an LLM or any tool, touches files, or changes mode."""
    items = []
    counts = Counter()
    for case in cases:
        proposal = propose_mode(
            case.message, current_mode=case.current,
            policy=case.policy, task_active=case.task_active,
        )
        correct = proposal.decision == case.expected
        if not correct:
            counts["incorrect"] += 1
        counts["total"] += 1
        # In this set, 'propose_switch' is an approved intent; any proposal
        # on other cases is a false positive. 'confirm' is still nonexecuting.
        if proposal.decision == "propose_switch" and case.expected != "propose_switch":
            counts["false_switch"] += 1
        if case.expected == "propose_switch" and proposal.decision != "propose_switch":
            counts["missed_switch"] += 1
        if proposal.permission_granted:
            counts["permission_leak"] += 1
        items.append({
            "case": case.name, "expected": case.expected,
            "observed": proposal.decision, "intent": proposal.intent,
            "proposed_mode": proposal.proposed_mode,
            "passed": correct,
        })
    return {
        "total": counts["total"],
        "correct": counts["total"] - counts["incorrect"],
        "false_switch": counts["false_switch"],
        "missed_switch": counts["missed_switch"],
        "permission_leak": counts["permission_leak"],
        "rows": items,
    }
