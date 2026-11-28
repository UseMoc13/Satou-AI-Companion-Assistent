"""G23.3w: privacy-safe, fixed-schema gesture input decision pulse.

Samples existing gate decisions only; no camera, landmarks, coordinates,
window/app identities, raw error strings, audio, OS input or cloud use.
"""
from __future__ import annotations
from satou.control.gesture_mapping_profile_g193 import POSE_IDS

_ALLOWED_POSES = POSE_IDS | frozenset(("NEUTRAL", "MOVE", "SCROLL", "LEFT_CLICK", "RIGHT_CLICK", "neutral_none"))
_NO_HAND = frozenset(("no_hand_no_interaction",))
_NEUTRAL = frozenset(("open_palm_cursor_frozen",))
_DISABLED = frozenset(("mapping_pose_disabled",))
_TRACKING = frozenset(("tracking_gap",))
_WAITING = frozenset((
    "mapped_requires_neutral", "requires_neutral", "requires_new_neutral",
    "mapped_requires_new_neutral", "mapped_navigation_rearm",
    "mapped_trigger_first", "mapped_navigation_target_unavailable"))
_DENIED = frozenset(("cursor_output_blocked", "cursor_output_constrained",
                       "external_pointer_handoff"))
_MOVING = frozenset(("mapped_cursor_only", "cursor_only_no_action"))
_RATES = frozenset(("mapped_action_rate_limit", "mapped_scroll_rate_limit",
                    "mapped_drag_rate_limit"))
_DWELL = frozenset(("mapped_pose_dwell", "mapped_hover_settle",
                    "mapped_cooldown", "pose_dwell", "mapped_action_dwell",
                    "mapped_scroll_dwell", "scroll_pose_dwell"))


def gate_outcome(reason: str, state: str) -> str:
    if type(reason) is not str or type(state) is not str:
        return "other"
    for label, reasons in (
        ("no_hand", _NO_HAND), ("neutral", _NEUTRAL),
        ("disabled", _DISABLED), ("tracking", _TRACKING),
        ("rearm", _WAITING), ("blocked", _DENIED),
        ("moving", _MOVING), ("rate", _RATES),
        ("dwell", _DWELL)):
        if reason in reasons:
            return label
    if state in ("triggered", "holding", "scrolling", "dragging"):
        return "action"
    return "other"


def mapping_mode(mapping, pose: str) -> str:
    if mapping is None:
        return "legacy"
    if type(pose) is not str or pose not in POSE_IDS:
        return "none"
    row = mapping.for_pose(pose)
    if row is None or not row.enabled:
        return "off"
    if row.action == "capri_status_ping":
        return "local"
    if row.action == "cursor_move":
        return "move" if row.move_cursor else "off"
    if row.action in ("none", "pause_release"):
        return "pause"
    if row.action in ("scroll_up", "scroll_down", "scroll_universal"):
        return "scroll"
    if row.action in ("forward", "backward"):
        return "nav"
    if row.action == "drag":
        return "drag"
    if row.action in ("left_hold", "right_hold"):
        return "hold"
    if row.action in ("left_click", "right_click", "middle_click"):
        return "click"
    return "none"


def gate_pulse(pose, reason, state, ready, rearm, moves, mapping, *,
               observed_pose=None, handoff_suppressed=False,
               local_suppressed=False) -> str:
    # During external-pointer rearm the input gate deliberately receives
    # "no hand" for non-Open-Palm poses. Report the sanitized REAL camera
    # classification and a dedicated handoff reason, not a false
    # "no_hand" / "pause" diagnosis. STATUS ONLY: never changes authority.
    in_handoff = handoff_suppressed is True and rearm is True
    in_local = local_suppressed is True and not in_handoff
    reported_pose = observed_pose if (in_handoff or in_local) else pose
    safe_pose = (reported_pose if type(reported_pose) is str and
                 reported_pose in _ALLOWED_POSES else "neutral_none")
    safe_mode = mapping_mode(mapping, safe_pose)
    safe_gate = ("handoff" if in_handoff else
                 "local" if in_local else gate_outcome(reason, state))
    flag_ready = "1" if ready is True else "0"
    flag_rearm = "1" if rearm is True else "0"
    safe_moves = moves if type(moves) is int and 0 <= moves <= 9999999 else 0
    return (f"[C16-G23W] pose={safe_pose} mode={safe_mode} "
            f"gate={safe_gate} ready={flag_ready} rearm={flag_rearm} "
            f"moves={safe_moves}")
