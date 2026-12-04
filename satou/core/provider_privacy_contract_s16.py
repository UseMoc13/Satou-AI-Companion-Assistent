"""S16-A2 immutable provider/privacy routing contract (offline-only).

This module is intentionally *not* connected to Assistant.reply, desktop
events, voice, memory, tools or the network. A reviewed synthetic fixture is
the only permissible cloud payload; raw user conversation always stays local.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from satou.core.cloud_privacy_gateway_h39 import (
    CloudContext, FIXTURE, authorize_cloud_text,
)


class Source(str, Enum):
    TYPED_TERMINAL = "typed_terminal"
    TYPED_DESKTOP = "typed_desktop"
    MICROPHONE = "microphone"
    MODEL_OUTPUT = "model_output"
    TOOL_OUTPUT = "tool_output"
    SCREEN = "screen"
    CAMERA = "camera"
    FILE = "file"
    MEMORY = "memory"
    PUBLIC_SYNTHETIC = "public_synthetic"


class Destination(str, Enum):
    LOCAL_QWEN = "local_qwen"
    CLOUD_GROQ = "cloud_groq"


@dataclass(frozen=True)
class RoutingRequest:
    character: str
    text: str
    source: Source
    explicit_cloud_consent: bool = False

    def __post_init__(self):
        if self.character not in {"satou", "capri"}:
            raise ValueError("Character must be satou or capri")
        if type(self.text) is not str or not 1 <= len(self.text) <= 600:
            raise ValueError("Bounded request required")
        if not isinstance(self.source, Source):
            raise TypeError("Trusted Source enum required")
        if type(self.explicit_cloud_consent) is not bool:
            raise TypeError("Consent must be explicit bool")


@dataclass(frozen=True)
class RoutingDecision:
    destination: Destination
    reason: str
    # Exact reviewed synthetic fixture only. None for every local request.
    cloud_payload: str | None = None


def decide(request: RoutingRequest, *, synthetic_preview: bool = False) -> RoutingDecision:
    """Pure fail-closed policy, no connection or cached conversation state.

    Provider routing can be tested now without granting any cloud capability
    to existing runtime. Fallback orchestration will be a separate A3 gate.
    """
    if not isinstance(request, RoutingRequest):
        raise TypeError("RoutingRequest required")
    if request.character == "satou":
        return RoutingDecision(Destination.LOCAL_QWEN, "satou_local_tools")
    if request.source is not Source.PUBLIC_SYNTHETIC:
        return RoutingDecision(Destination.LOCAL_QWEN, "untrusted_or_private_origin")
    if synthetic_preview is not True:
        return RoutingDecision(Destination.LOCAL_QWEN, "cloud_preview_disabled")
    # Reuse H39 allowlist exactly. No redaction, summarization or provenance
    # promotion of microphone/desktop/files/memory to PUBLIC_SYNTHETIC.
    try:
        safe = authorize_cloud_text(CloudContext(
            text=request.text, origin=request.source.value,
            explicit_cloud_consent=request.explicit_cloud_consent,
        ))
    except PermissionError:
        return RoutingDecision(Destination.LOCAL_QWEN, "cloud_not_authorized")
    return RoutingDecision(Destination.CLOUD_GROQ, "reviewed_fixture", safe)


def synthetic_preview_messages(decision: RoutingDecision) -> tuple[dict, ...]:
    """Only output the exact synthetic-only H39 payload for a cloud decision.

    Do not append history, personality profiles, snippets, screen data, or
    tool results. The returned messages are test objects, never sent here.
    """
    if (not isinstance(decision, RoutingDecision)
            or decision.destination is not Destination.CLOUD_GROQ
            or decision.reason != "reviewed_fixture"
            or decision.cloud_payload != FIXTURE):
        raise PermissionError("Not an authorized synthetic Groq route")
    from satou.core.cloud_privacy_gateway_h39 import prepare_synthetic_messages
    return tuple(prepare_synthetic_messages(FIXTURE, consent=True))


def status_lines() -> tuple[str, ...]:
    """Constant-only diagnostic. No request, key, history or token logging."""
    return (
        "[S16-A2] Kontrak routing offline: terpasang; belum dihubungkan ke runtime.",
        "[S16-A2] Satou: Qwen lokal | Capri: lokal secara default.",
        "[S16-A2] Groq: hanya fixture sintetis dengan izin eksplisit; tidak ada request.",
        "[S16-A2] Mikrofon, desktop chat, file, memori, layar, tool: tetap lokal.",
        "[S16-A2] Fallback & desktop deployment: belum diaktifkan (S16-A3/A4).",
    )
