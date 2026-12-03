"""CUI camera-side dual mic handshake; no recorder or text input in child."""
from satou.control.gesture_dual_mic_edges_cui import DualMicPoseEdges

MAX_PENDING_MS = 85000


class CameraDictationGate:
    def __init__(self, assistant, dictation, emit):
        self.edges = DualMicPoseEdges(assistant, dictation)
        self.emit = emit
        self.sequence = 0
        self.pending = None
        self.started = None
        self.ended = False
        self.cancel_sent = False

    @property
    def reserved(self):
        return self.edges.reserved

    @property
    def freeze(self):
        return self.pending is not None or self.edges._active is not None

    def observe(self, pose, now_ms, *, buttons_held=False):
        if self.pending is not None and self.ended:
            return None
        event = self.edges.observe(pose, now_ms, buttons_held=buttons_held)
        if event is None:
            return None
        purpose, edge = event
        if purpose == "assistant":
            self.emit("[C16-G23MIC] " + edge)
        elif edge == "hold":
            self.sequence += 1
            self.pending = self.sequence
            self.started = now_ms
            self.ended = False
            self.cancel_sent = False
            self.emit(f"[CUI-DICTATION] hold {self.sequence}")
        elif self.pending is not None:
            self.ended = True
            self.cancel_sent = edge == "cancel"
            self.emit(f"[CUI-DICTATION] {edge} {self.pending}")
        return None

    def abort(self):
        event = self.edges.abort()
        if event == ("assistant", "cancel"):
            self.emit("[C16-G23MIC] cancel")
        if self.pending is not None and not self.cancel_sent:
            self.cancel_sent = True
            self.ended = True
            self.emit(f"[CUI-DICTATION] cancel {self.pending}")
        return None

    def acknowledge(self, sequence):
        if type(sequence) is not int or sequence != self.pending:
            return False
        self.edges.abort()
        self.pending = None
        self.started = None
        self.ended = False
        self.cancel_sent = False
        return True

    def expired(self, now_ms):
        return (self.pending is not None and self.started is not None and
                now_ms - self.started >= MAX_PENDING_MS)
