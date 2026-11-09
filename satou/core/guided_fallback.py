"""E5b opt-in, manually guided local-model failure recovery.

Only stores bounded, non-sensitive metadata: which configured local
candidate failed and a coarse failure class. Never retains prompts,
response fragments, tool permissions, error messages or environment.
No automatic re-execution, model download, cloud fallback or tool call.
"""
from __future__ import annotations

from dataclasses import dataclass

from satou.core.model_policy import ModelPolicyError
from satou.core.multimodel_handoff import (
    E5_FAST_MODEL, E5_CHAT_MODEL, MAX_TRACKED_SCOPES,
)

_FAILURES = frozenset({"provider_error", "generation_limit"})
_MODELS = frozenset({E5_FAST_MODEL, E5_CHAT_MODEL})


@dataclass(frozen=True)
class LocalFailure:
    model: str
    category: str


class GuidedLocalFallback:
    """One recent local failure per general/task scope, in RAM only."""

    def __init__(self) -> None:
        self._failures: dict[int, LocalFailure] = {}

    @staticmethod
    def _scope(task_id: int | None) -> int:
        if task_id is None:
            return 0
        if type(task_id) is not int or task_id <= 0:
            raise ModelPolicyError("TaskFrame E5b tidak valid.")
        return task_id

    def record_failure(self, *, model: str, category: str,
                       task_id: int | None) -> None:
        scope = self._scope(task_id)
        if (type(model) is not str or type(category) is not str
                or model not in _MODELS or category not in _FAILURES):
            raise ModelPolicyError("Metadata kegagalan model E5b tidak valid.")
        if scope not in self._failures and len(self._failures) >= MAX_TRACKED_SCOPES:
            self._failures.pop(next(iter(self._failures)))
        self._failures[scope] = LocalFailure(model, category)

    def clear_success(self, *, task_id: int | None) -> None:
        self._failures.pop(self._scope(task_id), None)

    def forget_task(self, task_id: int) -> None:
        self.clear_success(task_id=task_id)

    def reset(self) -> None:
        self._failures.clear()

    def status_lines(self, task_id: int | None = None) -> tuple[str, ...]:
        scope = self._scope(task_id)
        event = self._failures.get(scope)
        head = (
            "[Satou] E5b guided local fallback: aktif (opt-in).",
            "  Status ini metadata saja; tidak menjalankan ulang permintaan, "
            "menyimpan pertanyaan, atau memberi izin tool/cloud.",
        )
        if event is None:
            return (*head, "  Belum ada kegagalan model lokal yang tercatat "
                    "pada scope aktif.")
        if event.category == "generation_limit":
            advice = (
                "  Respons melewati batas token. Perpendek pertanyaan/jawaban "
                "yang diminta, atau tinjau batas token secara manual. "
                "Tidak ada jawaban parsial yang dianggap selesai."
            )
        else:
            target = ("!fast" if event.model == E5_CHAT_MODEL else "!local")
            advice = (
                f"  Untuk percakapan non-kritis, Anda boleh mengirim ulang "
                f"pertanyaan Anda sendiri dengan awalan {target}. "
                "Model alternatif mungkin kurang akurat. Jangan ulangi "
                "perintah tindakan tanpa memeriksa hasil sebelumnya."
            )
        return (
            *head,
            f"  Terakhir gagal: {event.model}; kategori={event.category}; "
            f"scope={'general' if scope == 0 else 'task'}.",
            advice,
            "  Tidak ada retry otomatis, fallback cloud, atau pemindahan "
            "izin lintas TaskFrame.",
        )
