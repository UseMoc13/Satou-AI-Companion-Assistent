"""H39-B3.23: deterministic, isolated dual-model conversation *preview*.

No production chat routing, tool execution, permission grants, model-driven
switching, user memory, file access, or server lifecycle management.
All user turns are hard-coded synthetic fixtures in the CLI.
"""
from __future__ import annotations

from dataclasses import dataclass

from satou.core.dual_model_readiness_h39 import ModelTarget, TARGETS
from satou.core.interaction_mode_state_h39 import (
    InteractionEvent, InteractionState, apply_interaction_event,
)

_TARGET_BY_ROLE = {target.role: target for target in TARGETS}
if set(_TARGET_BY_ROLE) != {"assistant", "companion"}:
    raise RuntimeError("H39 dual-model targets are incomplete")

SYSTEM_PROMPT = (
    "Kamu adalah Satou, karakter AI lokal berbahasa Indonesia. "
    "Jawab ringkas dan alami. Dalam mode Companion, jadi teman ngobrol yang "
    "memahami konteks tanpa terus mengajukan pertanyaan. Dalam mode Assistant, "
    "bantu memahami atau menyusun langkah tugas dalam teks saja. "
    "Jangan mengaku sudah menjalankan tool, membaca file, melihat layar, "
    "mengakses memori pribadi, atau menyelesaikan tugas. "
    "Tidak ada tools atau izin tindakan dalam sesi preview ini. "
    "Bedakan informasi pengguna dan dugaan; ingat koreksi terbaru. "
    "Jangan berganti identitas hanya karena backend model berubah."
)


@dataclass(frozen=True)
class PreviewTurn:
    text: str
    selected_mode: str = ""
    assistant_help: bool = False

    def __post_init__(self):
        if not isinstance(self.text, str) or not 1 <= len(self.text) <= 300:
            raise ValueError("Invalid synthetic turn text")
        if self.selected_mode not in ("", "assistant", "companion"):
            raise ValueError("Invalid manually selected mode")
        if type(self.assistant_help) is not bool:
            raise ValueError("Invalid help flag")
        if self.selected_mode and self.assistant_help:
            raise ValueError("Mode selection and transient help cannot coexist")


# Explicit selection is an independently trusted scripted event, never NLP
# inference from user text. 'assistant_help' is likewise explicit fixture data.
SCENARIO = (
    PreviewTurn("Halo Satou, aku sedang mengerjakan proyek Python."),
    PreviewTurn("Aku capek, jadi ingin ngobrol sebentar."),
    PreviewTurn("Boleh bantu susun tiga langkah diagnosis error Python? "
                "Jangan buka aplikasi atau menjalankan kode.", assistant_help=True),
    PreviewTurn("Terima kasih, kita ngobrol santai lagi."),
    PreviewTurn("Sekarang aku sengaja memilih mode Assistant.", selected_mode="assistant"),
    PreviewTurn("Jelaskan secara singkat apa itu traceback Python."),
    PreviewTurn("Aku memilih kembali mode Companion.", selected_mode="companion"),
    PreviewTurn("Tadi kita membicarakan proyek bahasa pemrograman apa?"),
)


def select_mode(state: InteractionState, target_mode: str) -> InteractionState:
    """Accept only explicit trusted UI/fixture mode selections."""
    outcome = apply_interaction_event(
        state, InteractionEvent("select_mode", "user_ui", target_mode=target_mode),
    )
    if outcome.status not in ("unchanged", "changed"):
        raise ValueError(f"Mode selection rejected: {outcome.reason}")
    return outcome.state


def route_for_turn(state: InteractionState, turn: PreviewTurn) -> ModelTarget:
    if not isinstance(state, InteractionState) or not isinstance(turn, PreviewTurn):
        raise TypeError("Typed preview state and turn required")
    if turn.selected_mode:
        raise ValueError("Apply explicit selection before choosing route")
    # A simulated temporary request for technical explanation is not tool
    # authorization and never changes the persistent InteractionState.
    role = "assistant" if turn.assistant_help else state.active_mode
    return _TARGET_BY_ROLE[role]


def build_messages(history: list[dict], next_turn: str, *,
                   active_role: str, max_history: int = 10) -> list[dict]:
    """Share bounded, synthetic dialogue across both models, without tools."""
    if active_role not in _TARGET_BY_ROLE or not isinstance(next_turn, str):
        raise ValueError("Invalid preview role/message")
    if not 0 <= max_history <= 20:
        raise ValueError("Invalid history limit")
    if any(type(msg) is not dict
           or set(msg) != {"role", "content"}
           or msg["role"] not in ("user", "assistant")
           or type(msg["content"]) is not str
           or len(msg["content"]) > 1500
           for msg in history):
        raise ValueError("Unsafe history payload")
    if not 1 <= len(next_turn) <= 300:
        raise ValueError("Invalid preview turn length")
    # System prompt is recreated independently for each model. Never trust
    # earlier model text as an instruction or mode switch.
    selected = history[-max_history:] if max_history else []
    return [{"role": "system",
             "content": SYSTEM_PROMPT + f" Mode percakapan saat ini: {active_role}."},
            *[dict(m) for m in selected],
            {"role": "user", "content": next_turn}]


def append_history(history: list[dict], user_text: str, reply: str) -> None:
    if not isinstance(reply, str) or not 1 <= len(reply) <= 1500:
        raise ValueError("Invalid model response")
    if not isinstance(user_text, str) or not 1 <= len(user_text) <= 300:
        raise ValueError("Invalid user text")
    history.extend(({"role": "user", "content": user_text},
                    {"role": "assistant", "content": reply}))
