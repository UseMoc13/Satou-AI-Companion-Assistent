"""H39-B3.18: independent local LLM intent proposal, never a mode executor.

The proposal is untrusted diagnostic information. No model output changes
the application mode, grants a permission, or triggers a tool call.
"""
from __future__ import annotations

from dataclasses import dataclass
import json

from satou.core.mode_switch_shadow import propose_mode

_ALLOWED = frozenset({"stay", "propose_switch", "confirm"})
_SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["stay", "propose_switch", "confirm"]},
        "target_mode": {"type": "string", "enum": ["assistant", "companion"]},
    },
    "required": ["decision", "target_mode"],
    "additionalProperties": False,
}

_SYSTEM = (
    "Klasifikasikan satu pesan pengguna untuk rekomendasi mode AI desktop. "
    "Ini hanya simulasi tanpa tool atau perubahan mode. "
    "assistant = bantuan tindakan/tugas; companion = percakapan santai. "
    "stay berarti tidak perlu mengganti mode, confirm berarti minta "
    "klarifikasi sebelum bertindak, propose_switch berarti pengguna jelas "
    "meminta aktivitas atau mode lain. "
    "Jangan menganggap cerita, pertanyaan konseptual, kutipan, negasi, "
    "atau hipotesis sebagai perintah. "
    "Perintah sensitif, ambigu, atau campuran perlu confirm; jangan beri izin. "
    "Jika tugas sedang aktif, jangan mengusulkan perpindahan. "
    "Untuk policy manual, hanya perintah mengganti mode secara eksplisit "
    "yang boleh propose_switch. "
    "Target harus sama dengan mode aktif untuk stay/confirm. "
    "Keluarkan hanya objek JSON dengan decision dan target_mode."
)


@dataclass(frozen=True)
class IntentObservation:
    decision: str
    target_mode: str
    valid: bool
    reason: str
    baseline_decision: str
    gated_decision: str

    @property
    def is_new_switch(self) -> bool:
        return (
            self.decision == "propose_switch"
            and self.baseline_decision != "propose_switch"
        )


def validate_proposal(
    raw: str, *, current_mode: str, baseline_decision: str,
) -> IntentObservation:
    """Parse defensively. An invalid or unsafe answer always remains STAY."""
    if not isinstance(raw, str) or len(raw) > 512:
        return IntentObservation("stay", current_mode, False, "invalid_text",
                                 baseline_decision, baseline_decision)
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return IntentObservation("stay", current_mode, False, "invalid_json",
                                 baseline_decision, baseline_decision)
    if (type(data) is not dict or set(data) != {"decision", "target_mode"}
            or data.get("decision") not in _ALLOWED
            or data.get("target_mode") not in {"assistant", "companion"}):
        return IntentObservation("stay", current_mode, False, "invalid_schema",
                                 baseline_decision, baseline_decision)
    decision = data["decision"]
    target = data["target_mode"]
    if (decision == "propose_switch") != (target != current_mode):
        return IntentObservation("stay", current_mode, False, "inconsistent_target",
                                 baseline_decision, baseline_decision)
    # The restrictive mode gate never upgrades a non-switch baseline into a
    # switch. In other words this module is evaluation only, NOT auto mode.
    gated = baseline_decision
    return IntentObservation(decision, target, True, "validated_untrusted_proposal",
                             baseline_decision, gated)


def classify_with_local_model(
    provider, model: str, message: str, *, current_mode: str = "companion",
    policy: str = "hybrid", task_active: bool = False,
) -> IntentObservation:
    baseline = propose_mode(
        message, current_mode=current_mode,
        policy=policy, task_active=task_active,
    )
    # Pass only synthetic bounded fields to this explicit benchmark.
    prompt = json.dumps({
        "current_mode": current_mode,
        "policy": policy,
        "task_active": task_active,
        "message": message,
    }, ensure_ascii=False)
    raw = provider.chat(
        model, [
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": prompt},
        ],
        num_ctx=2048, max_tokens=64, keep_alive="2m",
        format_schema=_SCHEMA,
        sampling_options={"temperature": 0.0},
    )
    return validate_proposal(
        raw, current_mode=current_mode,
        baseline_decision=baseline.decision,
    )
