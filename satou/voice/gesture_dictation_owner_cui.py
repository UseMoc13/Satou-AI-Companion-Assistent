"""CUI owner-loop adapter using the EXISTING VoiceEngine recorder/lease.

No separate recorder. No normal conversation worker or TTS call. Runtime
activation requires a trusted version-2 session and explicit dictation pose.
The managed desktop/camera producer supplies the explicit session signals.
"""
from __future__ import annotations

import threading
import time

from satou.voice.gesture_dictation_cui import DictationTransaction


def now_ms():
    return int(time.monotonic() * 1000)


class DictationOwner:
    def __init__(self, engine, *, probe, insert, clock=now_ms):
        self.engine = engine
        self.tx = DictationTransaction(probe, insert)
        self.clock = clock
        self.session = None
        self.token = None
        self.job = None
        self.last_poll = -1000
        self.request_id = None
        self.outcome = "idle"

    def enable(self, session, *, review=False):
        if self.job is not None or not self.tx.enable(session, consent=True, review=review):
            return False
        self.session = session
        return True

    def _phase(self, name):
        self.engine.phase = type(self.engine.phase)(name)

    def _status(self, value):
        self.outcome = value
        # Fixed status only; no transcript, focused control or audio logging.
        print("[CUI-DICTATION] " + value)
        publish = getattr(getattr(self.engine, "_visual_feed", None),
                          "publish_gesture_dictation_state", None)
        if callable(publish) and self.session and self.request_id:
            try:
                publish(self.session, self.request_id, value)
            except Exception:
                pass

    def begin(self, signal):
        e = self.engine
        if (self.session is None or signal.session_id != self.session
                or self.token is not None or self.job is not None
                or e.phase.value != "idle" or e._stream is not None
                or e._gesture_mic_adapter.owner is not None
                or e._terminal_editing or e._pending_transcript is not None
                or e._pending_correction is not None
                or (e._worker is not None and e._worker.is_alive())):
            return False
        self.request_id = signal.request_id
        now = self.clock()
        token = self.tx.begin(self.session, now, recorder_idle=True, input_idle=True)
        if token is None:
            self._status("target_blocked")
            return False
        self.token = token
        ack = e._gesture_mic_adapter.begin(
            session_id=self.session, request_id=signal.request_id, now_ms=now,
            pose_stable_ms=300, exact_hold_only=True, managed_capri=True,
            voice_ready=e._voice_ready, bridge_connected=True)
        if ack is None:
            # The recorder was idle before this transaction. If a start
            # failed after opening it but before G23 acknowledged ownership,
            # retain our token until discard/close is proven; never allow
            # generic F9 to submit this recording.
            self.cancel()
            self._status("recorder_blocked")
            return False
        self._status("recording")
        return True

    def release(self, signal):
        if self.token is None or signal.session_id != self.session or self.tx.phase != "recording":
            return False
        now = self.clock()
        if not self.tx.release(self.token, now):
            self.cancel()
            return False
        result = self.engine._gesture_mic_adapter.finish(
            session_id=self.session, request_id=signal.request_id, now_ms=now,
            pose_released=True, emergency_stop=False, bridge_connected=True)
        if result != "submit" or self.job is None:
            self.cancel()
            return False
        return True

    def stop_recording(self, discard):
        """Invoked by the shared G23 recorder adapter instead of AI submit."""
        e = self.engine
        e._mic_silence_policy = None
        e._gui_mic_capture = False
        audio = e._close_recording()
        if discard or self.tx.phase != "transcribing" or self.token is None:
            self.tx.cancel()
            self.token = None
            self._phase("idle")
            self._status("cancelled")
            return
        token = self.token
        cancel = threading.Event()
        self.job = (token, cancel)
        e._cancel = cancel
        self._phase("processing")
        self._status("transcribing")

        def transcribe():
            text = ""
            try:
                if not cancel.is_set():
                    # The dictation entry is STT only, with local cached model.
                    text = e._transcribe_dictation_local(audio)
            except Exception:
                pass
            finally:
                e.events.put(("gesture_dictation_complete", (token, cancel, text)))
        e._worker = threading.Thread(target=transcribe, daemon=True,
                                     name="capri-local-dictation")
        e._worker.start()

    def complete(self, payload):
        if (type(payload) is not tuple or len(payload) != 3 or self.job is None
                or payload[0] != self.job[0] or payload[1] is not self.job[1]):
            return False
        token, cancel, text = payload
        self.job = None
        self.engine._worker = None
        if cancel.is_set():
            self.tx.cancel()
            result = "cancelled"
        else:
            result = self.tx.complete(token, text, self.clock())
        if result == "review":
            # Review UI is a separate non-focus-stealing deliverable.
            # Until registered, never silently insert in review mode.
            self._status("review_pending")
            self._phase("confirming")
        else:
            self.token = None
            self._phase("idle")
            self._status(result)
        return True

    def cancel(self):
        was_active = self.token is not None or self.job is not None
        if not was_active:
            return False
        self.tx.cancel()
        if self.job is not None:
            self.job[1].set()
        e = self.engine
        if self.token is not None:
            owner = e._gesture_mic_adapter.owner
            if owner is not None:
                if owner.session_id != self.session or not e._gesture_mic_adapter.cancel_owned(
                        session_id=owner.session_id):
                    # Never allow generic F9 to submit an uncertain recorder.
                    self._status("recorder_blocked")
                    return True
            elif self.job is None and (e._stream is not None or e.phase.value == "recording"):
                try:
                    self.stop_recording(True)
                    if e._stream is not None or e.phase.value == "recording":
                        raise RuntimeError("recorder_not_closed")
                except Exception:
                    self._status("recorder_blocked")
                    return True
        self.token = None
        if self.job is None:
            self._phase("idle")
        self._status("cancelled")
        return True

    def revoke(self, session):
        if session != self.session:
            return
        self.cancel()
        self.tx.revoke(session)
        # Keep session identity only while an uncertain recorder is still
        # owned, for matching cleanup; the transaction has been revoked.
        if self.token is None:
            self.session = None

    def tick(self):
        if self.token is None or self.clock() - self.last_poll < 200:
            return
        self.last_poll = self.clock()
        if not self.tx.observe(self.last_poll):
            self.cancel()
