"""Opt-in Gemini text calls, restricted to models with a documented free API tier.

This allowlist is an application safeguard, NOT a billing-tier verification:
only an unbilled/free-tier Google API project can guarantee no paid API use.
Do not automatically dispatch private dialogue, stored memory or tools to cloud.
"""
from __future__ import annotations

FREE_TIER_TEXT_MODELS = frozenset({
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash-lite",
})

TRANSIENT_HTTP_CODES = frozenset({429, 500, 502, 503, 504})
TRANSIENT_EXCEPTION_NAMES = frozenset({
    "ConnectError", "ConnectTimeout", "ReadTimeout", "WriteTimeout",
    "PoolTimeout", "RemoteProtocolError", "ConnectionError",
    "TimeoutError", "ServiceUnavailableError",
})


def validate_cloud_request(settings) -> None:
    """Fail closed before constructing/sending the Gemini API request."""
    if not getattr(settings, "enable_cloud", False):
        raise ValueError("Cloud nonaktif. Set SATOU_ENABLE_CLOUD=true untuk !cloud.")
    if not getattr(settings, "gemini_key", ""):
        raise ValueError("GEMINI_API_KEY belum disetel; tidak mengirim data.")
    if not getattr(settings, "gemini_free_only", True):
        raise ValueError("Mode Gemini berbayar tidak didukung; aktifkan SATOU_GEMINI_FREE_ONLY=true.")
    if not getattr(settings, "gemini_free_project_confirmed", False):
        raise ValueError("Konfirmasikan proyek Gemini Free Tier tanpa billing berbayar di Google AI Studio; "
                         "set SATOU_GEMINI_FREE_PROJECT_CONFIRMED=true setelah memeriksa.")
    if getattr(settings, "gemini_model", "") not in FREE_TIER_TEXT_MODELS:
        raise ValueError("Model Gemini tidak ada di allowlist Free Tier Satou; permintaan cloud ditolak.")


def is_transient_cloud_error(exc: Exception) -> bool:
    """Only quota, server and network failures qualify for local fallback.

    Authentication errors, invalid API keys, model access restrictions and
    request validation failures remain explicit errors instead of being
    silently hidden by fallback.
    """
    for value in (
        getattr(exc, "code", None),
        getattr(exc, "status_code", None),
        getattr(getattr(exc, "response", None), "status_code", None),
    ):
        try:
            if int(value) in TRANSIENT_HTTP_CODES:
                return True
        except (TypeError, ValueError, OverflowError):
            pass
    return (isinstance(exc, (TimeoutError, ConnectionError))
            or type(exc).__name__ in TRANSIENT_EXCEPTION_NAMES)


def cloud_backoff_seconds(exc: Exception) -> float:
    """Bound retries by using a fixed session-local cooldown."""
    try:
        code = int(getattr(exc, "code", None))
    except (TypeError, ValueError, OverflowError):
        code = None
    return 60.0 if code == 429 else 30.0
