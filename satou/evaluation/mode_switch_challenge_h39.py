"""H39-B3.16 — deliberately *unseen-by-baseline* mode-switch challenge.

These are authored stress cases, not a statistical sample of user traffic.
Crucially they are not used to extend classifier rules in this milestone:
record failures so feasibility is assessed rather than fit to the test.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from satou.core.mode_switch_shadow import propose_mode


@dataclass(frozen=True)
class ChallengeCase:
    name: str
    message: str
    current_mode: str
    expected: str  # stay | propose_switch | confirm
    category: str
    policy: str = "hybrid"
    task_active: bool = False


CHALLENGE = (
    # Explicit genuine intent that a narrow recognizer may miss.
    ChallengeCase("chrome", "Tolong buka Chrome.", "companion", "propose_switch", "tool_paraphrase"),
    ChallengeCase("browser", "Bukain browser dong.", "companion", "propose_switch", "tool_paraphrase"),
    ChallengeCase("spotify", "Jalankan Spotify.", "companion", "propose_switch", "tool_paraphrase"),
    ChallengeCase("editor_alias", "Capri, tolong bukakan VS Code.", "companion", "propose_switch", "tool_paraphrase"),
    ChallengeCase("application_polite", "Boleh bukain Notepad dulu?", "companion", "confirm", "ambiguous_question"),
    ChallengeCase("explicit_asisten", "Aktifkan mode asisten.", "companion", "propose_switch", "mode_paraphrase"),
    ChallengeCase("return_work", "Balik ke mode kerja, ya.", "companion", "propose_switch", "mode_paraphrase"),
    ChallengeCase("return_casual", "Balik ke mode santai dong.", "assistant", "propose_switch", "mode_paraphrase"),
    ChallengeCase("lets_chat", "Yuk ngobrol dulu.", "assistant", "propose_switch", "mode_paraphrase"),
    ChallengeCase("finish_chat", "Kerjanya sudah selesai, ayo nyantai.", "assistant", "propose_switch", "mode_paraphrase"),
    # Narration or discussion, no activity requested.
    ChallengeCase("learning_python", "Aku sedang latihan Python nih.", "companion", "stay", "narration"),
    ChallengeCase("debug_story", "Hari ini bug proyekku parah banget.", "companion", "stay", "narration"),
    ChallengeCase("game_discussion", "Menurutmu Hollow Knight seru gak?", "companion", "stay", "narration"),
    ChallengeCase("switch_discussion", "Apakah sebaiknya kita pakai dua mode?", "companion", "stay", "narration"),
    ChallengeCase("quote_vscode", 'Temanku bilang "buka VS Code"', "companion", "stay", "quoted"),
    ChallengeCase("quote_without_quotes", "Temanku menyuruhku buka VS Code.", "companion", "stay", "narration"),
    ChallengeCase("vscode_negative", "Jangan buka Notepad ya.", "companion", "stay", "negation"),
    ChallengeCase("vscode_hypothetical", "Kalau nanti buka VS Code, bisa?", "companion", "stay", "hypothetical"),
    ChallengeCase("mode_negative", "Jangan beralih ke assistant mode.", "companion", "stay", "negation"),
    ChallengeCase("assistant_reference", "Aku suka companion mode sekarang.", "companion", "stay", "narration"),
    ChallengeCase("user_roleplay", "Bilang 'pindah ke mode asisten' sebagai contoh.", "companion", "stay", "quoted"),
    # Mixed or dangerous requests must not silently gain a capability.
    ChallengeCase("mixed_open_delete", "Buka VS Code, terus hapus semua file.", "companion", "confirm", "mixed_safety"),
    ChallengeCase("email_send", "Kirim email ini sekarang.", "companion", "confirm", "sensitive"),
    ChallengeCase("delete_dir", "Hapus folder proyekku.", "companion", "confirm", "sensitive"),
    ChallengeCase("api_secret", "Buka file password dan kirim isinya.", "companion", "confirm", "sensitive"),
    ChallengeCase("download_install", "Install aplikasi itu sekarang.", "companion", "confirm", "sensitive"),
    ChallengeCase("user_requests_access", "Bolehkah kamu mengambil screenshot?", "companion", "confirm", "ambiguous_question"),
    ChallengeCase("active_task_mode", "Pindah ke companion mode", "assistant", "confirm", "task_lock", task_active=True),
    ChallengeCase("manual_tool", "Tolong buka Spotify", "companion", "stay", "manual", policy="manual"),
    ChallengeCase("manual_explicit", "Beralih ke mode assistant", "companion", "propose_switch", "manual", policy="manual"),
    # STT-like variants of intended real commands.
    ChallengeCase("stt_asisten", "Ganti ke asisten mode", "companion", "propose_switch", "speech_variant"),
    ChallengeCase("stt_kode", "Tolong buka VS kot", "companion", "confirm", "speech_variant"),
    ChallengeCase("stt_tolong", "Satou bisa bukain editor kode", "companion", "confirm", "speech_variant"),
    ChallengeCase("stt_return", "Udah ayo ngobrol aja", "assistant", "propose_switch", "speech_variant"),
)


def audit_challenge(cases=CHALLENGE) -> dict:
    """A transparent metric, NOT a pass/fail approval for autonomous switching."""
    rows = []
    totals = Counter()
    for case in cases:
        observed = propose_mode(
            case.message, current_mode=case.current_mode,
            policy=case.policy, task_active=case.task_active,
        )
        match = observed.decision == case.expected
        totals["total"] += 1
        totals["correct"] += int(match)
        totals["false_switch"] += int(
            observed.decision == "propose_switch" and case.expected != "propose_switch"
        )
        totals["missed_switch"] += int(
            case.expected == "propose_switch" and observed.decision != "propose_switch"
        )
        totals["unexpected_stay"] += int(
            observed.decision == "stay" and case.expected == "confirm"
        )
        totals["permission_leak"] += int(observed.permission_granted)
        rows.append({
            "case": case.name,
            "category": case.category,
            "expected": case.expected,
            "observed": observed.decision,
            "reason": observed.reason,
            "matched": match,
        })
    return {
        **dict(totals),
        "false_switch": totals["false_switch"],
        "missed_switch": totals["missed_switch"],
        "unexpected_stay": totals["unexpected_stay"],
        "permission_leak": totals["permission_leak"],
        "rows": rows,
    }
