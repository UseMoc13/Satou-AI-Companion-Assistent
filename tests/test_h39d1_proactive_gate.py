"""Offline-only regression tests for H39-D1. No camera, tools or model."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import unittest

from satou.core.proactive_gate_h39d1 import (
    ProactiveSnapshot, evaluate_proactive_candidate,
)

WIB = timezone(timedelta(hours=7))
NOW = datetime(2026, 11, 28, 16, 45, tzinfo=WIB)


def ready(**kwargs):
    base = ProactiveSnapshot(
        opted_in=True, character="capri", mode="companion",
        route="local", session_ready=True, voice_phase="idle",
        user_idle_seconds=601, fullscreen=False, modal_open=False,
        approval_pending=False, gesture_active=False,
        now_local=NOW, candidates_today=0,
    )
    return replace(base, **kwargs)


class H39D1GateTests(unittest.TestCase):
    def assert_denied(self, snapshot, reason):
        decision = evaluate_proactive_candidate(snapshot)
        self.assertFalse(decision.eligible)
        self.assertTrue(decision.candidate_only)
        self.assertEqual(decision.reason, reason)

    def test_default_fails_closed(self):
        self.assert_denied(ProactiveSnapshot(), "disabled")

    def test_eligible_still_only_shadow(self):
        result = evaluate_proactive_candidate(ready())
        self.assertEqual((result.eligible, result.reason, result.candidate_only),
                         (True, "candidate_shadow_only", True))

    def test_explicit_opt_in_required(self):
        self.assert_denied(ready(opted_in=False), "disabled")

    def test_only_capri_companion(self):
        for item in (ready(character="satou"), ready(mode="assistant"),
                     ready(character="")):
            self.assert_denied(item, "wrong_character_or_mode")

    def test_cloud_and_fallback_denied(self):
        for route in ("cloud", "groq", "fallback", "", "LOCAL"):
            self.assert_denied(ready(route=route), "nonlocal_route")

    def test_voice_or_session_busy_denied(self):
        for item in (ready(voice_phase="speaking"),
                     ready(voice_phase="recording"),
                     ready(voice_phase="confirming"),
                     ready(session_ready=False)):
            self.assert_denied(item, "session_busy")

    def test_interruption_guards(self):
        for key in ("fullscreen", "modal_open", "approval_pending",
                    "gesture_active"):
            self.assert_denied(ready(**{key: True}), "interruption_guard")

    def test_idle_threshold_and_invalid_type(self):
        for value in (0, 300, 599, True, -1, "3600"):
            self.assert_denied(ready(user_idle_seconds=value),
                               "not_idle_long_enough")

    def test_overnight_quiet_hours_edges(self):
        for hour, minute in ((22, 0), (23, 59), (0, 0), (6, 59)):
            self.assert_denied(
                ready(now_local=NOW.replace(hour=hour, minute=minute)),
                "quiet_hours")
        self.assertTrue(evaluate_proactive_candidate(
            ready(now_local=NOW.replace(hour=7, minute=0))).eligible)

    def test_daytime_quiet_hours(self):
        self.assert_denied(ready(quiet_hours="12:00-17:00"), "quiet_hours")
        self.assertTrue(evaluate_proactive_candidate(
            ready(quiet_hours="17:00-12:00")).eligible)

    def test_equal_quiet_hours_disable_window(self):
        self.assertTrue(evaluate_proactive_candidate(
            ready(quiet_hours="00:00-00:00",
                  now_local=NOW.replace(hour=3))).eligible)

    def test_malformed_quiet_hours_fail_closed(self):
        for value in ("22:00-7:00", "25:00-07:00", "22:60-07:00",
                      "", "00:00;00:00", None, 123):
            self.assert_denied(ready(quiet_hours=value),
                               "invalid_quiet_hours")

    def test_naive_or_missing_time_denied(self):
        for now in (None, datetime(2026, 11, 28, 16, 45)):
            self.assert_denied(ready(now_local=now), "invalid_local_time")

    def test_eight_hour_cooldown_and_future_timestamp(self):
        self.assert_denied(
            ready(last_candidate_at=NOW - timedelta(hours=7)), "cooldown")
        self.assert_denied(
            ready(last_candidate_at=NOW + timedelta(minutes=1)), "cooldown")
        self.assertTrue(evaluate_proactive_candidate(
            ready(last_candidate_at=NOW - timedelta(hours=8))).eligible)

    def test_one_daily_candidate_max(self):
        for count in (1, 2, -1, True, "0"):
            self.assert_denied(ready(candidates_today=count), "daily_limit")

    def test_previous_time_must_be_timezone_aware(self):
        self.assert_denied(
            ready(last_candidate_at=NOW.replace(tzinfo=None)),
            "invalid_previous_time")

    def test_wrong_snapshot_type_denied(self):
        self.assert_denied({"opted_in": True}, "invalid_snapshot")

    def test_no_private_text_or_executable_action_in_contract(self):
        result = evaluate_proactive_candidate(ready())
        self.assertEqual(set(vars(result)),
                         {"eligible", "reason", "candidate_only"})
        self.assertFalse(set(vars(ready())) &
                         {"message", "prompt", "memory", "screen", "tool",
                          "contact"})


if __name__ == "__main__":
    unittest.main()
