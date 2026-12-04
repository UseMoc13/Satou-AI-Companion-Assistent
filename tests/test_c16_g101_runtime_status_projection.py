"""C16 G10.1: pure runtime status projection, synthetic enums only."""
from __future__ import annotations

import json
import unittest

from satou.control.gesture_runtime_status_g101 import (
    LocalGestureStatusObserver, LocalStatusPublishError,
)


class LocalStatusProjectionTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.observer = LocalGestureStatusObserver(self.events.append)

    def begin(self):
        self.observer.begin(
            consent_confirmed=True, lease_valid=True, lock_held=True)

    def phases(self):
        return [json.loads(line)["phase"] for line in self.events]

    def test_begin_without_consent_refused(self):
        with self.assertRaises(LocalStatusPublishError):
            self.observer.begin(
                consent_confirmed=False, lease_valid=True, lock_held=True)
        self.assertEqual(self.phases(), ["stopped"])

    def test_begin_without_lease_refused(self):
        with self.assertRaises(LocalStatusPublishError):
            self.observer.begin(
                consent_confirmed=True, lease_valid=False, lock_held=True)
        self.assertEqual(self.phases(), ["stopped"])

    def test_begin_without_lock_refused(self):
        with self.assertRaises(LocalStatusPublishError):
            self.observer.begin(
                consent_confirmed=True, lease_valid=True, lock_held=False)
        self.assertEqual(self.phases(), ["stopped"])

    def test_prearm_then_stable_wait_anchor_move(self):
        self.begin()
        self.observer.stable()
        self.observer.observe_gate(status="armed", reason="first_open_frame")
        self.observer.observe_gate(status="moved", reason="bounded_motion")
        self.assertEqual(self.phases(),
                         ["prearm", "waiting_hand", "armed", "moving"])

    def test_waiting_no_hand_deduplicates(self):
        self.begin()
        self.observer.stable()
        for _ in range(20):
            self.observer.observe_gate(
                status="paused", reason="waiting_for_hand")
        self.assertEqual(self.phases(), ["prearm", "waiting_hand"])

    def test_moving_to_tracking_pause_to_reanchor(self):
        self.begin()
        self.observer.stable()
        self.observer.observe_gate(status="armed", reason="first_open_frame")
        self.observer.observe_gate(status="moved", reason="bounded_motion")
        self.observer.observe_gate(status="paused", reason="reacquiring_hand")
        self.observer.observe_gate(status="armed", reason="first_open_frame")
        self.assertEqual(self.phases()[-3:], ["moving", "paused", "armed"])

    def test_hold_to_pause(self):
        self.begin()
        self.observer.stable()
        self.observer.observe_gate(status="armed", reason="first_open_frame")
        self.observer.observe_gate(status="paused", reason="hand_not_open")
        self.assertEqual(self.phases()[-1], "paused")

    def test_deadzone_does_not_invent_pause(self):
        self.begin()
        self.observer.stable()
        self.observer.observe_gate(status="armed", reason="first_open_frame")
        self.observer.observe_gate(status="paused", reason="deadzone")
        self.assertEqual(self.phases()[-1], "armed")

    def test_f12_stopped_before_cleanup_still_camera_uncertain(self):
        self.begin()
        self.observer.observe_gate(status="stopped", reason="emergency_f12")
        snapshot = json.loads(self.events[-1])
        self.assertEqual(snapshot["phase"], "stopped")
        self.assertTrue(snapshot["camera_may_be_active"])
        self.assertFalse(snapshot["cursor_can_move_after_new_frame"])

    def test_after_release_off_no_camera(self):
        self.begin()
        self.observer.stop("emergency_f12")
        self.observer.cleaned_up(released=True)
        snapshot = json.loads(self.events[-1])
        self.assertEqual(snapshot["phase"], "off")
        self.assertFalse(snapshot["camera_may_be_active"])

    def test_release_denied_keeps_stopped(self):
        self.begin()
        self.observer.stop("emergency_f12")
        self.observer.cleaned_up(released=False)
        self.assertEqual(self.phases()[-1], "stopped")
        self.assertTrue(json.loads(self.events[-1])["camera_may_be_active"])

    def test_unknown_stop_reason_cannot_echo_private_data(self):
        self.begin()
        self.observer.stop("private_name_12345")
        self.assertEqual(json.loads(self.events[-1])["reason"], "operator_stop")
        self.assertNotIn("12345", "".join(self.events))

    def test_repeated_movement_is_coalesced(self):
        self.begin()
        self.observer.stable()
        self.observer.observe_gate(status="armed", reason="first_open_frame")
        for _ in range(400):
            self.observer.observe_gate(status="moved", reason="bounded_motion")
        self.assertEqual(len(self.events), 4)

    def test_rejected_payload_has_no_coordinates(self):
        self.begin()
        self.observer.stable()
        self.observer.observe_gate(status="paused", reason="location=500,400")
        self.assertNotIn("500", "".join(self.events))

    def test_sink_failure_is_sanitized(self):
        def bad_sink(_):
            raise ValueError("private_window_title")
        other = LocalGestureStatusObserver(bad_sink)
        with self.assertRaises(LocalStatusPublishError) as result:
            other.begin(consent_confirmed=True, lease_valid=True, lock_held=True)
        self.assertEqual(str(result.exception), "status_sink_unavailable")
        self.assertNotIn("private", str(result.exception))

    def test_invalid_sink_denied(self):
        with self.assertRaises(TypeError):
            LocalGestureStatusObserver(None)


if __name__ == "__main__":
    unittest.main()
