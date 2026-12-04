"""C16-G18.1: local, READ-ONLY extended hand pose catalog.

No OpenCV, camera, network, voice, process control, Windows cursor, mouse or
keyboard APIs are imported. Output is a *candidate label*, NEVER an action.
G14/G15 input dispatcher remains authoritative and unchanged until a
separately consented G19-G21 mapping/action integration passes native QA.
"""
from __future__ import annotations

import math
from types import MappingProxyType

from satou.control.gesture_finger_states_g12 import FingerPattern
from satou.control.gesture_palm_deadzone_g141 import palm_geometry

# Fixed registry: external/untrusted strings cannot become tool commands.
POSE_LABELS = MappingProxyType({
    "neutral_none": "Tidak terdeteksi / ambigu",
    "cursor_only": "Cursor saja / pose lain",
    "fist": "Kepalan",
    "thumb_index": "Jempol + telunjuk",
    "peace": "Dua jari",
    "open_palm": "Telapak terbuka / lepas",
    "index_only": "Telunjuk",
    "thumb_only": "Jempol",
    "ring_only": "Jari manis",
    "shaka": "Shaka",
    "ok": "OK",
    "horns": "Tanduk",
    "ily": "I love you",
    # G21.3: four disjoint 5-bit patterns; none overlap the older poses.
    "middle_only": "Jari tengah saja",
    "pinky_only": "Jari kelingking saja",
    "thumb_index_middle": "Jempol + telunjuk + tengah",
    "index_middle_ring": "Telunjuk + tengah + manis",
})

# Historical G14 ids retain their semantics. Unknown valid combinations are
# harmless cursor-only *candidates*, not a privileged OS action.
_STATES = MappingProxyType({
    (False, False, False, False, False): "fist",
    (True, True, False, False, False): "thumb_index",
    (False, True, True, False, False): "peace",
    (True, True, True, True, True): "open_palm",
    (False, True, False, False, False): "index_only",
    (True, False, False, False, False): "thumb_only",
    (False, False, False, True, False): "ring_only",
    (False, False, True, False, False): "middle_only",
    (False, False, False, False, True): "pinky_only",
    (True, True, True, False, False): "thumb_index_middle",
    (False, True, True, True, False): "index_middle_ring",
    (True, False, False, False, True): "shaka",
    (False, True, False, False, True): "horns",
    (True, True, False, False, True): "ily",
})

# Palm-size normalized fingertip contact, not arbitrary pixels.
_OK_CONTACT_SPANS = 0.18
_MAX_FRAME_GAP_MS = 250
_STABLE_MS = 150


def _safe_pattern(pattern: FingerPattern | None):
    if not isinstance(pattern, FingerPattern):
        return None
    states = pattern.states
    if (not isinstance(states, tuple) or len(states) != 5
            or any(type(state) is not bool for state in states)
            or type(pattern.count) is not int
            or pattern.count != sum(states)):
        return None
    return states


def recognize_pose(hand, pattern: FingerPattern | None) -> str:
    """A single-frame pose *candidate*. Never authorizes an input action.

    The OK handshape requires thumb/index contact AND other three fingers
    extended. Contact on the old thumb+index pose is explicitly ambiguous to
    avoid a future click being mistaken for OK/pinch. Lost or malformed
    landmarks and unknown finger states fail closed to neutral_none.
    """
    geom = palm_geometry(hand)
    states = _safe_pattern(pattern)
    if geom is None or states is None:
        return "neutral_none"
    _, _, span = geom
    tip_gap = math.hypot(hand[4].x - hand[8].x,
                         hand[4].y - hand[8].y) / span
    contact = tip_gap <= _OK_CONTACT_SPANS

    if contact and states[:2] == (False, False) and states[2:] == (
            True, True, True):
        return "ok"
    if contact and states == (True, True, False, False, False):
        return "neutral_none"
    return _STATES.get(states, "cursor_only")


class StablePoseRecognizer:
    """Synthetic-only dwell/hysteresis gate for candidate pose labels.

    A new pose requires at least two frames and 150 ms continuity.
    Missing/ambiguous hand is immediate neutral_none (release intent).
    Open palm is also immediate because it is a protected release pose.
    Backward timestamps or a >250 ms frame gap reset pending candidates.
    Neither this class nor its outputs are wired into real desktop input.
    """

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._last_ms: int | None = None
        self._candidate: str | None = None
        self._started_ms: int | None = None
        self._samples = 0

    def observe(self, hand, pattern: FingerPattern | None, now_ms: int) -> str:
        if type(now_ms) is not int or now_ms < 0:
            self.reset()
            return "neutral_none"
        if self._last_ms is not None and (
                now_ms <= self._last_ms
                or now_ms - self._last_ms > _MAX_FRAME_GAP_MS):
            self.reset()
        self._last_ms = now_ms
        candidate = recognize_pose(hand, pattern)
        if candidate == "neutral_none":
            self._candidate = None
            self._started_ms = None
            self._samples = 0
            return "neutral_none"
        if candidate == "open_palm":
            self._candidate = None
            self._started_ms = None
            self._samples = 0
            return "open_palm"
        if candidate != self._candidate:
            self._candidate = candidate
            self._started_ms = now_ms
            self._samples = 1
            return "neutral_none"
        self._samples += 1
        if (self._samples >= 2 and self._started_ms is not None
                and now_ms - self._started_ms >= _STABLE_MS):
            return candidate
        return "neutral_none"
