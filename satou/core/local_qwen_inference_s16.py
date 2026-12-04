"""S16-A6: explicit one-shot local Qwen inference diagnostics.

This module is NOT part of production Assistant.reply, avatar, voice or
Groq routing. It sends a fixed synthetic prompt only to verified loopback
Ollama and never includes conversation history, memory, files, or tools.
"""
from __future__ import annotations

from dataclasses import dataclass
from time import monotonic
from typing import Callable

from satou.core.dual_mode_readiness_s16 import SATOU_TARGET
from satou.core.local_qwen_health_s16 import probe_local_qwen, validate_local_endpoint
from satou.providers.ollama import Ollama

_PROMPT = "Jawab hanya dengan kata SIAP."
_MAX_SECONDS = 35
_CTX = 2048
_TOKENS = 32


@dataclass(frozen=True)
class InferenceResult:
    status: str
    seconds: float | None = None
    answer_received: bool = False

    def __post_init__(self) -> None:
        if self.status not in {
            "ready", "model_missing", "unreachable", "invalid_endpoint",
            "invalid_response", "generation_failed", "empty_response",
        }:
            raise ValueError("Invalid public status")
        if self.seconds is not None and (not isinstance(self.seconds, (int, float))
                                         or self.seconds < 0 or self.seconds > 3600):
            raise ValueError("Invalid elapsed time")


def validate_response(answer: object) -> bool:
    """Proof of a nonempty bounded local response, not linguistic grading."""
    return (type(answer) is str and 0 < len(answer.strip()) <= 1000
            and not any(ord(ch) < 32 and ch not in "\n\t" for ch in answer))


def run_local_inference(url: str, *, fetch_tags=None,
                        chat: Callable[..., str] | None = None,
                        clock: Callable[[], float] = monotonic) -> InferenceResult:
    """At most one chat call after a successful model-list check.

    Dependency injection is used for offline tests only. Live CLI dispatch
    does not accept an arbitrary user prompt or transport destination.
    """
    try:
        endpoint = validate_local_endpoint(url)
    except (TypeError, ValueError):
        return InferenceResult("invalid_endpoint")
    health = probe_local_qwen(endpoint, fetch=fetch_tags)
    if health.status != "ready":
        return InferenceResult(health.status)
    if chat is None:
        # Own short-timeout local client; no network proxy or remote endpoint.
        client = Ollama(endpoint, timeout=_MAX_SECONDS)
        chat = client.chat
    start = clock()
    try:
        answer = chat(
            SATOU_TARGET,
            [{"role": "user", "content": _PROMPT}],
            num_ctx=_CTX, max_tokens=_TOKENS, keep_alive="30m",
        )
        seconds = max(0.0, clock() - start)
    except Exception:
        # Never print exception bodies, which may contain URLs, raw prompts,
        # host state or arbitrary server responses.
        return InferenceResult("generation_failed")
    if not validate_response(answer):
        return InferenceResult("empty_response", round(min(seconds, 3600), 3))
    return InferenceResult("ready", round(min(seconds, 3600), 3), True)


def safe_inference_report(result: InferenceResult) -> tuple[str, ...]:
    if not isinstance(result, InferenceResult):
        raise TypeError("InferenceResult required")
    elapsed = (f"{result.seconds:.2f}s" if result.seconds is not None
               else "tidak tersedia")
    return (
        "[S16-A6] Uji Qwen lokal: satu prompt sintetis; tidak menyentuh Groq/memori/tools.",
        f"[S16-A6] Status: {result.status} | respons diterima: "
        f"{'ya' if result.answer_received else 'tidak'} | durasi: {elapsed}.",
        "[S16-A6] Ini bukan pergantian model produksi; Gemma tetap default.",
    )
