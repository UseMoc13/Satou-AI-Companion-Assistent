"""E5e-a: bounded Natural Response Orchestration *policy*, no event runner.

No timers, threads, RNG calls, camera/screen access, microphone, model,
provider, Piper, audio playback, filesystem, or persistence. This module
only returns opaque **intent metadata** for a future user-approved UI.
A plan is never proof that feedback was delivered or content was generated.
"""
from __future__ import annotations

from dataclasses import dataclass

LATENCY_MODES = frozenset(("off", "silent", "adaptive", "companion"))
EVENT_MODES = frozenset(("off", "ambient", "balanced", "playful"))
MIN_FEEDBACK_MS = 2000
MAX_FEEDBACK_MS = 8000
MIN_EVENT_COOLDOWN_MIN = 10
MAX_EVENT_COOLDOWN_MIN = 60
MIN_IDLE_MS = 60_000


class NROPolicyError(ValueError):
    """An invalid or potentially intrusive NRO configuration or preview."""


@dataclass(frozen=True)
class NROConfig:
    latency_mode: str = "off"
    feedback_after_ms: int = 3000
    voice_feedback: bool = False
    event_mode: str = "off"
    proactive_voice: bool = False
    event_cooldown_min: int = 20
    do_not_disturb: bool = True

    def __post_init__(self) -> None:
        if type(self.latency_mode) is not str or self.latency_mode not in LATENCY_MODES:
            raise NROPolicyError("Mode latency NRO tidak dikenal.")
        if type(self.event_mode) is not str or self.event_mode not in EVENT_MODES:
            raise NROPolicyError("Mode event NRO tidak dikenal.")
        if (type(self.feedback_after_ms) is not int or
                not MIN_FEEDBACK_MS <= self.feedback_after_ms <= MAX_FEEDBACK_MS):
            raise NROPolicyError("Ambang feedback NRO harus 2000-8000 ms.")
        if (type(self.event_cooldown_min) is not int or
                not MIN_EVENT_COOLDOWN_MIN <= self.event_cooldown_min <= MAX_EVENT_COOLDOWN_MIN):
            raise NROPolicyError("Cooldown event NRO harus 10-60 menit.")
        for name in ("voice_feedback", "proactive_voice", "do_not_disturb"):
            if type(getattr(self, name)) is not bool:
                raise NROPolicyError("Flag NRO harus boolean eksplisit.")


@dataclass(frozen=True)
class NROPlan:
    kind: str  # none | visual_feedback | voice_ack | visual_event | voice_event
    reason: str  # fixed allowlisted policy code; never source/user content
    channel: str  # none | visual | voice


class NROPolicy:
    """RAM-only policy + read-only simulations; not an autonomous scheduler."""

    def __init__(self, config: NROConfig) -> None:
        if type(config) is not NROConfig:
            raise NROPolicyError("Konfigurasi NRO harus valid.")
        self.config = config
        # Metadata only. Updated ONLY after an actual future UI delivery.
        self._last_event_ms: int | None = None

    @classmethod
    def from_settings(cls, settings: object) -> "NROPolicy":
        return cls(NROConfig(
            latency_mode=getattr(settings, "nro_latency_mode", "off"),
            feedback_after_ms=getattr(settings, "nro_feedback_after_ms", 3000),
            voice_feedback=getattr(settings, "nro_voice_feedback", False),
            event_mode=getattr(settings, "nro_event_mode", "off"),
            proactive_voice=getattr(settings, "nro_proactive_voice", False),
            event_cooldown_min=getattr(settings, "nro_event_cooldown_min", 20),
            do_not_disturb=getattr(settings, "nro_do_not_disturb", True),
        ))

    @property
    def enabled(self) -> bool:
        return self.config.latency_mode != "off" or self.config.event_mode != "off"

    def reset(self) -> None:
        self._last_event_ms = None

    def status_lines(self) -> tuple[str, ...]:
        c = self.config
        return (
            "[Satou] E5e-a Natural Response Orchestration: "
            + ("policy ON (tanpa eksekutor)." if self.enabled else "OFF (default)."),
            f"  Latency={c.latency_mode}; ambang={c.feedback_after_ms}ms; "
            f"voice_feedback={'allowed' if c.voice_feedback else 'OFF'}.",
            f"  Event={c.event_mode}; proactive_voice="
            f"{'allowed' if c.proactive_voice else 'OFF'}; "
            f"cooldown={c.event_cooldown_min}min; "
            f"DND={'ON' if c.do_not_disturb else 'OFF'}.",
            "  Hanya evaluasi kebijakan RAM: BELUM ada scheduler, avatar, "
            "suara proaktif, atau playback.",
            "  /nro-preview hanya simulasi; tidak mengakses model, "
            "TTS, kamera, layar, jaringan, atau data pribadi.",
        )

    def loading_preview(self, *, elapsed_ms: int, context: str,
                        first_token: bool = False, user_speaking: bool = False,
                        cancelled: bool = False) -> NROPlan:
        """Dry decision only: never emits text or starts audio."""
        if type(elapsed_ms) is not int or not 0 <= elapsed_ms <= 600_000:
            raise NROPolicyError("Durasi loading tidak valid.")
        if type(context) is not str or context not in ("work", "casual"):
            raise NROPolicyError("Konteks preview tidak dikenal.")
        if any(type(x) is not bool for x in (first_token, user_speaking, cancelled)):
            raise NROPolicyError("Status interaksi harus boolean.")
        c = self.config
        if c.latency_mode == "off":
            return NROPlan("none", "latency_off", "none")
        if cancelled or user_speaking:
            return NROPlan("none", "interrupted", "none")
        if first_token:
            return NROPlan("none", "main_stream_priority", "none")
        if elapsed_ms < c.feedback_after_ms:
            return NROPlan("none", "too_early", "none")
        # Work is deliberately *never* given a speculative spoken filler.
        if (c.latency_mode == "companion" and context == "casual" and
                c.voice_feedback and not c.do_not_disturb):
            return NROPlan("voice_ack", "casual_opt_in", "voice")
        return NROPlan("visual_feedback", "quiet_progress", "visual")

    def event_preview(self, *, idle_ms: int, activity: str,
                      user_present: bool, request_pending: bool,
                      user_speaking: bool, visual_available: bool,
                      now_ms: int, roll: float) -> NROPlan:
        """Dry event offer; caller MUST establish explicit trusted idle signal.

        The preview never updates cooldown; a scheduler/avatar is NOT added.
        """
        if (type(idle_ms) is not int or not 0 <= idle_ms <= 86_400_000
                or type(now_ms) is not int or not 0 <= now_ms <= 9_000_000_000_000):
            raise NROPolicyError("Waktu NRO tidak valid.")
        if type(activity) is not str or activity not in ("idle", "focused", "unknown"):
            raise NROPolicyError("Aktivitas NRO tidak dikenal.")
        if (any(type(x) is not bool for x in (
                user_present, request_pending, user_speaking, visual_available))
                or type(roll) is not float or not 0 <= roll < 1):
            raise NROPolicyError("Input simulasi event NRO tidak valid.")
        c = self.config
        if c.event_mode == "off":
            return NROPlan("none", "event_off", "none")
        if c.do_not_disturb:
            return NROPlan("none", "do_not_disturb", "none")
        if (activity != "idle" or idle_ms < MIN_IDLE_MS or
                not user_present or request_pending or user_speaking):
            return NROPlan("none", "not_verified_idle", "none")
        if self._last_event_ms is not None:
            difference = now_ms - self._last_event_ms
            if difference < 0:
                return NROPlan("none", "clock_rollback", "none")
            if difference < c.event_cooldown_min * 60_000:
                return NROPlan("none", "cooldown", "none")
        # A *future* scheduler may draw a random number; phase E5e-a
        # requires the caller to supply it explicitly for testing.
        visual_threshold = {
            "ambient": 0.25, "balanced": 0.20, "playful": 0.30,
        }[c.event_mode]
        voice_threshold = {
            "ambient": 0.25, "balanced": 0.23, "playful": 0.38,
        }[c.event_mode]
        if roll < visual_threshold and visual_available:
            return NROPlan("visual_event", "eligible_visual", "visual")
        if (roll < voice_threshold and c.proactive_voice and
                c.event_mode in ("balanced", "playful")):
            return NROPlan("voice_event", "eligible_voice_opt_in", "voice")
        return NROPlan("none", "chance_or_capability", "none")

    def record_delivered(self, plan: NROPlan, *, now_ms: int) -> None:
        """For a future *actual* delivery callback; preview never calls it."""
        if (type(plan) is not NROPlan or
                plan.kind not in ("visual_event", "voice_event") or
                type(now_ms) is not int or not 0 <= now_ms <= 9_000_000_000_000):
            raise NROPolicyError("Catatan delivery NRO tidak valid.")
        if self._last_event_ms is not None and now_ms < self._last_event_ms:
            raise NROPolicyError("Jam event bergerak mundur.")
        self._last_event_ms = now_ms
