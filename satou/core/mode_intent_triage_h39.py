"""H39-B3.17 — opt-in read-only second-stage intent review.

Important: this module may ONLY promote an unrecognized 'stay' into a
'confirm' recommendation. It can NEVER introduce a proposed switch or
grant tool permissions. Its purpose is to measure ambiguous language
coverage before selecting any actual auto-switch architecture.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from satou.core.mode_switch_shadow import ShadowDecision, propose_mode


_NEGATION = re.compile(r"\b(?:jangan|nggak\s+usah|ga\s+usah|tidak\s+perlu|jgn|gak\s+usah)\b", re.I)
_NARRATION = re.compile(
    r"^\s*(?:(?:aku|saya|gue|gw|temanku|dia|mereka|katanya|kemarin)\b"
    r"|menurutmu\b|apakah\b|kenapa\b|bagaimana\b|gimana\b)", re.I,
)
_HYPOTHETICAL = re.compile(r"^\s*(?:kalau|jika|misalnya|andaikan)\b", re.I)
_ACTION = re.compile(
    r"\b(?:buka|bukain|bukakan|jalankan|launch|akses|ambil|"
    r"hapus|delete|kirim|unggah|upload|install|uninstall|"
    r"ambil\s+screenshot|screenshot)\b", re.I,
)
_MODE = re.compile(
    r"\b(?:balik|kembali|ganti|pindah|beralih|aktifkan|masuk)"
    r"\b.{0,42}\b(?:mode|asisten|assistant|companion|kerja|santai)\b", re.I,
)
_SOCIAL = re.compile(
    r"\b(?:ayo|yuk|mau|pengen|sekarang)\b.{0,55}"
    r"\b(?:ngobrol|nyantai|santai|cerita)\b", re.I,
)
_HELP = re.compile(r"\b(?:tolong|coba|bisa|boleh|bisakah|minta)\b", re.I)
_TOOL_CONTEXT = re.compile(
    r"\b(?:chrome|browser|spotify|editor|vscode|vs\s*code|"
    r"notepad|file|folder|layar|screenshot|aplikasi|program|"
    r"password|email|proyek)\b", re.I,
)


@dataclass(frozen=True)
class ShadowTriage:
    baseline: ShadowDecision
    triage_decision: str
    reason: str
    permission_granted: bool = False

    def __post_init__(self):
        if self.triage_decision not in {"stay", "confirm", "propose_switch"}:
            raise ValueError("invalid triage decision")
        if self.permission_granted:
            raise ValueError("triage must never grant permissions")
        if (self.triage_decision == "propose_switch"
                and self.baseline.decision != "propose_switch"):
            raise ValueError("triage cannot escalate into switching")


def review_mode_intent(
    message: str, *, current_mode: str = "companion",
    policy: str = "hybrid", task_active: bool = False,
) -> ShadowTriage:
    """Preserve baseline switching proposals; only suggest clarification.

    This is a shadow read, not a command parser or LLM inference.
    The signal can be wrong and must be independently benchmarked.
    """
    baseline = propose_mode(
        message, current_mode=current_mode,
        policy=policy, task_active=task_active,
    )
    if baseline.decision != "stay":
        return ShadowTriage(baseline, baseline.decision, "baseline_decision")
    if not isinstance(message, str) or not 1 <= len(message.strip()) <= 220:
        return ShadowTriage(baseline, "stay", "invalid_or_oversized")
    raw = message.strip()
    if any(ch in raw for ch in "\r\n{}<>;" + chr(96)):
        return ShadowTriage(baseline, "stay", "complex_input")
    if "'" in raw or '"' in raw or _NEGATION.search(raw) or _HYPOTHETICAL.match(raw):
        return ShadowTriage(baseline, "stay", "quoted_negated_or_hypothetical")
    if policy == "manual":
        return ShadowTriage(baseline, "stay", "manual_policy")
    # Narrative descriptions are not commands. A polite question about
    # capability can request clarification, never authorize an action.
    if _NARRATION.match(raw):
        if re.match(r"^\s*(?:apakah|menurutmu|kenapa|bagaimana|gimana)\b", raw, re.I):
            return ShadowTriage(baseline, "stay", "discussion")
        return ShadowTriage(baseline, "stay", "narration")
    if _ACTION.search(raw) and (_HELP.search(raw) or _TOOL_CONTEXT.search(raw)):
        return ShadowTriage(baseline, "confirm", "possible_tool_or_sensitive_intent")
    if _MODE.search(raw) or (
        current_mode == "assistant" and _SOCIAL.search(raw)
    ):
        return ShadowTriage(baseline, "confirm", "possible_mode_intent")
    if _HELP.search(raw) and _TOOL_CONTEXT.search(raw):
        return ShadowTriage(baseline, "confirm", "possible_ambiguous_tool_help")
    return ShadowTriage(baseline, "stay", "no_review_signal")
