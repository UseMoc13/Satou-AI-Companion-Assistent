"""S16-A1: local-only dual-mode readiness *inspection*, no model switch.

Do not use this report as permission to upload conversation text. In
particular, the old H39 dual-model target still describes TWO local Ollama
servers, not the owner's agreed Capri Groq + Satou Ollama architecture.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


SATOU_TARGET = "qwen3.5:4b-q4_K_M"
CAPRI_TARGET = "groq (cloud, synthetic-only until an explicit safety rollout)"
FALLBACK_TARGET = SATOU_TARGET


@dataclass(frozen=True)
class ReadinessSnapshot:
    satou_target: str
    capri_target: str
    fallback_target: str
    active_character: str
    current_model_is_target: bool
    groq_preview_enabled: bool
    groq_key_present: bool
    dual_local_experiment_enabled: bool
    manual_mic_default_safe: bool
    ready_for_production_switch: bool
    blockers: tuple[str, ...]


def inspect(settings: Any, *, groq_key_present: bool = False) -> ReadinessSnapshot:
    """Read only settings and boolean key-presence metadata.

    No env reads, file access, networking, audio, tool execution, memory
    retrieval, model startup, secret values, or state mutations.
    """
    character = getattr(settings, "character_id", "")
    if character not in ("satou", "capri"):
        character = "unknown"
    model = getattr(settings, "satou_chat_model", "") or getattr(settings, "chat_model", "")
    model_is_target = model == SATOU_TARGET
    groq_enabled = getattr(settings, "groq_chat_enabled", False) is True
    dual_local = getattr(settings, "dual_model_chat_enabled", False) is True
    manual_mic = getattr(settings, "mic_auto_stop_experimental", False) is not True

    blockers = [
        "S16 routing belum terintegrasi ke desktop; tidak boleh aktif otomatis.",
        "Cloud privacy guard H39 synthetic-only belum mengizinkan chat/memori/screen nyata.",
        "Fallback Groq -> Qwen untuk sesi desktop belum punya acceptance/rollback.",
    ]
    if not model_is_target:
        blockers.append("Model Satou saat ini belum memakai profil target Qwen3.5.")
    if dual_local:
        blockers.append("Eksperimen dual-local lama masih diaktifkan dan berbeda dari target S16.")
    if not groq_enabled:
        blockers.append("Groq preview masih off; ini aman sebagai baseline.")
    if not groq_key_present:
        blockers.append("Groq key belum terdeteksi (hanya metadata; nilai tidak dibaca).")
    if not manual_mic:
        blockers.append("Mic auto-stop experimental ON; pastikan mode manual untuk baseline QA.")
    return ReadinessSnapshot(
        satou_target=SATOU_TARGET,
        capri_target=CAPRI_TARGET,
        fallback_target=FALLBACK_TARGET,
        active_character=character,
        current_model_is_target=model_is_target,
        groq_preview_enabled=groq_enabled,
        groq_key_present=groq_key_present is True,
        dual_local_experiment_enabled=dual_local,
        manual_mic_default_safe=manual_mic,
        ready_for_production_switch=False,
        blockers=tuple(blockers),
    )


def safe_report(snapshot: ReadinessSnapshot) -> tuple[str, ...]:
    """Constant, key-free terminal status. Never include arbitrary settings."""
    if not isinstance(snapshot, ReadinessSnapshot):
        raise TypeError("ReadinessSnapshot required")
    yn = lambda b: "ya" if b else "tidak"
    return (
        "[S16] Audit kesiapan dual-mode (baca-saja; tidak mengubah model).",
        f"[S16] Satou: Ollama {snapshot.satou_target} | "
        f"Capri: {snapshot.capri_target} | fallback: Ollama {snapshot.fallback_target}",
        f"[S16] Model lokal target: {yn(snapshot.current_model_is_target)} | "
        f"Groq preview aktif: {yn(snapshot.groq_preview_enabled)} | "
        f"key tersedia: {yn(snapshot.groq_key_present)}",
        f"[S16] Eksperimen dual-local aktif: {yn(snapshot.dual_local_experiment_enabled)} | "
        f"Mic manual default: {yn(snapshot.manual_mic_default_safe)}",
        "[S16] Produksi: BELUM SIAP; " + str(len(snapshot.blockers)) +
        " persyaratan/blokir tertunda. Tidak ada request jaringan.",
        *("[S16] " + reason for reason in snapshot.blockers),
    )


def handle_readiness_command(command: str, settings: Any, *, emit=print,
                             groq_key_present: bool = False) -> bool:
    """Trusted CLI dispatch only. Never accepts arbitrary text or switches."""
    if command != "/s16-readiness":
        return False
    for line in safe_report(inspect(settings, groq_key_present=groq_key_present)):
        emit(line)
    return True
