"""G24.5b deterministic cosmetic status regression, no camera or OS input."""
import unittest
from satou.control.gesture_state_feedback_g245b import (
    KINDS, ACTIVE_MODES, StateFeedbackPulse, state_for_decision
)


class GestureStateFeedbackTests(unittest.TestCase):
    def test_six_closed_states(self):
        self.assertEqual(KINDS, (
            "clear", "rearm", "hold", "cooldown", "rate", "handoff"))

    def test_timed_same_pose_auto_rearm_is_rearm_not_rate(self):
        self.assertEqual(state_for_decision(
            "mapped_auto_rearm_wait", "hold"), "rearm")
        self.assertEqual(state_for_decision(
            "mapped_auto_rearm_wait", "click"), "rearm")

    def test_horns_click_requires_neutral(self):
        self.assertEqual(state_for_decision(
            "mapped_requires_neutral", "click"), "rearm")

    def test_horns_click_requires_new_neutral_after_trigger(self):
        self.assertEqual(state_for_decision(
            "mapped_requires_new_neutral", "click"), "rearm")

    def test_navigation_rearm(self):
        self.assertEqual(state_for_decision(
            "mapped_navigation_rearm", "nav"), "rearm")

    def test_keyboard_rearm(self):
        self.assertEqual(state_for_decision(
            "mapped_requires_new_neutral", "keyboard"), "rearm")

    def test_trigger_first_wait(self):
        self.assertEqual(state_for_decision(
            "mapped_trigger_first", "hold"), "rearm")

    def test_pose_stabilization(self):
        self.assertEqual(state_for_decision(
            "mapped_pose_dwell", "click"), "hold")

    def test_action_dwell(self):
        self.assertEqual(state_for_decision(
            "mapped_action_dwell", "click"), "hold")

    def test_prepress_classifier_blip_is_hold_not_clear(self):
        self.assertEqual(state_for_decision(
            "mapped_pose_blip_guard", "hold"), "hold")

    def test_keyboard_dwell(self):
        self.assertEqual(state_for_decision(
            "mapped_keyboard_dwell", "keyboard"), "hold")

    def test_scroll_dwell(self):
        self.assertEqual(state_for_decision(
            "mapped_scroll_dwell", "scroll"), "hold")

    def test_hover_settle(self):
        self.assertEqual(state_for_decision(
            "mapped_hover_settle", "click"), "hold")

    def test_explicit_short_cooldown_is_not_rate(self):
        self.assertEqual(state_for_decision(
            "mapped_cooldown", "click"), "cooldown")

    def test_click_quota_denial(self):
        self.assertEqual(state_for_decision(
            "mapped_action_rate_limit", "click"), "rate")

    def test_scroll_quota_denial(self):
        self.assertEqual(state_for_decision(
            "mapped_scroll_rate_limit", "scroll"), "rate")

    def test_drag_quota_denial(self):
        self.assertEqual(state_for_decision(
            "mapped_drag_rate_limit", "drag"), "rate")

    def test_physical_handoff_while_horns_recognized(self):
        self.assertEqual(state_for_decision(
            "no_hand_no_interaction", "click", handoff=True), "handoff")

    def test_physical_handoff_moving_cursor(self):
        self.assertEqual(state_for_decision(
            "no_hand_no_interaction", "move", handoff=True), "handoff")

    def test_cursor_output_blocked_is_handoff_not_rate(self):
        self.assertEqual(state_for_decision(
            "cursor_output_blocked", "move"), "handoff")

    def test_safe_hold_limit_demands_rearm(self):
        self.assertEqual(state_for_decision(
            "hold_safety_limit", "hold"), "rearm")

    def test_scroll_hold_limit_demands_rearm(self):
        self.assertEqual(state_for_decision(
            "scroll_hold_cap", "scroll"), "rearm")

    def test_mapped_cursor_move_is_not_blocked(self):
        self.assertEqual(state_for_decision(
            "mapped_cursor_only", "move"), "clear")

    def test_ordinary_trigger_success_clears_label(self):
        self.assertEqual(state_for_decision(
            "mapped_left_click", "click"), "clear")

    def test_no_hand_is_not_fake_cooldown(self):
        self.assertEqual(state_for_decision(
            "no_hand_no_interaction", "click"), "clear")

    def test_open_palm_and_disabled_mapping_do_not_show(self):
        self.assertEqual(state_for_decision(
            "mapped_action_rate_limit", "off"), "clear")
        self.assertEqual(state_for_decision(
            "mapped_requires_neutral", "pause"), "clear")
        self.assertEqual(state_for_decision(
            "mapped_cooldown", "none"), "clear")

    def test_idle_budget_full_without_attempt_does_not_show(self):
        self.assertEqual(state_for_decision(
            "mapped_requires_new_neutral", "click"), "rearm")
        self.assertEqual(state_for_decision(
            "mapped_pose_disabled", "click"), "clear")

    def test_unknown_and_nonstring_inputs_fail_closed(self):
        for bad in (None, 2, "raw_window_title", "camera_frame"):
            self.assertEqual(state_for_decision(bad, "click"), "clear")
            self.assertEqual(state_for_decision("mapped_cooldown", bad), "clear")
        self.assertEqual(state_for_decision(
            "mapped_requires_neutral", "click", handoff=1), "clear")

    def test_no_duplicate_frame_emissions(self):
        pulse = StateFeedbackPulse()
        self.assertIsNone(pulse.update("rearm", 0))
        self.assertIsNone(pulse.update("rearm", 179))
        self.assertEqual(pulse.update("rearm", 180),
                         "[C16-G245B] state=rearm")
        self.assertIsNone(pulse.update("rearm", 200))
        self.assertIsNone(pulse.update("rearm", 1079))
        self.assertEqual(pulse.update("rearm", 1080),
                         "[C16-G245B] state=rearm")

    def test_transient_dwell_never_flickers(self):
        pulse = StateFeedbackPulse()
        self.assertIsNone(pulse.update("hold", 0))
        self.assertIsNone(pulse.update("clear", 130))
        self.assertIsNone(pulse.update("clear", 450))

    def test_clear_immediate_after_rearm(self):
        pulse = StateFeedbackPulse()
        pulse.update("rearm", 0)
        pulse.update("rearm", 200)
        self.assertEqual(pulse.update("clear", 201),
                         "[C16-G245B] state=clear")
        self.assertIsNone(pulse.update("clear", 210))

    def test_rate_is_immediate_on_genuine_gate_denial(self):
        pulse = StateFeedbackPulse()
        self.assertEqual(pulse.update("rate", 0),
                         "[C16-G245B] state=rate")
        self.assertIsNone(pulse.update("rate", 60))
        self.assertEqual(pulse.update("clear", 61),
                         "[C16-G245B] state=clear")

    def test_rapid_rearm_hold_transition_waits_for_stability(self):
        pulse = StateFeedbackPulse()
        self.assertIsNone(pulse.update("rearm", 0))
        self.assertIsNone(pulse.update("hold", 100))
        self.assertEqual(pulse.update("hold", 280),
                         "[C16-G245B] state=hold")

    def test_rate_followed_by_rearm_waits_to_publish(self):
        pulse = StateFeedbackPulse()
        pulse.update("rate", 0)
        self.assertIsNone(pulse.update("rearm", 20))
        self.assertEqual(pulse.update("rearm", 200),
                         "[C16-G245B] state=rearm")

    def test_time_and_untrusted_states_rejected(self):
        pulse = StateFeedbackPulse()
        for val in ("wrong", None, [], {"state": "rearm"}):
            self.assertIsNone(pulse.update(val, 500))
        for stamp in (-1, 0.5, "500", True):
            self.assertIsNone(pulse.update("rearm", stamp))

    def test_backwards_time_never_emits(self):
        pulse = StateFeedbackPulse()
        pulse.update("rearm", 500)
        self.assertIsNone(pulse.update("rearm", 400))

    def test_recover_after_clear_and_new_state(self):
        pulse = StateFeedbackPulse()
        pulse.update("hold", 0)
        pulse.update("hold", 180)
        pulse.update("clear", 200)
        self.assertIsNone(pulse.update("handoff", 220))
        self.assertEqual(pulse.update("handoff", 400),
                         "[C16-G245B] state=handoff")


if __name__ == "__main__":
    unittest.main()
