"""G23.3r: focus alone cannot disarm the consented gesture gate.

Strictly synthetic; no webcam, desktop input, mic or cloud.
"""
import unittest

from satou.control.gesture_focus_observer_g233r import foreground_changed


class FocusObserverTests(unittest.TestCase):
    def test_real_foreground_change_is_observed(self):
        self.assertTrue(foreground_changed(101, 202))

    def test_same_window_is_not_a_change(self):
        self.assertFalse(foreground_changed(101, 101))

    def test_absent_window_never_authorizes_handoff(self):
        self.assertFalse(foreground_changed(None, 101))
        self.assertFalse(foreground_changed(101, None))

    def test_invalid_window_values_do_not_authorize_handoff(self):
        self.assertFalse(foreground_changed(0, 202))
        self.assertFalse(foreground_changed(101, -8))
        self.assertFalse(foreground_changed("101", 202))


class FocusGateRegressionTests(unittest.TestCase):
    def setUp(self):
        # Import inside setUp so unittest discovery does NOT collect the
        # historical TestCase class a second time in this module.
        from test_c16_g193_mapping_runtime_optin import G193FakeInputGateTests
        self.case = G193FakeInputGateTests(
            "test_never_triggers_without_neutral_rearm")
        self.case.setUp()
        self.gate = self.case.gate
        self.cursor = self.case.cursor

    def arm(self):
        return self.case.arm()

    def step(self, pose, ms):
        return self.case.step(pose, ms)
    def test_settings_focus_change_does_not_reset_armed_cursor(self):
        self.arm()
        self.gate.external_handoff_enabled = True
        self.assertTrue(foreground_changed(101, 202))
        self.assertTrue(self.gate.ready)
        self.assertFalse(self.gate.finished)
        result = self.step("open_palm", 300)
        self.assertEqual(result.state, "paused")
        self.assertFalse(self.gate.finished)
        self.assertTrue(self.gate.ready)

    def test_physical_mouse_handoff_still_needs_open_palm(self):
        self.arm()
        self.gate.external_handoff_enabled = True
        self.cursor.xy = (820, 580)
        paused = self.step("open_palm", 300)
        self.assertEqual(paused.reason, "external_pointer_handoff")
        self.assertFalse(self.gate.finished)
        self.assertTrue(self.gate.resume_after_external_pointer(350))
        self.assertFalse(self.gate.ready)
        self.step("open_palm", 400)
        self.step("open_palm", 600)
        self.assertTrue(self.gate.ready)
        self.assertFalse(self.gate.finished)


if __name__ == "__main__":
    unittest.main()
