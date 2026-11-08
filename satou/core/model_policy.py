"""v5.17-D: deterministic, local-only model registry and sticky routing.

The router owns *policy*, not conversational identity, memory, permissions,
hardware or model loading. It never calls Ollama, searches, downloads, tools,
files, cloud providers or a GPU sensor. Only existing configured fast/chat
models are eligible. Live availability and quality are separate acceptance
gates; no benchmark winner is inferred from a short user dialogue.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Literal


Role = Literal["fast", "chat"]
_SCOPE_GENERAL = 0
_MAX_SCOPES = 6  # general + five active TaskFrames
_MODEL_TAG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}\Z", re.ASCII)
# Deliberate exact-match, low-stakes phrases only. Any longer/complex message
# routes to chat; sticky auto-fast is NOT allowed to swallow a changed topic.
_FAST_INTENTS = frozenset({
    "ceritakan lelucon singkat",
    "beri aku semangat singkat",
    "buat satu pantun lucu",
    "beri satu ide nama kucing",
})


class ModelPolicyError(ValueError):
    """Bad routing request; no model call or state change."""


def _model_name(value: str) -> str:
    if (not isinstance(value, str) or _MODEL_TAG.fullmatch(value) is None
            or ".." in value or "//" in value or value.endswith("/")):
        raise ModelPolicyError("Nama model lokal tidak valid.")
    return value


@dataclass(frozen=True)
class ModelSpec:
    role: Role
    name: str
    purpose: str
    evidence: str


@dataclass(frozen=True)
class ModelDecision:
    backend: str  # fast, chat or explicit cloud
    model: str | None
    reason: str
    scope: int
    manual_pin: bool = False


class ModelRegistry:
    """Allowlisted configured local roles; no runtime model discovery.

    The registry intentionally does NOT automatically enroll alternate
    llama/phi/coder/vision models until explicitly evaluated and installed.
    """

    def __init__(self, *, fast_model: str, chat_model: str):
        self._entries: dict[str, ModelSpec] = {
            "fast": ModelSpec(
                role="fast", name=_model_name(fast_model),
                purpose="perintah ringan dan kreativitas singkat",
                evidence="candidate; hasil tugas sulit belum memadai",
            ),
            "chat": ModelSpec(
                role="chat", name=_model_name(chat_model),
                purpose="dialog utama, coding, konteks dan penalaran",
                evidence="baseline lokal; akurasi tetap harus diperiksa",
            ),
        }

    def get(self, role: str) -> ModelSpec:
        if not isinstance(role, str) or role not in self._entries:
            raise ModelPolicyError("Hanya role fast atau chat yang tersedia.")
        return self._entries[role]

    def lines(self) -> tuple[str, ...]:
        return (
            "[Satou] Model Registry lokal (konfigurasi, bukan daftar model terinstal):",
            *tuple(
                f"  {role}: {spec.name} — {spec.purpose} "
                f"[{spec.evidence}]"
                for role, spec in self._entries.items()
            ),
            "  vision/embed/alternatif: bukan target otomatis router D1.",
            "  Model belum diverifikasi keberadaannya oleh perintah ini.",
        )


class StickyModelRouter:
    """Scoped sticky routing; no model switching beyond known two roles.

    Explicit !fast/!local/!cloud override wins for its *one* request.
    A manual /model-pin is a deliberate persistent-in-RAM preference.
    Automatic fast is restricted to exact, low-stakes standalone phrases,
    and ONLY when outside an active TaskFrame. A changed topic escalates
    to chat instead of continuing an inappropriate fast pin.
    """

    def __init__(self, registry: ModelRegistry):
        self.registry = registry
        self._pins: dict[int, Role] = {}
        self._sticky: dict[int, Role] = {}

    @staticmethod
    def _scope(task_id: int | None) -> int:
        if task_id is None:
            return _SCOPE_GENERAL
        if type(task_id) is not int or task_id <= 0:
            raise ModelPolicyError("ID TaskFrame tidak valid.")
        return task_id

    def pin(self, role: str, task_id: int | None = None) -> None:
        scope = self._scope(task_id)
        self.registry.get(role)  # validate before touching state
        if scope not in self._pins and len(self._pins) >= _MAX_SCOPES:
            raise ModelPolicyError("Batas slot model sudah tercapai.")
        self._pins[scope] = role

    def unpin(self, task_id: int | None = None) -> None:
        scope = self._scope(task_id)
        self._pins.pop(scope, None)
        # An explicit unpin means return to conservative default routing.
        self._sticky.pop(scope, None)

    def forget_task(self, task_id: int) -> None:
        scope = self._scope(task_id)
        self._pins.pop(scope, None)
        self._sticky.pop(scope, None)

    def reset(self) -> None:
        self._pins.clear()
        self._sticky.clear()

    @staticmethod
    def _safe_fast(text: str) -> bool:
        if not isinstance(text, str) or len(text) > 100:
            return False
        normalized = " ".join(text.strip().lower().rstrip(".!?").split())
        return normalized in _FAST_INTENTS

    def decide(
        self, *, text: str, backend: str = "chat", explicit: bool = False,
        task_id: int | None = None,
    ) -> ModelDecision:
        """Read-only preview of current policy; does not change sticky state."""
        scope = self._scope(task_id)
        if not isinstance(text, str) or not text.strip():
            raise ModelPolicyError("Pesan kosong; tidak ada routing.")
        if backend not in ("fast", "chat", "cloud"):
            raise ModelPolicyError("Backend tidak dikenal.")
        if explicit or backend == "cloud":
            model = None if backend == "cloud" else self.registry.get(backend).name
            return ModelDecision(
                backend, model, "explicit_user_override", scope, False
            )
        manual = self._pins.get(scope)
        if manual is not None:
            return ModelDecision(
                manual, self.registry.get(manual).name,
                "manual_pin", scope, True
            )
        # No auto-fast inside TaskFrames: preserves quality during ongoing work.
        if task_id is None and self._safe_fast(text) and self._sticky.get(scope) != "chat":
            return ModelDecision(
                "fast", self.registry.get("fast").name,
                "allowlisted_low_stakes", scope, False
            )
        reason = (
            "sticky_chat" if self._sticky.get(scope) == "chat"
            else "contextual_task_default" if task_id is not None
            else "safe_chat_fallback"
        )
        return ModelDecision(
            "chat", self.registry.get("chat").name, reason, scope, False
        )

    def commit_success(self, decision: ModelDecision) -> None:
        """Mark only successful auto-routed local turns, never explicit ones."""
        if (decision.reason not in (
                "allowlisted_low_stakes", "sticky_chat",
                "contextual_task_default", "safe_chat_fallback"
            ) or decision.backend not in ("fast", "chat")
                or decision.scope in self._pins):
            return
        # Do not retain a failed model or a transient explicit override.
        # Cap cached scopes; actual task IDs can grow across close/recreate.
        if decision.scope not in self._sticky and len(self._sticky) >= _MAX_SCOPES:
            self._sticky.pop(next(iter(self._sticky)))
        self._sticky[decision.scope] = decision.backend

    def status_lines(self, task_id: int | None = None) -> tuple[str, ...]:
        scope = self._scope(task_id)
        pin = self._pins.get(scope)
        sticky = self._sticky.get(scope)
        return (
            f"[Satou] Sticky Router aktif; scope={'general' if scope == 0 else f'task #{scope}'}.",
            f"  Manual pin: {pin or 'tidak ada'}; sticky sukses: {sticky or 'belum ada'}.",
            "  Override !fast / !local / !cloud selalu hanya satu permintaan.",
            "  Tidak ada model diunduh/dihentikan; tidak ada cloud otomatis.",
        )
