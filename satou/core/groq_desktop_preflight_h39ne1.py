"""NE1-A: non-authorizing desktop Groq opt-in *preflight*.

Pure rule checks only. A caller cannot gain cloud access by manufacturing
this dataclass or receiving ``candidate=True``. A future GUI adapter must
first authenticate the owner-bound process/IPC session, obtain a fresh UI
confirmation, then revalidate every state at execution time. It must still
apply the existing Groq privacy gateway to each typed turn.

No model, network, memory, microphone, OS, files or UI imports live here.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GroqDesktopSnapshot:
    action: str = ""
    owner_ui_click: bool = False
    connected_managed_session: bool = False
    explicit_confirmation: bool = False
    feature_enabled: bool = False
    character: str = ""
    interaction_mode: str = ""
    voice_phase: str = ""
    request_pending: bool = True
    tool_approval_pending: bool = True
    gesture_active: bool = True


@dataclass(frozen=True)
class GroqDesktopDecision:
    candidate: bool
    reason: str
    # Always True: this module cannot authorize a cloud request.
    preflight_only: bool = True


def evaluate_groq_desktop_preflight(snapshot: GroqDesktopSnapshot) -> GroqDesktopDecision:
    """Only fixed reason codes, never a token, prompt or action grant.

    ``off`` is permitted even while voice/gesture/tool flow is busy, so an
    authenticated owner UI can revoke cloud preference immediately. The UI
    owner must independently perform that revocation; this returns no effect.
    """
    def deny(reason: str) -> GroqDesktopDecision:
        return GroqDesktopDecision(False, reason)

    if type(snapshot) is not GroqDesktopSnapshot:
        return deny("invalid_snapshot")
    if snapshot.action not in ("on", "off", "status"):
        return deny("unsupported_action")
    if (snapshot.owner_ui_click is not True
            or snapshot.connected_managed_session is not True):
        return deny("trusted_ui_required")
    if snapshot.action in ("off", "status"):
        return GroqDesktopDecision(True, "owner_read_or_revoke_candidate")
    if snapshot.explicit_confirmation is not True:
        return deny("fresh_confirmation_required")
    if snapshot.feature_enabled is not True:
        return deny("feature_disabled")
    if snapshot.character != "capri" or snapshot.interaction_mode != "companion":
        return deny("companion_mode_required")
    if snapshot.voice_phase != "idle" or snapshot.request_pending is not False:
        return deny("session_busy")
    if snapshot.tool_approval_pending is not False or snapshot.gesture_active is not False:
        return deny("interruption_guard")
    return GroqDesktopDecision(True, "owner_optin_candidate_only")
