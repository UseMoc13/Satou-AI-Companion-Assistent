"""H36-C2 synthetic-only cross-process Capri PC session validation tests."""
from __future__ import annotations

import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from satou.desktop_bridge.pc_session_h36c2 import (
    PcSessionEvent, PcSessionOwner, TTL_SECONDS,
    validate_pc_session_packet,
)

NONCE = "a" * 64
SID = "1" * 32


def packet(action="start", *, generation=1, sequence=1,
           session_id=SID, nonce=NONCE, confirmed=None,
           request_id=None, extra=None):
    if confirmed is None:
        confirmed = action in {"start", "resume"}
    body = {
        "version": 1, "type": "pc.session",
        "request_id": request_id or ("pc-" + f"{sequence:032x}"),
        "payload": {
            "action": action, "session_id": session_id, "generation": generation,
            "sequence": sequence, "confirmed": confirmed, "character": "capri",
            "nonce": nonce,
        }
    }
    if extra:
        body["payload"].update(extra)
    return json.dumps(body, separators=(",", ":"))


def event(action="start", *, generation=1, sequence=1, session_id=SID):
    return validate_pc_session_packet(
        packet(action, generation=generation, sequence=sequence,
               session_id=session_id), expected_nonce=NONCE)


class PcSessionWireTests(unittest.TestCase):
    def test_valid_events_roundtrip_all_actions(self):
        for index, action in enumerate(("start", "heartbeat", "pause",
                                        "resume", "stop"), 1):
            with self.subTest(action=action):
                e = event(action, generation=index, sequence=index)
                self.assertIsInstance(e, PcSessionEvent)
                self.assertEqual(e.action, action)
                self.assertEqual(e.sequence, index)

    def test_missing_nonce_and_wrong_nonce_rejected(self):
        raw = packet()
        for expected in (None, "", "0" * 64, "A" * 64):
            self.assertIsNone(validate_pc_session_packet(
                raw, expected_nonce=expected))
        self.assertIsNone(validate_pc_session_packet(
            packet(nonce="b" * 64), expected_nonce=NONCE))

    def test_non_json_and_oversize_fail_closed(self):
        for raw in ("", "{", "x" * 513, 100, "[]", "{}", "\ud800"):
            self.assertIsNone(validate_pc_session_packet(
                raw, expected_nonce=NONCE))

    def test_reject_invalid_schema_and_extra_permission_fields(self):
        body = json.loads(packet())
        for key, value in (("version", 2), ("type", "tools.prepare"),
                           ("request_id", "other")):
            broken = dict(body)
            broken[key] = value
            self.assertIsNone(validate_pc_session_packet(
                json.dumps(broken), expected_nonce=NONCE))
        self.assertIsNone(validate_pc_session_packet(
            packet(extra={"execute": True}), expected_nonce=NONCE))

    def test_reject_duplicate_json_properties(self):
        raw = packet().replace('"confirmed":true,',
                               '"confirmed":true,"confirmed":true,')
        self.assertIsNone(validate_pc_session_packet(
            raw, expected_nonce=NONCE))

    def test_non_boolean_confirmation_rejected(self):
        obj = json.loads(packet())
        for value in (1, "true", None):
            obj["payload"]["confirmed"] = value
            self.assertIsNone(validate_pc_session_packet(
                json.dumps(obj), expected_nonce=NONCE))

    def test_start_and_resume_require_explicit_true(self):
        for action in ("start", "resume"):
            self.assertIsNone(validate_pc_session_packet(
                packet(action, confirmed=False), expected_nonce=NONCE))
        for action in ("pause", "stop", "heartbeat"):
            self.assertIsNone(validate_pc_session_packet(
                packet(action, confirmed=True), expected_nonce=NONCE))

    def test_invalid_generation_sequence_and_id_rejected(self):
        for value in (0, -1, True, 1.1, 2**53):
            obj = json.loads(packet())
            for key in ("generation", "sequence"):
                obj["payload"][key] = value
                self.assertIsNone(validate_pc_session_packet(
                    json.dumps(obj), expected_nonce=NONCE))
                obj["payload"][key] = 1
        for sid in ("", "XYZ", "a" * 33):
            self.assertIsNone(validate_pc_session_packet(
                packet(session_id=sid), expected_nonce=NONCE))


class PcSessionOwnerTests(unittest.TestCase):
    def setUp(self):
        self.guard = PcSessionOwner()

    def start(self):
        self.assertTrue(self.guard.accept(event(), now=10.0))

    def test_off_by_default_and_never_authorizes_actions(self):
        self.assertEqual(self.guard.state, "off")
        self.assertFalse(self.guard.fresh(now=10))

    def test_start_heartbeat_pause_resume_stop_sequence(self):
        self.start()
        self.assertTrue(self.guard.fresh(now=11.0))
        self.assertTrue(self.guard.accept(event("heartbeat", sequence=2), now=12))
        self.assertTrue(self.guard.accept(
            event("pause", generation=2, sequence=3), now=12.1))
        self.assertFalse(self.guard.fresh(now=12.2))
        self.assertTrue(self.guard.accept(
            event("resume", generation=3, sequence=4), now=13))
        self.assertTrue(self.guard.fresh(now=13.1))
        self.assertTrue(self.guard.accept(
            event("stop", generation=4, sequence=5), now=13.2))
        self.assertEqual(self.guard.state, "off")

    def test_repeated_start_rejected_and_does_not_change_generation(self):
        self.start()
        self.assertFalse(self.guard.accept(
            event("start", generation=2, sequence=2), now=11))
        self.assertEqual(self.guard.generation, 1)

    def test_stale_heartbeat_cannot_resurrect_after_pause(self):
        self.start()
        self.assertTrue(self.guard.accept(
            event("pause", generation=2, sequence=2), now=10.1))
        self.assertFalse(self.guard.accept(
            event("heartbeat", generation=1, sequence=3), now=10.2))
        self.assertEqual(self.guard.state, "paused")

    def test_heartbeat_replay_sequence_rejected(self):
        self.start()
        heartbeat = event("heartbeat", sequence=2)
        self.assertTrue(self.guard.accept(heartbeat, now=10.2))
        self.assertFalse(self.guard.accept(heartbeat, now=10.3))
        self.assertTrue(self.guard.fresh(now=10.4))

    def test_heartbeat_expiry_revokes_and_late_event_cannot_rearm(self):
        self.start()
        self.assertFalse(self.guard.fresh(now=10 + TTL_SECONDS + 0.01))
        self.assertEqual(self.guard.state, "off")
        self.assertFalse(self.guard.accept(
            event("heartbeat", sequence=2), now=13))

    def test_pause_can_only_follow_read_only(self):
        self.assertFalse(self.guard.accept(
            event("pause", generation=2, sequence=2), now=10))
        self.start()
        self.assertTrue(self.guard.accept(
            event("pause", generation=2, sequence=2), now=11))
        self.assertFalse(self.guard.accept(
            event("pause", generation=3, sequence=3), now=11.2))

    def test_resume_requires_explicit_confirmation_and_correct_session(self):
        self.start()
        self.guard.accept(event("pause", generation=2, sequence=2), now=10.1)
        self.assertFalse(self.guard.accept(PcSessionEvent(
            "resume", SID, 3, "pc-" + "e"*32, False, 3), now=10.2))
        self.assertFalse(self.guard.accept(event(
            "resume", generation=3, sequence=3, session_id="2"*32), now=10.3))
        self.assertTrue(self.guard.accept(event(
            "resume", generation=3, sequence=3), now=10.4))

    def test_gesture_running_denies_start_resume_and_heartbeat(self):
        self.assertFalse(self.guard.accept(event(), now=10, gesture_running=True))
        self.start()
        self.assertFalse(self.guard.accept(event("heartbeat", sequence=2),
                                           now=10.1, gesture_running=True))
        self.assertEqual(self.guard.state, "off")

    def test_gesture_running_denies_resume(self):
        self.start()
        self.guard.accept(event("pause", generation=2, sequence=2), now=10.1)
        self.assertFalse(self.guard.accept(
            event("resume", generation=3, sequence=3), now=10.2,
            gesture_running=True))
        self.assertEqual(self.guard.state, "paused")

    def test_disconnect_always_revokes_session(self):
        self.start()
        self.guard.revoke()
        self.assertEqual(self.guard.state, "off")
        self.assertFalse(self.guard.fresh(now=10.5))

    def test_generation_stays_monotonic_after_stop(self):
        self.start()
        self.assertTrue(self.guard.accept(
            event("stop", generation=2, sequence=2), now=10.1))
        self.assertFalse(self.guard.accept(
            event("start", generation=1, sequence=3,
                  session_id="2"*32), now=10.2))
        self.assertTrue(self.guard.accept(
            event("start", generation=3, sequence=3,
                  session_id="2"*32), now=10.3))

    def test_old_session_does_not_control_new_session(self):
        self.start()
        self.guard.accept(event("stop", generation=2, sequence=2), now=10.1)
        self.guard.accept(event("start", generation=3, sequence=3,
                                session_id="2"*32), now=10.2)
        self.assertFalse(self.guard.accept(
            event("pause", generation=4, sequence=4), now=10.3))
        self.assertEqual(self.guard.state, "read_only")

    def test_expiring_in_second_source_decreases_privilege(self):
        self.start()
        self.assertFalse(self.guard.fresh(now=11, connected=False))
        self.assertEqual(self.guard.state, "off")

    def test_no_implicit_open_palm_rearm(self):
        self.start()
        self.guard.accept(event("pause", generation=2, sequence=2), now=10.1)
        self.assertFalse(self.guard.fresh(now=10.2))
        self.assertEqual(self.guard.state, "paused")

    def test_long_running_heartbeat_has_constant_memory(self):
        self.start()
        for index in range(2, 4500):
            self.assertTrue(self.guard.accept(
                event("heartbeat", sequence=index), now=10 + index * .1))
        self.assertTrue(self.guard.fresh(now=10 + 4499 * .1 + .1))
        self.assertEqual(self.guard._last_sequence, 4499)


class VoiceEnginePcSessionTests(unittest.TestCase):
    def setUp(self):
        from satou.voice.engine import VoiceEngine
        self.feed = Mock()
        self.assistant = Mock(settings=SimpleNamespace(
            character_id="capri", capri_agent_desktop_tools_enabled=True,
            workspace="/tmp/work"))
        self.engine = VoiceEngine(self.assistant, visual_feed=self.feed)

    def test_authoritative_owner_loop_and_disconnect(self):
        self.engine._handle("gui_pc_session", (event(), self.feed))
        self.assertEqual(self.engine._pc_session.state, "read_only")
        self.feed.publish_pc_session_result.assert_called_once()
        args = self.feed.publish_pc_session_result.call_args.args
        self.assertEqual(args, (event().request_id, True, "read_only", 1, 1))
        self.engine._handle("gui_pc_disconnect", (None, self.feed))
        self.assertEqual(self.engine._pc_session.state, "off")

    def test_wrong_feed_cannot_start(self):
        self.engine._handle("gui_pc_session", (event(), Mock()))
        self.assertEqual(self.engine._pc_session.state, "off")

    def test_gesture_lifecycle_owns_priority(self):
        self.engine._managed_gesture_session.session_id = "a" * 32
        self.engine._handle("gui_pc_session", (event(), self.feed))
        self.assertEqual(self.engine._pc_session.state, "off")
        self.assertEqual(self.feed.publish_pc_session_result.call_args.args[1:],
                         (False, "off", 1, 1))

    def test_heartbeats_do_not_flood_owner_ack_queue(self):
        self.engine._handle("gui_pc_session", (event(), self.feed))
        self.feed.publish_pc_session_result.reset_mock()
        self.engine._handle("gui_pc_session", (
            event("heartbeat", sequence=2), self.feed))
        self.assertEqual(self.engine._pc_session.state, "read_only")
        self.feed.publish_pc_session_result.assert_not_called()

    def test_without_optin_ignores_state_and_acks(self):
        self.assistant.settings.capri_agent_desktop_tools_enabled = False
        self.engine._handle("gui_pc_session", (event(), self.feed))
        self.assertEqual(self.engine._pc_session.state, "off")
        self.feed.publish_pc_session_result.assert_not_called()

    def test_invalid_transition_produces_rejected_owner_ack(self):
        self.engine._handle("gui_pc_session", (
            event("resume", generation=2, sequence=1), self.feed))
        self.assertEqual(self.engine._pc_session.state, "off")
        self.assertEqual(self.feed.publish_pc_session_result.call_args.args[1:],
                         (False, "off", 2, 1))


class PcSessionAckTests(unittest.TestCase):
    def test_ack_is_bounded_and_uses_nondiscardable_queue(self):
        from satou.desktop_bridge.voice_feed import VisualVoiceFeed, _VisualQueue
        feed = object.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = Mock()
        feed._process.poll.return_value = None
        feed._messages = _VisualQueue(maxsize=16)
        request_id = "pc-" + "f" * 32
        self.assertTrue(feed.publish_pc_session_result(request_id, True,
                                                        "read_only", 1, 1))
        wire = json.loads(feed._messages.get_nowait())
        self.assertEqual(wire["request_id"], request_id)
        self.assertEqual(wire["type"], "pc.session.result")
        self.assertEqual(wire["payload"],
                         {"accepted": True, "state": "read_only",
                          "generation": 1, "sequence": 1})
        self.assertNotIn("nonce", wire["payload"])

    def test_ack_refuses_untrusted_status_or_missing_process(self):
        from satou.desktop_bridge.voice_feed import VisualVoiceFeed, _VisualQueue
        feed = object.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = Mock()
        feed._process.poll.return_value = None
        feed._messages = _VisualQueue(maxsize=16)
        invalids = [
            ("other", True, "off", 1, 1),
            ("pc-" + "1"*32, 1, "off", 1, 1),
            ("pc-" + "1"*32, True, "execute", 1, 1),
            ("pc-" + "1"*32, True, "off", 0, 1),
        ]
        for fields in invalids:
            self.assertFalse(feed.publish_pc_session_result(*fields))
        feed._closed = True
        self.assertFalse(feed.publish_pc_session_result(
            "pc-" + "1"*32, True, "off", 1, 1))


if __name__ == "__main__":
    unittest.main()
