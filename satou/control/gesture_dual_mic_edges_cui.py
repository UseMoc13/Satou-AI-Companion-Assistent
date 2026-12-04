"""CUI dual-purpose pose arbiter: one recorder, two distinct hold poses.

Pure policy; no camera, OS, IPC, or audio. Caller must freeze mouse actions
during capture and STT, require neutral rearm and deliver authenticated
session signals. No new camera registration in this candidate.
"""
from satou.control.gesture_mic_pose_edges_g233k import HoldToTalkPoseEdges, POSES
from satou.control.gesture_mic_pose_match_g233n import resolve_mic_pose


def resolve_dual_pose(raw, tuned, reserved):
    """Prefer exact raw classification, accepting only documented thumb folds.
    Never borrow a different selected pose from ambiguous tuned geometry.
    """
    if type(raw) is not str or type(tuned) is not str:
        return "neutral_none"
    if raw == tuned:
        return raw
    if raw in reserved and resolve_mic_pose(raw, tuned, raw) == raw:
        return raw
    return "neutral_none"



class DualMicPoseEdges:
    def __init__(self, assistant="", dictation=""):
        if (type(assistant) is not str or type(dictation) is not str
                or any(p and p not in POSES for p in (assistant, dictation))
                or (assistant and assistant == dictation)):
            raise ValueError("invalid_dual_mic_poses")
        self._edges = {purpose: HoldToTalkPoseEdges(pose)
                       for purpose, pose in (("assistant", assistant),
                                             ("dictation", dictation)) if pose}
        self._active = None
        self._neutral = False
        self._last_ms = -1

    @property
    def reserved(self):
        return frozenset(edge.pose for edge in self._edges.values())

    def observe(self, pose, now_ms, *, buttons_held=False, owner_busy=False):
        if (type(now_ms) is not int or now_ms < 0 or now_ms < self._last_ms
                or type(buttons_held) is not bool or type(owner_busy) is not bool
                or type(pose) is not str):
            return self.abort()
        self._last_ms = now_ms
        if buttons_held:
            return self.abort()
        if self._active is not None:
            purpose = self._active
            # Direct switch to another mic pose cancels, never submits or
            # begins a second recording from the same hand transition.
            if pose in self.reserved and pose != self._edges[purpose].pose:
                return self.abort()
            event = self._edges[purpose].observe(pose, now_ms)
            if event in ("release", "cancel"):
                self._active = None
                self._neutral = False
                return purpose, event
            return None
        if owner_busy:
            self.abort()
            return None
        if not self._neutral:
            if pose in ("open_palm", "neutral_none"):
                self._neutral = True
                for edge in self._edges.values():
                    edge.observe(pose, now_ms)
            return None
        for purpose, edge in self._edges.items():
            if edge.observe(pose, now_ms) == "hold":
                self._active = purpose
                for other, detector in self._edges.items():
                    if other != purpose:
                        detector.abort()
                return purpose, "hold"
        return None

    def abort(self):
        purpose = self._active
        self._active = None
        self._neutral = False
        for edge in self._edges.values():
            edge.abort()
        return (purpose, "cancel") if purpose is not None else None
