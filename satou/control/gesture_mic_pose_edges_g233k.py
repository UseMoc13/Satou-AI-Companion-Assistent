"""G23.3k bounded pose-to-mic edge detector; no audio or OS calls."""
from __future__ import annotations

POSES = frozenset({
    "pinky_only", "ring_only", "middle_only", "thumb_only", "shaka",
    "index_only", "fist", "thumb_index", "peace", "ok", "horns", "ily",
    "thumb_index_middle", "index_middle_ring",
})


class HoldToTalkPoseEdges:
    def __init__(self, pose, *, dwell_ms=300, grace_ms=120,
                 max_capture_ms=20000):
        if pose not in POSES:
            raise ValueError("unsupported_mic_pose")
        self.pose = pose
        self.dwell_ms = dwell_ms
        self.grace_ms = grace_ms
        self.max_capture_ms = max_capture_ms
        self._candidate_at = None
        self._missing_at = None
        self._held_at = None
        self._require_release = False

    def observe(self, pose, now_ms, *, buttons_held=False):
        if (type(now_ms) is not int or now_ms < 0 or
                type(buttons_held) is not bool):
            return None
        match = pose == self.pose and not buttons_held
        if self._require_release:
            if not match:
                self._require_release = False
                self._candidate_at = None
            return None
        if self._held_at is not None:
            if now_ms - self._held_at >= self.max_capture_ms:
                self._held_at = None
                self._candidate_at = None
                self._require_release = True
                return "cancel"
            if match:
                self._missing_at = None
                return None
            if self._missing_at is None:
                self._missing_at = now_ms
                return None
            if now_ms - self._missing_at >= self.grace_ms:
                self._held_at = None
                self._missing_at = None
                self._candidate_at = None
                return "release"
            return None
        if not match:
            self._candidate_at = None
            return None
        if self._candidate_at is None:
            self._candidate_at = now_ms
            return None
        if now_ms - self._candidate_at >= self.dwell_ms:
            self._held_at = now_ms
            self._candidate_at = None
            return "hold"
        return None

    def abort(self):
        if self._held_at is not None:
            self._held_at = None
            self._candidate_at = None
            self._missing_at = None
            self._require_release = True
            return "cancel"
        self._candidate_at = None
        return None
