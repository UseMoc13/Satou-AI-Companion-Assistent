"""G23.3a simulated authority tests; no real mic, camera or OS input."""
import unittest

from satou.voice.gesture_mic_authority_g233a import SimulatedVoiceOwner

SESSION = "a" * 32
OTHER = "b" * 32
START = "gmic-" + "c" * 32
STOP = "gmic-" + "d" * 32


def prepare(owner, **changes):
    kw = dict(session_id=SESSION, request_id=START, now_ms=1000,
              gesture_consented=True, mic_consented=True,
              exact_hold_only=True, pose_stable_ms=300,
              managed_capri=True, voice_ready=True, bridge_connected=True)
    kw.update(changes)
    return owner.prepare(**kw)


def acknowledge(owner, **changes):
    kw = dict(session_id=SESSION, request_id=START,
              now_ms=1050, recorder_is_recording=True)
    kw.update(changes)
    return owner.accept_recording(**kw)


def release(owner, **changes):
    kw = dict(session_id=SESSION, request_id=STOP, now_ms=1600,
              pose_released=True, emergency_stop=False,
              bridge_connected=True)
    kw.update(changes)
    return owner.release(**kw)


class OwnerAuthorityContractTests(unittest.TestCase):
    def test_no_ack_without_actual_state_fixture(self):
        owner = SimulatedVoiceOwner()
        prepare(owner)
        self.assertIsNone(acknowledge(owner, recorder_is_recording=False))
        self.assertIsNone(acknowledge(owner, recorder_is_recording=1))
        self.assertIsNone(owner.active_owner)

    def test_exact_pending_identity_required(self):
        owner = SimulatedVoiceOwner()
        prepare(owner)
        self.assertIsNone(acknowledge(owner, session_id=OTHER))
        self.assertIsNone(acknowledge(owner, request_id=STOP))
        self.assertIsNotNone(acknowledge(owner))

    def test_owner_token_generated_only_on_acceptance(self):
        owner = SimulatedVoiceOwner()
        prepare(owner)
        self.assertIsNone(owner.active_owner)
        ack = acknowledge(owner)
        self.assertTrue(ack.owner_token.startswith("gown-"))
        self.assertEqual(len(ack.owner_token), 37)
        self.assertEqual(ack.session_id, SESSION)

    def test_second_ack_and_start_denied(self):
        owner = SimulatedVoiceOwner()
        prepare(owner)
        acknowledge(owner)
        self.assertIsNone(acknowledge(owner))
        self.assertIsNone(prepare(owner, request_id=STOP))

    def test_wrong_session_cannot_stop_owner(self):
        owner = SimulatedVoiceOwner()
        prepare(owner)
        acknowledge(owner)
        self.assertIsNone(release(owner, session_id=OTHER))
        self.assertIsNotNone(owner.active_owner)

    def test_release_has_scoped_submit_intent(self):
        owner = SimulatedVoiceOwner()
        prepare(owner)
        acknowledge(owner)
        self.assertEqual(release(owner).action, "submit")
        self.assertIsNone(release(owner))

    def test_f12_emergency_has_cancel_intent(self):
        owner = SimulatedVoiceOwner()
        prepare(owner)
        acknowledge(owner)
        self.assertEqual(release(owner, pose_released=False,
                                 emergency_stop=True).action, "cancel")

    def test_disconnect_and_stale_ack_fail_closed(self):
        owner = SimulatedVoiceOwner()
        prepare(owner)
        owner.abort(SESSION)
        self.assertIsNone(acknowledge(owner))
        self.assertIsNone(release(owner))

    def test_independent_mic_consent_required(self):
        owner = SimulatedVoiceOwner()
        self.assertIsNone(prepare(owner, mic_consented=False))
        self.assertIsNone(acknowledge(owner))

    def test_early_stop_cancels(self):
        owner = SimulatedVoiceOwner()
        prepare(owner)
        acknowledge(owner)
        self.assertEqual(release(owner, now_ms=1051).action, "cancel")


if __name__ == "__main__":
    unittest.main()
