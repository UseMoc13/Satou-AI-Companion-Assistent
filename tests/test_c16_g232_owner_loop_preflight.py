"""G23.2 synthetic preflight tests: no camera, recorder, GUI or cloud."""
import json
import unittest

from satou.voice.gesture_mic_owner_gate_g232 import OwnerLoopMicPreflight

S = "a" * 32
OTHER = "b" * 32
R1 = "gmic-" + "c" * 32
R2 = "gmic-" + "d" * 32
OWNER = "gown-" + "e" * 32


def start(gate, **changes):
    kw = dict(session_id=S, request_id=R1, now_ms=1000,
              gesture_consented=True, mic_consented=True,
              exact_hold_only=True, pose_stable_ms=300,
              managed_capri=True, voice_ready=True,
              voice_phase="idle", bridge_connected=True)
    kw.update(changes)
    return gate.start(**kw)


def ack(gate, **changes):
    kw = dict(session_id=S, request_id=R1, owner_token=OWNER,
              now_ms=1020, voice_phase="recording", accepted=True,
              owner_loop_verified=True)
    kw.update(changes)
    return gate.acknowledge_start(**kw)


def stop(gate, **changes):
    kw = dict(session_id=S, owner_token=OWNER, request_id=R2,
              now_ms=1700, voice_phase="recording",
              pose_released=True, emergency_stop=False,
              bridge_connected=True)
    kw.update(changes)
    return gate.stop(**kw)


class OwnerLoopPreflightTests(unittest.TestCase):
    def test_start_is_intent_only(self):
        gate = OwnerLoopMicPreflight()
        intent = start(gate)
        self.assertEqual(intent.action, "start")
        self.assertEqual(json.loads(intent.packet)["payload"]["owner_token"], "")
        self.assertIsNone(gate.ledger.active)

    def test_no_independent_consent_no_start(self):
        for key in ("mic_consented", "gesture_consented", "exact_hold_only"):
            with self.subTest(key=key):
                self.assertIsNone(start(OwnerLoopMicPreflight(), **{key: False}))

    def test_manual_f9_busy_cannot_be_owned(self):
        self.assertIsNone(start(OwnerLoopMicPreflight(), voice_phase="recording"))

    def test_unverified_ack_rejected(self):
        gate = OwnerLoopMicPreflight()
        start(gate)
        self.assertFalse(ack(gate, owner_loop_verified=False))
        self.assertIsNone(gate.ledger.active)

    def test_ack_must_match_session_and_request(self):
        gate = OwnerLoopMicPreflight()
        start(gate)
        self.assertFalse(ack(gate, session_id=OTHER))
        self.assertFalse(ack(gate, request_id=R2))
        self.assertTrue(ack(gate))

    def test_release_submits_exact_owner_only(self):
        gate = OwnerLoopMicPreflight()
        start(gate)
        ack(gate)
        intent = stop(gate)
        self.assertEqual(intent.action, "submit")
        payload = json.loads(intent.packet)["payload"]
        self.assertEqual(payload["owner_token"], OWNER)
        self.assertIsNone(stop(gate))

    def test_short_hold_cancels(self):
        gate = OwnerLoopMicPreflight()
        start(gate)
        ack(gate)
        self.assertEqual(stop(gate, now_ms=1021).action, "cancel")

    def test_emergency_stop_cancels(self):
        gate = OwnerLoopMicPreflight()
        start(gate)
        ack(gate)
        self.assertEqual(stop(gate, emergency_stop=True,
                              pose_released=False).action, "cancel")

    def test_wrong_owner_never_stops(self):
        gate = OwnerLoopMicPreflight()
        start(gate)
        ack(gate)
        self.assertIsNone(stop(gate, owner_token="gown-" + "f"*32))
        self.assertIsNotNone(gate.ledger.active)

    def test_disconnect_revokes_only_local_proof(self):
        gate = OwnerLoopMicPreflight()
        start(gate)
        ack(gate)
        gate.disconnect(S)
        self.assertIsNone(stop(gate))
        self.assertIsNone(gate.ledger.active)

    def test_stale_ack_fail_closed(self):
        gate = OwnerLoopMicPreflight()
        start(gate)
        self.assertFalse(ack(gate, now_ms=4000))
        self.assertIsNone(gate.ledger.active)


if __name__ == "__main__":
    unittest.main()
