"""Owner-bound dictation integration with the real G23 lease and fake devices."""
from enum import Enum
from queue import Queue
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from satou.voice.gesture_dictation_owner_cui import DictationOwner
from satou.voice.gesture_dictation_cui import FocusTarget
from satou.voice.gesture_mic_engine_adapter_g233b import RecorderBoundMicAdapter

S = "a" * 32

class Phase(str, Enum):
    IDLE = "idle"
    RECORDING = "recording"
    PROCESSING = "processing"
    CONFIRMING = "confirming"

class OwnerTests(unittest.TestCase):
    def setUp(self):
        self.ms = 1000
        self.focus = FocusTarget(10, 20, (1, 2), True, False, False, True)
        self.probe = Mock(return_value=self.focus)
        self.insert = Mock(return_value="submitted")
        self.engine = SimpleNamespace(
            phase=Phase.IDLE, _stream=None, _worker=None, _voice_ready=True,
            _terminal_editing=False, _pending_transcript=None,
            _pending_correction=None, events=Queue(),
            _transcribe_dictation_local=Mock(return_value="Tutorial Python"),
            _process_turn=Mock(), _stop_recording=Mock(), _speak=Mock(),
        )
        e = self.engine
        def start():
            e._stream = SimpleNamespace(active=True)
            e.phase = Phase.RECORDING
        def close():
            e._stream = None
            return b"fake PCM"
        self.start = Mock(side_effect=start)
        e._close_recording = Mock(side_effect=close)
        self.owner = DictationOwner(e, probe=self.probe, insert=self.insert,
                                    clock=lambda: self.ms)
        e._gesture_mic_adapter = RecorderBoundMicAdapter(
            phase=lambda: e.phase.value,
            stream_active=lambda: bool(e._stream and e._stream.active),
            start_recording=self.start,
            stop_recording=self.owner.stop_recording,
        )

    def signal(self, letter, session=S):
        return SimpleNamespace(session_id=session, request_id="gmic-" + letter * 32)

    def enable(self, review=False):
        self.assertTrue(self.owner.enable(S, review=review))
        self.assertTrue(self.engine._gesture_mic_adapter.enable(True, True))

    def hold(self, review=False):
        self.enable(review)
        self.assertTrue(self.owner.begin(self.signal("b")))
        self.assertEqual(self.engine.phase, Phase.RECORDING)

    def release(self):
        self.ms = 1700
        self.assertTrue(self.owner.release(self.signal("c")))
        self.engine._worker.join(timeout=2)
        action, payload = self.engine.events.get(timeout=2)
        self.assertEqual(action, "gesture_dictation_complete")
        return payload

    def test_literal_insert_only_after_owner_completion(self):
        self.hold()
        payload = self.release()
        self.insert.assert_not_called()
        self.assertTrue(self.owner.complete(payload))
        self.insert.assert_called_once_with(self.focus, "Tutorial Python")
        self.assertEqual(self.engine.phase, Phase.IDLE)
        self.assertFalse(self.owner.complete(payload))
        self.engine._process_turn.assert_not_called()
        self.engine._stop_recording.assert_not_called()
        self.engine._speak.assert_not_called()

    def test_no_session_and_busy_recorder(self):
        self.assertFalse(self.owner.begin(self.signal("b")))
        self.enable()
        self.engine.phase = Phase.RECORDING
        self.assertFalse(self.owner.begin(self.signal("b")))
        self.start.assert_not_called()

    def test_cancel_recording_discards_without_stt(self):
        self.hold()
        self.assertTrue(self.owner.cancel())
        self.assertEqual(self.engine.phase, Phase.IDLE)
        self.engine._transcribe_dictation_local.assert_not_called()
        self.insert.assert_not_called()

    def test_stop_after_worker_before_completion(self):
        self.hold()
        payload = self.release()
        self.owner.revoke(S)
        self.assertTrue(self.owner.complete(payload))
        self.assertEqual(self.owner.outcome, "cancelled")
        self.insert.assert_not_called()

    def test_focus_change_before_release_discards(self):
        self.hold()
        self.ms = 1700
        self.probe.return_value = None
        self.assertFalse(self.owner.release(self.signal("c")))
        self.engine._transcribe_dictation_local.assert_not_called()
        self.insert.assert_not_called()

    def test_review_never_auto_inserts(self):
        self.hold(review=True)
        payload = self.release()
        self.assertTrue(self.owner.complete(payload))
        self.assertEqual(self.engine.phase, Phase.CONFIRMING)
        self.insert.assert_not_called()
        self.owner.cancel()
        self.assertEqual(self.engine.phase, Phase.IDLE)

    def test_wrong_session_release_ignored(self):
        self.hold()
        self.ms = 1700
        self.assertFalse(self.owner.release(self.signal("c", "d" * 32)))
        self.assertEqual(self.engine.phase, Phase.RECORDING)
        self.owner.cancel()

    def test_start_failure_after_stream_open_discards(self):
        self.enable()
        def fail_after_open():
            self.engine._stream = SimpleNamespace(active=True)
            self.engine.phase = Phase.RECORDING
            raise OSError("synthetic")
        self.start.side_effect = fail_after_open
        self.assertFalse(self.owner.begin(self.signal("b")))
        self.engine._close_recording.assert_called_once()
        self.assertEqual(self.engine.phase, Phase.IDLE)
        self.engine._transcribe_dictation_local.assert_not_called()
        self.insert.assert_not_called()

if __name__ == "__main__":
    unittest.main()
