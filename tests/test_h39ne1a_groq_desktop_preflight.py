"""Synthetic, no-network tests for future trusted desktop Groq consent."""
from dataclasses import replace
import unittest

from satou.core.groq_desktop_preflight_h39ne1 import (
    GroqDesktopSnapshot, evaluate_groq_desktop_preflight,
)


def ready(**kwargs):
    base = GroqDesktopSnapshot(
        action="on", owner_ui_click=True, connected_managed_session=True,
        explicit_confirmation=True, feature_enabled=True,
        character="capri", interaction_mode="companion",
        voice_phase="idle", request_pending=False,
        tool_approval_pending=False, gesture_active=False,
    )
    return replace(base, **kwargs)


class H39NE1AGroqPreflightTests(unittest.TestCase):
    def denied(self, data, reason):
        result = evaluate_groq_desktop_preflight(data)
        self.assertEqual((result.candidate, result.reason, result.preflight_only),
                         (False, reason, True))

    def test_off_by_default(self):
        self.denied(GroqDesktopSnapshot(), "unsupported_action")

    def test_on_is_only_preflight(self):
        result = evaluate_groq_desktop_preflight(ready())
        self.assertEqual((result.candidate, result.reason, result.preflight_only),
                         (True, "owner_optin_candidate_only", True))

    def test_unknown_or_nonliteral_action_blocked(self):
        for action in ("auto", "execute", "!cloud", "ON", "", None):
            self.denied(ready(action=action), "unsupported_action")

    def test_user_ownership_cannot_be_omitted(self):
        for data in (ready(owner_ui_click=False), ready(connected_managed_session=False)):
            self.denied(data, "trusted_ui_required")

    def test_no_model_or_voice_can_request_it(self):
        for data in (ready(owner_ui_click="true"), ready(owner_ui_click=None)):
            self.denied(data, "trusted_ui_required")

    def test_fresh_confirmation_is_separate_from_click(self):
        self.denied(ready(explicit_confirmation=False), "fresh_confirmation_required")

    def test_feature_flag_alone_does_not_grant_cloud(self):
        self.denied(ready(feature_enabled=False), "feature_disabled")

    def test_only_capri_companion(self):
        for data in (ready(character="satou"), ready(interaction_mode="assistant")):
            self.denied(data, "companion_mode_required")

    def test_idle_and_no_pending_request(self):
        for data in (ready(voice_phase="speaking"), ready(voice_phase="recording"),
                     ready(request_pending=True)):
            self.denied(data, "session_busy")

    def test_approval_and_gesture_interruptions_block(self):
        for data in (ready(tool_approval_pending=True), ready(gesture_active=True)):
            self.denied(data, "interruption_guard")

    def test_off_is_available_even_during_busy_session(self):
        data = ready(action="off", explicit_confirmation=False,
                     voice_phase="recording", request_pending=True,
                     gesture_active=True, tool_approval_pending=True)
        self.assertEqual(evaluate_groq_desktop_preflight(data).reason,
                         "owner_read_or_revoke_candidate")

    def test_status_is_read_only(self):
        result = evaluate_groq_desktop_preflight(ready(action="status",
                                                       explicit_confirmation=False))
        self.assertTrue(result.candidate and result.preflight_only)

    def test_revoke_still_requires_trusted_ui(self):
        self.denied(ready(action="off", owner_ui_click=False), "trusted_ui_required")

    def test_fail_closed_invalid_object(self):
        self.denied({"action": "on", "owner_ui_click": True}, "invalid_snapshot")

    def test_no_prompt_secrets_or_tool_arguments_in_contract(self):
        self.assertFalse(set(vars(ready())) & {
            "message", "text", "prompt", "api_key", "memory", "screen",
            "file", "tool_args", "transcript",
        })
        self.assertEqual(set(vars(evaluate_groq_desktop_preflight(ready()))),
                         {"candidate", "reason", "preflight_only"})


if __name__ == "__main__":
    unittest.main()
