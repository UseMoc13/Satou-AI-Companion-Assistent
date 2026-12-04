"""G24.5b local-only cosmetic feedback for an already-consented gesture gate.

Pure fixed-vocabulary projection of the actual decision, NOT a second gate.
Does not inspect camera, screen, coordinates, files, microphone or input state.
"""
from __future__ import annotations

KINDS = ("clear", "rearm", "hold", "cooldown", "rate", "handoff")
ACTIVE_MODES = frozenset(("click", "scroll", "drag", "hold",
                          "keyboard", "nav", "move"))
_RATE = frozenset(("mapped_action_rate_limit", "mapped_drag_rate_limit",
                   "mapped_scroll_rate_limit"))
_REARM = frozenset(("mapped_auto_rearm_wait",
                    "mapped_requires_neutral", "mapped_requires_new_neutral",
                    "mapped_navigation_rearm", "mapped_trigger_first"))
_HOLD = frozenset(("mapped_pose_dwell", "mapped_action_dwell",
                   "mapped_pose_blip_guard",
                   "mapped_keyboard_dwell", "mapped_hover_settle",
                   "mapped_scroll_dwell", "mapped_scroll_idle"))
_HANDOFF = frozenset(("external_pointer_handoff",
                      "cursor_output_blocked", "cursor_output_constrained"))
_LIMITS = frozenset(("hold_safety_limit", "drag_safety_limit",
                     "scroll_hold_cap", "scroll_session_cap"))


def state_for_decision(reason, mode, *, handoff=False):
    """Return only visual state; never infer rate from a full-but-idle quota."""
    if type(reason) is not str or type(mode) is not str or type(handoff) is not bool:
        return "clear"
    if mode not in ACTIVE_MODES:
        return "clear"
    if handoff or reason in _HANDOFF:
        return "handoff"
    if reason in _RATE:
        return "rate"
    if reason == "mapped_cooldown":
        return "cooldown"
    if reason in _REARM or reason in _LIMITS:
        return "rearm"
    if reason in _HOLD:
        return "hold"
    return "clear"


class StateFeedbackPulse:
    """One change, then <= 1 reminder per 900ms while still blocked.

    Short transient states are suppressed until 180ms; status 'clear'
    immediately removes a previous cue. No unbounded per-frame printing.
    """

    def __init__(self):
        self.candidate = "clear"
        self.since = 0
        self.sent = "clear"
        self.last_sent = -900

    def update(self, state, now_ms):
        if state not in KINDS or type(state) is not str or type(now_ms) is not int or now_ms < 0:
            return None
        if now_ms < self.since or now_ms < self.last_sent:
            return None
        if state != self.candidate:
            self.candidate = state
            self.since = now_ms
        if state == "clear":
            if self.sent != "clear":
                self.sent = "clear"
                self.last_sent = now_ms
                return "[C16-G245B] state=clear"
            return None
        if state != "rate" and now_ms - self.since < 180:
            return None
        if state != self.sent or now_ms - self.last_sent >= 900:
            self.sent = state
            self.last_sent = now_ms
            return "[C16-G245B] state=" + state
        return None
