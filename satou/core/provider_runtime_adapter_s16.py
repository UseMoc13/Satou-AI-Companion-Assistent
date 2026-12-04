"""S16-A4 guarded *injected* runtime adapter; disconnected from production.

A2 determines origin/consent, A3 determines one-attempt/cooldown policy.
A4 does not create HTTP clients or consult environment variables. Both local
and cloud transport callbacks must be explicitly supplied by a caller.
Never invoke this from a model-produced command or the existing voice UI.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from satou.core.cloud_privacy_gateway_h39 import FIXTURE
from satou.core.provider_privacy_contract_s16 import (
    RoutingRequest, Destination, decide, synthetic_preview_messages,
)
from satou.core.provider_fallback_policy_s16 import (
    Failure, FallbackState, select_plan, record_failure, record_success,
)
from satou.providers.groq_preview_h39 import GroqPreviewError

LOCAL_MODEL = "qwen3.5:4b-q4_K_M"


@dataclass(frozen=True)
class RuntimeOutcome:
    answer: str
    provider: str
    state: FallbackState
    failure: str = ""


def _validated_answer(response: object) -> str:
    if type(response) is not str or not response.strip() or len(response) > 4000:
        raise ValueError("Invalid provider response")
    return response.strip()


def simulate_turn(request: RoutingRequest, *, local: Callable[[str, str], str],
                  cloud: Callable[[tuple[dict, ...]], str],
                  state: FallbackState | None = None,
                  synthetic_preview: bool = False,
                  api_key_present: bool = False,
                  now: float = 0) -> RuntimeOutcome:
    """Execute only injected transports, after a fresh A2/A3 route check.

    This API is test/harness-only. A future owner-approved runtime adapter
    must authenticate provenance at each UI entry and explicitly grant access.
    On failure the only fallback text sent local is the supplied request,
    never cloud history, provider error messages, or tool/memory contents.
    """
    if not callable(local) or not callable(cloud):
        raise TypeError("Both transports must be injected")
    prior = FallbackState() if state is None else state
    decision = decide(request, synthetic_preview=synthetic_preview)
    plan = select_plan(decision, prior, now=now,
                       api_key_present=api_key_present)
    if plan.destination is Destination.LOCAL_QWEN:
        return RuntimeOutcome(
            _validated_answer(local(request.text, LOCAL_MODEL)),
            "qwen-local-" + plan.reason, plan.state,
        )

    # Even an injected cloud transport only receives exact synthetic data.
    payload = synthetic_preview_messages(decision)
    if (plan.cloud_attempts_allowed != 1 or plan.cloud_payload != FIXTURE):
        raise PermissionError("Unexpected cloud plan")
    try:
        response = _validated_answer(cloud(payload))
    except GroqPreviewError as exc:
        try:
            failure = Failure(exc.category)
        except ValueError:
            failure = Failure.REQUEST_FAILED
    except (TimeoutError, ConnectionError, OSError):
        failure = Failure.NETWORK_UNAVAILABLE
    except ValueError:
        failure = Failure.INVALID_RESPONSE
    else:
        return RuntimeOutcome(response, "groq-synthetic-mock",
                              record_success(plan))
    fallback = record_failure(plan, failure, now=now)
    return RuntimeOutcome(
        _validated_answer(local(request.text, LOCAL_MODEL)),
        "qwen-local-" + fallback.reason,
        fallback.state, failure.value,
    )


def runtime_status_lines() -> tuple[str, ...]:
    """Constant diagnostics, no secrets or provider calls."""
    return (
        "[S16-A4] Mocked runtime adapter: tersedia, BELUM DIHUBUNGKAN ke chat/voice.",
        "[S16-A4] Transport lokal/cloud wajib di-inject; tidak membaca API key.",
        "[S16-A4] Satou/Capri input nyata tetap lokal; cloud hanya fixture sintetis.",
        "[S16-A4] Jika mock Groq gagal: sekali fallback Qwen + cooldown; tanpa retry.",
        "[S16-A4] Model produksi gemma3:4b tetap tidak diubah.",
    )
