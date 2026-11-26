"""G10 display-only state contract, synthetic events only."""
import json
import unittest

from satou.control.gesture_status_g10 import GesturePhase, GestureStatusTracker


class GestureStatusTests(unittest.TestCase):
    def setUp(self):
        self.status = GestureStatusTracker()

    def begin(self):
        return self.status.begin(approved=True, gesture_lease_valid=True,
                                 input_lock_held=True)

    def arm(self):
        self.begin()
        self.status.event("stable")
        return self.status.event("open_anchor")

    def test_defaults_off_without_camera_authority(self):
        status = self.status.snapshot()
        self.assertEqual(status.phase, "off")
        self.assertFalse(status.camera_may_be_active)
        self.assertFalse(status.ready_for_gesture)

    def test_denied_consent_stays_fail_closed(self):
        result = self.status.begin(approved=False, gesture_lease_valid=True,
                                   input_lock_held=True)
        self.assertEqual(result.phase, "stopped")
        self.assertEqual(result.reason, "authorization_missing")

    def test_missing_lease_prevents_start(self):
        result = self.status.begin(approved=True, gesture_lease_valid=False,
                                   input_lock_held=True)
        self.assertEqual(result.reason, "authorization_missing")

    def test_missing_input_lock_prevents_start(self):
        result = self.status.begin(approved=True, gesture_lease_valid=True,
                                   input_lock_held=False)
        self.assertEqual(result.reason, "authorization_missing")

    def test_truthy_nonboolean_authorization_rejected(self):
        result = self.status.begin(approved="yes", gesture_lease_valid=True,
                                   input_lock_held=True)
        self.assertEqual(result.reason, "authorization_missing")

    def test_prearm_does_not_authorize_cursor_move(self):
        result = self.begin()
        self.assertEqual(result.phase, "prearm")
        self.assertFalse(result.ready_for_gesture)
        self.assertFalse(result.cursor_can_move_after_new_frame)

    def test_stable_waits_for_open_hand(self):
        self.begin()
        result = self.status.event("stable")
        self.assertEqual(result.phase, "waiting_hand")
        self.assertFalse(result.cursor_can_move_after_new_frame)

    def test_no_hand_still_waits(self):
        self.begin()
        self.status.event("stable")
        result = self.status.event("no_hand")
        self.assertEqual(result.phase, "waiting_hand")

    def test_open_anchor_then_moving(self):
        armed = self.arm()
        self.assertEqual(armed.phase, "armed")
        self.assertTrue(armed.cursor_can_move_after_new_frame)
        moved = self.status.event("move")
        self.assertEqual(moved.phase, "moving")

    def test_gesture_hold_drops_into_inert_pause(self):
        self.arm()
        self.status.event("move")
        paused = self.status.event("gesture_hold")
        self.assertEqual(paused.phase, "paused")
        self.assertFalse(paused.cursor_can_move_after_new_frame)

    def test_tracking_loss_pauses_and_requires_fresh_anchor(self):
        self.arm()
        paused = self.status.event("tracking_pause")
        self.assertEqual(paused.phase, "paused")
        self.assertFalse(paused.ready_for_gesture)
        resumed = self.status.event("open_anchor")
        self.assertEqual(resumed.phase, "armed")

    def test_f12_stops_from_prearm(self):
        self.begin()
        result = self.status.event("emergency_f12")
        self.assertEqual(result.reason, "emergency_f12")
        # Stop prevents movement immediately, but the camera may still be
        # open until the runner has actually completed cleanup.
        self.assertTrue(result.camera_may_be_active)
        self.assertFalse(result.cursor_can_move_after_new_frame)

    def test_manual_takeover_stops_from_moving(self):
        self.arm()
        self.status.event("move")
        result = self.status.event("manual_pointer_takeover")
        self.assertEqual(result.phase, "stopped")
        self.assertEqual(result.reason, "manual_pointer_takeover")

    def test_stopped_state_cannot_rearm(self):
        self.arm()
        self.status.event("emergency_f12")
        self.assertEqual(self.status.event("open_anchor").phase, "stopped")

    def test_second_begin_without_cleanup_denied(self):
        self.begin()
        result = self.status.begin(approved=True, gesture_lease_valid=True,
                                   input_lock_held=True)
        self.assertEqual(result.reason, "invalid_transition")

    def test_reset_requires_confirmed_release(self):
        self.begin()
        self.status.event("user_stop")
        self.assertEqual(self.status.reset_after_cleanup(released=False).phase,
                         "stopped")
        self.assertEqual(self.status.reset_after_cleanup(released=True).phase,
                         "off")

    def test_off_requires_confirmed_cleanup_after_f12(self):
        self.begin()
        stopped = self.status.event("emergency_f12")
        self.assertTrue(stopped.camera_may_be_active)
        off = self.status.reset_after_cleanup(released=True)
        self.assertFalse(off.camera_may_be_active)
        self.assertEqual(off.phase, "off")

    def test_unknown_payload_never_leaks(self):
        self.begin()
        result = self.status.event("PRIVATE WINDOW TITLE abc")
        self.assertEqual(result.reason, "invalid_transition")
        self.assertNotIn("PRIVATE", result.json())

    def test_nonstring_event_fails_closed(self):
        self.begin()
        result = self.status.event({"cursor": [100, 200]})
        self.assertEqual(result.reason, "invalid_event")
        self.assertNotIn("100", result.json())

    def test_json_has_only_five_safe_fields(self):
        result = self.begin()
        snapshot = json.loads(result.json())
        self.assertEqual(set(snapshot), {"phase", "reason",
                         "ready_for_gesture", "camera_may_be_active",
                         "cursor_can_move_after_new_frame"})

    def test_requires_explicit_cleanup_before_new_session(self):
        self.begin()
        self.status.event("session_limit")
        self.status.reset_after_cleanup(released=True)
        self.assertEqual(self.begin().phase, "prearm")

    def test_no_os_control_methods_exposed(self):
        for name in ("move", "click", "open_camera", "send_input",
                     "start_session", "set_cursor_pos"):
            self.assertFalse(hasattr(self.status, name))


if __name__ == "__main__":
    unittest.main()
