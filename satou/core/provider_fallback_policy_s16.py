"""S16-A3 offline fallback policy; no network, Ollama execution or GUI changes.

A2 is the sole origin/consent gate. A3 cannot turn private sources into
cloud requests. This models single-attempt cloud failures and local-only
cooldowns for future opt-in runtime integration; it is NOT the live router.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math

from satou.core.provider_privacy_contract_s16 import (
    Destination, RoutingDecision,
)


class Failure(str, Enum):
    RATE_LIMITED = "rate_limited"
    NETWORK_UNAVAILABLE = "network_unavailable"
    TIMEOUT = "timeout"
    SERVICE_UNAVAILABLE = "service_unavailable"
    AUTHENTICATION_FAILED = "authentication_failed"
    ACCOUNT_FORBIDDEN = "model_or_account_forbidden"
    MISSING_API_KEY = "missing_api_key"
    INVALID_RESPONSE = "invalid_response"
    REQUEST_FAILED = "request_failed"


# Deliberately no automatic retries. A broken credential must never enter a
# network request loop; transient failures use monotonic-clock cooldowns.
_COOLDOWN_SECONDS = {
    Failure.RATE_LIMITED: 120,
    Failure.NETWORK_UNAVAILABLE: 45,
    Failure.TIMEOUT: 45,
    Failure.SERVICE_UNAVAILABLE: 90,
    Failure.AUTHENTICATION_FAILED: 3600,
    Failure.ACCOUNT_FORBIDDEN: 3600,
    Failure.MISSING_API_KEY: 3600,
    Failure.INVALID_RESPONSE: 90,
    Failure.REQUEST_FAILED: 90,
}


@dataclass(frozen=True)
class FallbackState:
    cooldown_until: float = 0.0
    last_failure: Failure | None = None
    failure_count: int = 0

    def __post_init__(self):
        if (type(self.cooldown_until) not in (int, float)
                or not math.isfinite(self.cooldown_until)
                or self.cooldown_until < 0):
            raise ValueError("Invalid monotonic cooldown")
        if self.last_failure is not None and not isinstance(self.last_failure, Failure):
            raise TypeError("Unexpected cloud failure")
        if type(self.failure_count) is not int or self.failure_count < 0:
            raise ValueError("Invalid failure count")


@dataclass(frozen=True)
class FallbackPlan:
    destination: Destination
    reason: str
    cloud_payload: str | None
    state: FallbackState
    # No request or data is ever sent by this module.
    cloud_attempts_allowed: int = 0

    def __post_init__(self):
        if self.destination is Destination.LOCAL_QWEN and self.cloud_payload is not None:
            raise ValueError("Local plan must never carry a cloud payload")
        if self.cloud_attempts_allowed not in (0, 1):
            raise ValueError("At most one cloud attempt")


def _clock(now: float) -> float:
    if type(now) not in (int, float) or not math.isfinite(now) or now < 0:
        raise ValueError("Expected nonnegative monotonic seconds")
    return float(now)


def select_plan(decision: RoutingDecision, state: FallbackState, *, now: float,
                api_key_present: bool = False) -> FallbackPlan:
    """Plan next route from a previously authorized A2 decision.

    'api_key_present' is only boolean metadata. Never read an actual key.
    The missing-key path is local and does not mark an attempted request.
    """
    if not isinstance(decision, RoutingDecision) or not isinstance(state, FallbackState):
        raise TypeError("Trusted policy objects required")
    moment = _clock(now)
    if decision.destination is not Destination.CLOUD_GROQ:
        return FallbackPlan(Destination.LOCAL_QWEN, "private_or_local_source",
                            None, state)
    # Never accept a fabricated cloud destination: recheck exact A2 payload
    # before even creating a potential cloud plan.
    from satou.core.provider_privacy_contract_s16 import synthetic_preview_messages
    synthetic_preview_messages(decision)
    if api_key_present is not True:
        return FallbackPlan(Destination.LOCAL_QWEN, "no_api_key", None, state)
    if moment < state.cooldown_until:
        return FallbackPlan(Destination.LOCAL_QWEN, "cooldown", None, state)
    return FallbackPlan(Destination.CLOUD_GROQ, "synthetic_preview_only",
                        decision.cloud_payload, state, 1)


def record_failure(plan: FallbackPlan, category: Failure, *, now: float) -> FallbackPlan:
    """Cloud failed; clear payload immediately and route a new local plan.

    The caller must not replay, re-upload, store the failed payload, or add
    local fallback answer to any cloud conversation history.
    """
    if (not isinstance(plan, FallbackPlan)
            or plan.destination is not Destination.CLOUD_GROQ
            or plan.cloud_attempts_allowed != 1):
        raise PermissionError("Only an authorized cloud attempt may fail over")
    if not isinstance(category, Failure):
        raise TypeError("Known failure category required")
    moment = _clock(now)
    current = plan.state
    next_state = FallbackState(
        cooldown_until=max(current.cooldown_until,
                           moment + _COOLDOWN_SECONDS[category]),
        last_failure=category,
        failure_count=min(10_000, current.failure_count + 1),
    )
    return FallbackPlan(Destination.LOCAL_QWEN, category.value,
                        None, next_state)


def record_success(plan: FallbackPlan) -> FallbackState:
    """Clear a successful synthetic preview's transient failure state."""
    if not isinstance(plan, FallbackPlan) or plan.destination is not Destination.CLOUD_GROQ:
        raise PermissionError("No authorized cloud preview result")
    return FallbackState()


def fallback_status_lines() -> tuple[str, ...]:
    """No environment reads, requests, key values or user text."""
    return (
        "[S16-A3] Fallback policy OFFLINE: kontrak siap diaudit, bukan runtime aktif.",
        "[S16-A3] Tanpa GROQ_API_KEY -> keputusan lokal; tidak ada request.",
        "[S16-A3] 429/timeout/network/5xx/401 -> cooldown + Qwen lokal (rencana).",
        "[S16-A3] Maksimal 1 percobaan cloud sintetis; tidak retry otomatis.",
        "[S16-A3] Voice/chat nyata, tool, file, screen, memori: cloud DILARANG.",
        "[S16-A3] Integrasi provider, UI, dan pengukuran live ditunda ke tahap terpisah.",
    )
