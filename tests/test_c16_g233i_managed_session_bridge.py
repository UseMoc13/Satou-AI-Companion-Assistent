"""G23.3i managed GUI-to-VoiceEngine process identity bridge tests."""
import json
import unittest
from types import SimpleNamespace

from satou.desktop_bridge.gesture_session_g233i import (
    ManagedGestureLifecycle, ManagedGestureSessionGuard,
    validate_managed_gesture_lifecycle,
)
from satou.voice.engine import VoiceEngine, VoicePhase

S = "a"*32
OTHER = "b"*32
R1 = "gmic-" + "c"*32
R2 = "gmic-" + "d"*32


def packet(action="start", sid=S, rid=R1):
    return json.dumps({"version": 1, "type": "gesture.session",
                       "request_id": rid, "payload": {
                           "action": action, "session_id": sid,
                           "character": "capri"}})


class SessionBridgeTests(unittest.TestCase):
    def test_strict_start_envelope(self):
        event = validate_managed_gesture_lifecycle(packet())
        self.assertEqual((event.action, event.session_id), ("start", S))

    def test_strict_exit_envelope(self):
        event = validate_managed_gesture_lifecycle(
            packet("exit", rid=R2))
        self.assertEqual(event.action, "exit")

    def test_invalid_character_and_action(self):
        obj = json.loads(packet())
        obj["payload"]["character"] = "satou"
        self.assertIsNone(validate_managed_gesture_lifecycle(json.dumps(obj)))
        obj["payload"]["character"] = "capri"
        obj["payload"]["action"] = "microphone_start"
        self.assertIsNone(validate_managed_gesture_lifecycle(json.dumps(obj)))

    def test_duplicate_and_extra_json_rejected(self):
        raw = packet().replace('"version": 1', '"version": 1, "version": 1')
        self.assertIsNone(validate_managed_gesture_lifecycle(raw))
        self.assertIsNone(validate_managed_gesture_lifecycle(
            packet()[:-1] + ', "audio": "forbidden"}'))

    def test_wrong_session_and_length(self):
        self.assertIsNone(validate_managed_gesture_lifecycle(
            packet(sid="wrong")))
        self.assertIsNone(validate_managed_gesture_lifecycle(
            packet() + " " * 600))

    def test_guard_register_and_revoke_exact_session(self):
        guard = ManagedGestureSessionGuard()
        self.assertEqual(guard.handle(
            ManagedGestureLifecycle("start", S, R1)), "start")
        self.assertIsNone(guard.handle(
            ManagedGestureLifecycle("exit", OTHER, R2)))
        self.assertEqual(guard.session_id, S)
        # A rejected wrong-session event must not poison the request ID:
        # the trusted parent may subsequently deliver the matching exit.
        self.assertNotIn(R2, guard._used)
        self.assertEqual(guard.handle(
            ManagedGestureLifecycle("exit", S, R2)), "exit")
        self.assertIn(R2, guard._used)
        self.assertIsNone(guard.session_id)

    def test_duplicate_start_and_exit_rejected(self):
        guard = ManagedGestureSessionGuard()
        start = ManagedGestureLifecycle("start", S, R1)
        self.assertEqual(guard.handle(start), "start")
        self.assertIsNone(guard.handle(start))
        self.assertIsNone(guard.handle(
            ManagedGestureLifecycle("start", OTHER, R2)))

    def test_voice_owner_receives_only_bound_visual_feed(self):
        feed = object()
        voice = VoiceEngine(SimpleNamespace(
            settings=SimpleNamespace(character_id="capri")),
            visual_feed=feed)
        event = validate_managed_gesture_lifecycle(packet())
        voice._handle("gui_gesture_session", (event, object()))
        self.assertIsNone(voice._managed_gesture_session.session_id)
        voice._handle("gui_gesture_session", (event, feed))
        self.assertEqual(voice._managed_gesture_session.session_id, S)

    def test_manual_f9_unaffected_by_session_exit(self):
        feed = object()
        voice = VoiceEngine(SimpleNamespace(
            settings=SimpleNamespace(character_id="capri")),
            visual_feed=feed)
        voice._handle("gui_gesture_session", (
            validate_managed_gesture_lifecycle(packet()), feed))
        voice._handle("gui_gesture_session", (
            validate_managed_gesture_lifecycle(packet("exit", rid=R2)), feed))
        self.assertIsNone(voice._gesture_mic_adapter.owner)
        self.assertEqual(voice.phase, VoicePhase.IDLE)

    def test_stale_exit_cannot_cancel_new_session(self):
        feed = object()
        voice = VoiceEngine(SimpleNamespace(
            settings=SimpleNamespace(character_id="capri")),
            visual_feed=feed)
        voice._handle("gui_gesture_session", (
            validate_managed_gesture_lifecycle(packet()), feed))
        voice._handle("gui_gesture_session", (
            validate_managed_gesture_lifecycle(packet("exit", rid=R2)), feed))
        new = validate_managed_gesture_lifecycle(
            packet("start", OTHER, "gmic-" + "e"*32))
        voice._handle("gui_gesture_session", (new, feed))
        self.assertEqual(voice._managed_gesture_session.session_id, OTHER)
        voice._handle("gui_gesture_session", (
            validate_managed_gesture_lifecycle(packet("exit", rid=R1)), feed))
        self.assertEqual(voice._managed_gesture_session.session_id, OTHER)


if __name__ == "__main__":
    unittest.main()
