"""G23.3h trusted parent subprocess lease regressions (offline)."""
import unittest

from satou.control.gesture_mic_child_lease_g233h import (
    TrustedGestureChildLease,
)

S = "a" * 32
OTHER = "b" * 32


class ChildLeaseTests(unittest.TestCase):
    def test_defaults_unbound_and_no_exit(self):
        lease = TrustedGestureChildLease()
        self.assertIsNone(lease.session_id)
        self.assertIsNone(lease.complete(object(), confirmed_terminated=True))

    def test_bind_mints_session_when_unspecified(self):
        lease = TrustedGestureChildLease()
        ident = lease.bind(object())
        self.assertEqual(len(ident), 32)
        self.assertTrue(all(c in "0123456789abcdef" for c in ident))

    def test_explicit_session_must_match_grammar(self):
        lease = TrustedGestureChildLease()
        for bad in ("wrong", S.upper(), True, 123, S + "x"):
            self.assertIsNone(lease.bind(object(), session_id=bad))
        self.assertEqual(lease.bind(object(), session_id=S), S)

    def test_second_process_cannot_take_over(self):
        lease = TrustedGestureChildLease()
        process = object()
        lease.bind(process, session_id=S)
        self.assertIsNone(lease.bind(object(), session_id=OTHER))
        self.assertEqual(lease.session_id, S)

    def test_wrong_process_cannot_revoke(self):
        lease = TrustedGestureChildLease()
        lease.bind(object(), session_id=S)
        self.assertIsNone(lease.complete(object(), confirmed_terminated=True))
        self.assertEqual(lease.session_id, S)

    def test_not_confirmed_exit_is_inert(self):
        lease = TrustedGestureChildLease()
        process = object()
        lease.bind(process, session_id=S)
        self.assertIsNone(lease.complete(process, confirmed_terminated=False))
        self.assertIsNone(lease.complete(process, confirmed_terminated=1))
        self.assertEqual(lease.session_id, S)

    def test_f12_trusted_exit_cancels_once(self):
        lease = TrustedGestureChildLease()
        process = object()
        lease.bind(process, session_id=S)
        result = lease.complete(process, confirmed_terminated=True,
                                runtime_reason="emergency_f12")
        self.assertEqual((result.session_id, result.reason), (S, "f12"))
        self.assertIsNone(lease.complete(process, confirmed_terminated=True))

    def test_camera_error_maps_to_disconnect(self):
        lease = TrustedGestureChildLease()
        process = object()
        lease.bind(process, session_id=S)
        result = lease.complete(process, confirmed_terminated=True,
                                runtime_reason="camera_frame_stalled")
        self.assertEqual(result.reason, "camera_disconnected")

    def test_unknown_exit_reason_is_conservative_cancel(self):
        lease = TrustedGestureChildLease()
        process = object()
        lease.bind(process, session_id=S)
        result = lease.complete(process, confirmed_terminated=True,
                                runtime_reason="stdout_fake_ok")
        self.assertEqual(result.reason, "bridge_disconnected")

    def test_hard_kill_without_stdout_is_cancel(self):
        lease = TrustedGestureChildLease()
        process = object()
        lease.bind(process, session_id=S)
        result = lease.abandon(process)
        self.assertEqual(result.reason, "bridge_disconnected")

    def test_old_process_does_not_cancel_new_session(self):
        lease = TrustedGestureChildLease()
        old, new = object(), object()
        lease.bind(old, session_id=S)
        lease.abandon(old)
        lease.bind(new, session_id=OTHER)
        self.assertIsNone(lease.abandon(old))
        self.assertEqual(lease.session_id, OTHER)

    def test_generation_increments_on_new_bind(self):
        lease = TrustedGestureChildLease()
        p = object()
        lease.bind(p, session_id=S)
        gen = lease.generation
        lease.abandon(p)
        lease.bind(object(), session_id=OTHER)
        self.assertEqual(lease.generation, gen + 1)


if __name__ == "__main__":
    unittest.main()
