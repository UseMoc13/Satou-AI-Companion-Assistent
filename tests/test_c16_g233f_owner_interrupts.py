"""G23.3f simulated F12/camera/consent interruption; no hardware."""
import unittest
from types import SimpleNamespace

from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.gesture_mic_interrupt_g233f import (
    validate_owner_interrupt, REASONS,
)

SESSION = "a" * 32
OTHER = "b" * 32
START = "gmic-" + "c" * 32


def make_owned():
    engine = VoiceEngine(SimpleNamespace(settings=SimpleNamespace(
        character_id="capri")))
    engine._voice_ready = True
    adapter = engine._gesture_mic_adapter
    assert adapter.enable(True, True)
    calls = []
    def start():
        engine._stream = SimpleNamespace(active=True)
        engine.phase = VoicePhase.RECORDING
    def stop(discard):
        calls.append(discard)
        engine._stream = None
        engine.phase = VoicePhase.IDLE
    adapter._start = start
    adapter._stop = stop
    key = engine._gesture_mic_owner_key
    assert engine._gesture_mic_owner_event((key, "begin", dict(
        session_id=SESSION, request_id=START, now_ms=1000,
        pose_stable_ms=300, exact_hold_only=True,
        managed_capri=True, voice_ready=True, bridge_connected=True)))
    return engine, calls


class InterruptPolicyTests(unittest.TestCase):
    def test_exact_approved_reason_list(self):
        self.assertEqual(len(REASONS), 6)
        for reason in REASONS:
            self.assertIsNotNone(validate_owner_interrupt(
                {"session_id": SESSION, "reason": reason}))

    def test_reject_unknown_reason_and_extra_keys(self):
        for args in (
            {"session_id": SESSION, "reason": "submit"},
            {"session_id": SESSION, "reason": "f9"},
            {"session_id": SESSION, "reason": "camera_stopped", "text": "secret"},
            {"session_id": SESSION, "reason": "camera_stopped", "owner_token": "x"},
            {"session_id": SESSION, "reason": 123},
            {"session_id": SESSION.upper(), "reason": "f12"},
            {"session_id": SESSION, "reason": True},
        ):
            self.assertIsNone(validate_owner_interrupt(args))

    def test_f12_cancel_owned_once(self):
        engine, calls = make_owned()
        key = engine._gesture_mic_owner_key
        self.assertTrue(engine._gesture_mic_owner_event((key, "interrupt",
                        {"session_id": SESSION, "reason": "f12"})))
        self.assertEqual(calls, [True])
        self.assertIsNone(engine._gesture_mic_adapter.owner)

    def test_camera_stop_cancel(self):
        engine, calls = make_owned()
        self.assertTrue(engine._gesture_mic_owner_event((
            engine._gesture_mic_owner_key, "interrupt",
            {"session_id": SESSION, "reason": "camera_stopped"})))
        self.assertEqual(calls, [True])

    def test_wrong_session_preserves_recorder(self):
        engine, calls = make_owned()
        self.assertFalse(engine._gesture_mic_owner_event((
            engine._gesture_mic_owner_key, "interrupt",
            {"session_id": OTHER, "reason": "bridge_disconnected"})))
        self.assertEqual(calls, [])
        self.assertIsNotNone(engine._gesture_mic_adapter.owner)

    def test_old_session_stale_interrupt_cannot_affect_new_owner(self):
        engine, calls = make_owned()
        key = engine._gesture_mic_owner_key
        self.assertTrue(engine._gesture_mic_owner_event((
            key, "interrupt", {"session_id": SESSION, "reason": "f12"})))
        self.assertFalse(engine._gesture_mic_owner_event((
            key, "interrupt", {"session_id": SESSION, "reason": "f12"})))
        self.assertEqual(calls, [True])

    def test_untrusted_key_does_not_cancel(self):
        engine, calls = make_owned()
        self.assertFalse(engine._gesture_mic_owner_event((
            object(), "interrupt",
            {"session_id": SESSION, "reason": "camera_disconnected"})))
        self.assertEqual(calls, [])

    def test_consent_revoked_cancels_and_disables(self):
        engine, calls = make_owned()
        key = engine._gesture_mic_owner_key
        self.assertTrue(engine._gesture_mic_owner_event((
            key, "interrupt",
            {"session_id": SESSION, "reason": "consent_revoked"})))
        self.assertEqual(calls, [True])
        self.assertIsNone(engine._gesture_mic_adapter.owner)
        self.assertIsNone(engine._gesture_mic_adapter.begin(
            session_id=SESSION, request_id=START, now_ms=2000,
            pose_stable_ms=300, exact_hold_only=True,
            managed_capri=True, voice_ready=True, bridge_connected=True))

    def test_failed_cancel_keeps_owner_and_blocks(self):
        engine, calls = make_owned()
        def broken(_discard):
            raise RuntimeError("synthetic driver failure")
        engine._gesture_mic_adapter._stop = broken
        self.assertFalse(engine._gesture_mic_owner_event((
            engine._gesture_mic_owner_key, "interrupt",
            {"session_id": SESSION, "reason": "settings_disabled"})))
        self.assertEqual(calls, [])
        self.assertTrue(engine._gesture_mic_adapter.blocked)
        self.assertIsNotNone(engine._gesture_mic_adapter.owner)

    def test_no_owner_interrupt_is_inert(self):
        engine = VoiceEngine(SimpleNamespace(settings=SimpleNamespace(
            character_id="capri")))
        self.assertFalse(engine._gesture_mic_owner_event((
            engine._gesture_mic_owner_key, "interrupt",
            {"session_id": SESSION, "reason": "camera_stopped"})))


if __name__ == "__main__":
    unittest.main()
