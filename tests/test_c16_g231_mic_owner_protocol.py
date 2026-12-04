"""G23.1 proposed Mic IPC + passive lease: pure offline regressions.

This test suite does NOT start VoiceEngine, a microphone, camera, desktop,
cloud, network, keyboard, subprocess or an actual GUI. No real audio.
"""
from __future__ import annotations

import json
import unittest

from satou.desktop_bridge.voice_feed import validate_gui_voice_control

from satou.voice.gesture_mic_protocol_g231 import (
    GestureMicOwnerLedger, GestureMicLease,
    validate_gesture_mic_request,
    MAX_PENDING_ACK_MS, MIN_SUBMIT_MS, MAX_GESTURE_CAPTURE_MS,
)

SESSION = "a" * 32
OTHER_SESSION = "b" * 32
START = "gmic-" + "c" * 32
STOP = "gmic-" + "d" * 32
REPLAY = "gmic-" + "e" * 32
OWNER = "gown-" + "f" * 32
OTHER_OWNER = "gown-" + "9" * 32


def packet(action="start", session=SESSION, request=START, owner=""):
    return json.dumps({
        "version": 1,
        "type": "gesture.mic.request",
        "request_id": request,
        "payload": {
            "action": action, "session_id": session,
            "owner_token": owner, "character": "capri"
        },
    }, separators=(",", ":"))


def prepare(ledger, **kwargs):
    values = dict(session_id=SESSION, request_id=START, now_ms=1000,
                  gesture_consented=True, mic_consented=True,
                  exact_hold_only=True, pose_stable_ms=300,
                  managed_capri=True, voice_ready=True,
                  voice_phase="idle", bridge_connected=True)
    values.update(kwargs)
    return ledger.prepare(**values)


def started(ledger, **kwargs):
    values = dict(session_id=SESSION, request_id=START,
                  owner_token=OWNER, now_ms=1050,
                  voice_phase="recording", accepted=True)
    values.update(kwargs)
    return ledger.accept_started(**values)


def end(ledger, **kwargs):
    values = dict(session_id=SESSION, owner_token=OWNER,
                  request_id=STOP, now_ms=1550,
                  voice_phase="recording", pose_released=True,
                  emergency_stop=False, bridge_connected=True)
    values.update(kwargs)
    return ledger.release(**values)


class G231OwnerProtocolTests(unittest.TestCase):
    def test_exact_start_packet_validates(self):
        request = validate_gesture_mic_request(packet())
        self.assertEqual((request.action, request.session_id,
                          request.request_id, request.owner_token),
                         ("start", SESSION, START, ""))

    def test_exact_submit_and_cancel_require_owner(self):
        for action in ("submit", "cancel"):
            with self.subTest(action=action):
                x = validate_gesture_mic_request(
                    packet(action=action, request=STOP, owner=OWNER))
                self.assertEqual((x.action, x.owner_token), (action, OWNER))
                self.assertIsNone(validate_gesture_mic_request(
                    packet(action=action, request=STOP, owner="")))

    def test_start_cannot_smuggle_owner_token(self):
        self.assertIsNone(validate_gesture_mic_request(
            packet(owner=OWNER)))

    def test_extra_fields_or_wrong_envelope_denied(self):
        obj = json.loads(packet())
        obj["payload"]["tool"] = "run"
        self.assertIsNone(validate_gesture_mic_request(json.dumps(obj)))
        obj = json.loads(packet())
        obj["payload"]["character"] = "satou"
        self.assertIsNone(validate_gesture_mic_request(json.dumps(obj)))
        obj = json.loads(packet())
        obj["type"] = "voice.control"
        self.assertIsNone(validate_gesture_mic_request(json.dumps(obj)))
        obj = json.loads(packet())
        obj["version"] = True
        self.assertIsNone(validate_gesture_mic_request(json.dumps(obj)))
        obj = json.loads(packet())
        obj["unknown"] = "x"
        self.assertIsNone(validate_gesture_mic_request(json.dumps(obj)))

    def test_rejects_duplicate_json_keys(self):
        self.assertIsNone(validate_gesture_mic_request(
            packet().replace('"version":1', '"version":1,"version":1')))
        self.assertIsNone(validate_gesture_mic_request(
            packet().replace('"action":"start"',
                             '"action":"start","action":"cancel"')))

    def test_invalid_and_malformed_ids_rejected(self):
        for bad in ("", "A"*32, "0"*31, "../etc", "a"*33, 12, True):
            with self.subTest(bad=bad):
                self.assertIsNone(validate_gesture_mic_request(
                    packet(session=bad)))
                self.assertIsNone(validate_gesture_mic_request(
                    packet(request=bad)))
        self.assertIsNone(validate_gesture_mic_request(
            packet(action="cancel", owner="f"*32)))

    def test_unicode_newline_and_oversized_payload_rejected(self):
        self.assertIsNone(validate_gesture_mic_request(packet() + "\n" + packet()))
        self.assertIsNone(validate_gesture_mic_request("X"*600))
        self.assertIsNone(validate_gesture_mic_request(b"binary"))
        self.assertIsNone(validate_gesture_mic_request("{}"))
        self.assertIsNone(validate_gesture_mic_request("null"))

    def test_privileged_text_or_unknown_actions_rejected(self):
        for action in ("toggle", "record", "tool", "start\nend", "", False):
            self.assertIsNone(validate_gesture_mic_request(
                packet(action=action)))
        # A future Mic protocol must never be accepted as the existing
        # toolbar's generic toggle, even before wiring owner-scoped IPC.
        self.assertIsNone(validate_gui_voice_control(packet()))
        obj = json.loads(packet())
        obj["payload"]["transcript"] = "private sentence"
        self.assertIsNone(validate_gesture_mic_request(json.dumps(obj)))

    def test_prepare_requires_independent_human_consents(self):
        for key in ("gesture_consented", "mic_consented", "exact_hold_only"):
            with self.subTest(key=key):
                self.assertFalse(prepare(GestureMicOwnerLedger(), **{key: False}))
        self.assertTrue(prepare(GestureMicOwnerLedger()))

    def test_prepare_requires_authoritative_idle_capri(self):
        for key in ("managed_capri", "voice_ready", "bridge_connected"):
            self.assertFalse(prepare(GestureMicOwnerLedger(), **{key: False}))
        for phase in ("recording", "confirming", "processing", "speaking",
                      "unknown", None):
            self.assertFalse(prepare(GestureMicOwnerLedger(),
                                     voice_phase=phase))

    def test_prepare_exact_dwell_and_numeric_types(self):
        for ms in (0, 299, 15001, 100000, True, "300"):
            self.assertFalse(prepare(GestureMicOwnerLedger(),
                                     pose_stable_ms=ms))
        self.assertTrue(prepare(GestureMicOwnerLedger(), pose_stable_ms=300))
        self.assertFalse(prepare(GestureMicOwnerLedger(), now_ms=True))

    def test_prepare_one_pending_and_no_duplicates(self):
        ledger = GestureMicOwnerLedger()
        self.assertTrue(prepare(ledger))
        self.assertFalse(prepare(ledger))
        self.assertFalse(prepare(ledger, request_id=REPLAY))
        self.assertEqual(ledger.pending, (SESSION, START, 1000))

    def test_ack_needs_exact_session_request_and_accepted_voice(self):
        for kwargs in (
            {"session_id": OTHER_SESSION},
            {"request_id": REPLAY},
            {"owner_token": OTHER_SESSION},
            {"owner_token": ""},
            {"accepted": False},
            {"accepted": 1},
            {"voice_phase": "idle"},
            {"now_ms": 999},
            {"now_ms": 1000 + MAX_PENDING_ACK_MS + 1},
        ):
            with self.subTest(kwargs=kwargs):
                ledger = GestureMicOwnerLedger()
                prepare(ledger)
                self.assertFalse(started(ledger, **kwargs))
                self.assertIsNone(ledger.active)

    def test_ack_success_creates_one_immutable_owner(self):
        ledger = GestureMicOwnerLedger()
        self.assertTrue(prepare(ledger))
        self.assertTrue(started(ledger))
        self.assertIsNone(ledger.pending)
        self.assertEqual(ledger.active, GestureMicLease(
            SESSION, START, OWNER, 1050))
        self.assertFalse(started(ledger))
        self.assertFalse(prepare(ledger, request_id=REPLAY))

    def test_stale_ack_after_timeout_never_opens_owner(self):
        ledger = GestureMicOwnerLedger()
        prepare(ledger)
        ledger.expire(1000 + MAX_PENDING_ACK_MS + 1)
        self.assertIsNone(ledger.pending)
        self.assertFalse(started(ledger, now_ms=1200))
        self.assertIsNone(ledger.active)

    def test_no_release_without_owner_cannot_touch_manual_f9(self):
        ledger = GestureMicOwnerLedger()
        self.assertEqual(end(ledger), "none")
        self.assertIsNone(ledger.active)
        prepare(ledger)
        self.assertEqual(end(ledger), "none")

    def test_release_rejects_stale_identity_or_disconnected_bridge(self):
        changes = (
            {"session_id": OTHER_SESSION},
            {"owner_token": OTHER_OWNER},
            {"request_id": START},
            {"request_id": "gmic-" + "Z"*32},
            {"bridge_connected": False},
            {"voice_phase": "idle"},
            {"now_ms": 1049},
            {"pose_released": False},
        )
        for kwargs in changes:
            with self.subTest(kwargs=kwargs):
                ledger = GestureMicOwnerLedger()
                prepare(ledger)
                started(ledger)
                self.assertEqual(end(ledger, **kwargs), "none")
                self.assertIsNotNone(ledger.active)

    def test_end_only_owner_normal_submit(self):
        ledger = GestureMicOwnerLedger()
        prepare(ledger)
        started(ledger)
        self.assertEqual(end(ledger), "submit_owner_only")
        self.assertIsNone(ledger.active)
        self.assertEqual(end(ledger), "none")

    def test_end_short_or_f12_cancels_only_owned_session(self):
        for change in (
            {"now_ms": 1050 + MIN_SUBMIT_MS - 1},
            {"emergency_stop": True, "pose_released": False},
            {"now_ms": 1050 + MAX_GESTURE_CAPTURE_MS},
        ):
            ledger = GestureMicOwnerLedger()
            prepare(ledger)
            started(ledger)
            self.assertEqual(end(ledger, **change), "cancel_owner_only")

    def test_stop_revokes_only_matching_session(self):
        ledger = GestureMicOwnerLedger()
        prepare(ledger)
        started(ledger)
        ledger.revoke_session(OTHER_SESSION)
        self.assertIsNotNone(ledger.active)
        ledger.revoke_session(SESSION)
        self.assertIsNone(ledger.active)
        self.assertEqual(end(ledger), "none")

    def test_revoke_pending_does_not_start_or_submit_audio(self):
        ledger = GestureMicOwnerLedger()
        prepare(ledger)
        ledger.revoke_session(SESSION)
        self.assertIsNone(ledger.pending)
        self.assertFalse(started(ledger))
        self.assertEqual(end(ledger), "none")

    def test_replay_start_and_stop_identifiers_never_work_twice(self):
        ledger = GestureMicOwnerLedger()
        prepare(ledger)
        started(ledger)
        self.assertEqual(end(ledger), "submit_owner_only")
        self.assertFalse(prepare(ledger))
        self.assertFalse(prepare(ledger, request_id=STOP))
        self.assertEqual(end(ledger), "none")

    def test_invalid_boolean_for_release_rejected(self):
        ledger = GestureMicOwnerLedger()
        prepare(ledger)
        started(ledger)
        self.assertEqual(end(ledger, emergency_stop=1), "none")
        self.assertEqual(end(ledger, pose_released="true"), "none")
        self.assertEqual(end(ledger, bridge_connected=1), "none")
        self.assertIsNotNone(ledger.active)

    def test_replay_registry_is_bounded_and_never_evicts_to_replay(self):
        ledger = GestureMicOwnerLedger()
        ledger._consumed.update(
            "gmic-" + format(i, "032x") for i in range(128))
        self.assertFalse(prepare(ledger))
        self.assertIsNone(ledger.pending)
        self.assertEqual(len(ledger._consumed), 128)

    def test_expire_without_pending_and_wrong_clock_safe(self):
        ledger = GestureMicOwnerLedger()
        ledger.expire(True)
        ledger.expire(-1)
        self.assertIsNone(ledger.pending)
        prepare(ledger)
        ledger.expire(500)
        self.assertIsNotNone(ledger.pending)
        ledger.expire(9999)
        self.assertIsNone(ledger.pending)


if __name__ == "__main__":
    unittest.main()
