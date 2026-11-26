"""S16-A3 fail-closed fallback simulation: no API key or network needed."""
import unittest
from dataclasses import FrozenInstanceError
from unittest.mock import patch

from satou.core.cloud_privacy_gateway_h39 import FIXTURE
from satou.core.provider_privacy_contract_s16 import (
    RoutingRequest, Source, Destination, RoutingDecision, decide,
)
from satou.core.provider_fallback_policy_s16 import (
    Failure, FallbackState, select_plan, record_failure,
    record_success, fallback_status_lines,
)


def cloud_decision():
    return decide(RoutingRequest("capri", FIXTURE, Source.PUBLIC_SYNTHETIC, True),
                  synthetic_preview=True)


class FallbackContractTests(unittest.TestCase):
    def test_missing_key_is_local_without_http_or_state_change(self):
        state = FallbackState()
        plan = select_plan(cloud_decision(), state, now=0, api_key_present=False)
        self.assertEqual(plan.destination, Destination.LOCAL_QWEN)
        self.assertEqual(plan.reason, "no_api_key")
        self.assertEqual(plan.cloud_attempts_allowed, 0)
        self.assertIsNone(plan.cloud_payload)
        self.assertIs(plan.state, state)

    def test_private_sources_never_cloud_even_with_key(self):
        for source in (Source.MICROPHONE, Source.TYPED_DESKTOP,
                       Source.TYPED_TERMINAL, Source.FILE, Source.SCREEN,
                       Source.MEMORY, Source.TOOL_OUTPUT,
                       Source.MODEL_OUTPUT, Source.CAMERA):
            with self.subTest(source=source):
                decision = decide(RoutingRequest(
                    "capri", FIXTURE, source, True), synthetic_preview=True)
                plan = select_plan(decision, FallbackState(), now=1,
                                   api_key_present=True)
                self.assertEqual(plan.destination, Destination.LOCAL_QWEN)
                self.assertIsNone(plan.cloud_payload)

    def test_satou_never_attempts_cloud(self):
        decision = decide(RoutingRequest("satou", FIXTURE,
                                        Source.PUBLIC_SYNTHETIC, True),
                          synthetic_preview=True)
        self.assertEqual(select_plan(decision, FallbackState(), now=5,
                                     api_key_present=True).cloud_attempts_allowed, 0)

    def test_each_failure_is_local_and_starts_cooldown(self):
        for category in Failure:
            with self.subTest(category=category):
                original = select_plan(cloud_decision(), FallbackState(),
                                       now=10, api_key_present=True)
                self.assertEqual(original.cloud_attempts_allowed, 1)
                fallback = record_failure(original, category, now=11)
                self.assertEqual(fallback.destination, Destination.LOCAL_QWEN)
                self.assertIsNone(fallback.cloud_payload)
                self.assertEqual(fallback.cloud_attempts_allowed, 0)
                self.assertGreater(fallback.state.cooldown_until, 11)
                self.assertEqual(fallback.state.last_failure, category)
                pending = select_plan(cloud_decision(), fallback.state,
                                      now=12, api_key_present=True)
                self.assertEqual(pending.reason, "cooldown")
                later = select_plan(cloud_decision(), fallback.state,
                                    now=fallback.state.cooldown_until,
                                    api_key_present=True)
                self.assertEqual(later.destination, Destination.CLOUD_GROQ)

    def test_fallback_has_no_retries_after_failed_plan(self):
        prior = select_plan(cloud_decision(), FallbackState(),
                            now=10, api_key_present=True)
        local = record_failure(prior, Failure.RATE_LIMITED, now=11)
        with self.assertRaises(PermissionError):
            record_failure(local, Failure.TIMEOUT, now=12)

    def test_fake_cloud_decisions_cannot_bypass_gate(self):
        fake = RoutingDecision(Destination.CLOUD_GROQ,
                               "reviewed_fixture", "My private password")
        with self.assertRaises(PermissionError):
            select_plan(fake, FallbackState(), now=0, api_key_present=True)
        fake2 = RoutingDecision(Destination.CLOUD_GROQ, "fake", FIXTURE)
        with self.assertRaises(PermissionError):
            select_plan(fake2, FallbackState(), now=0, api_key_present=True)

    def test_state_is_immutable_and_time_is_validated(self):
        state = FallbackState()
        with self.assertRaises(FrozenInstanceError):
            state.failure_count = 3
        for invalid in (-1, float("inf"), float("nan"), "now"):
            with self.subTest(now=invalid), self.assertRaises(ValueError):
                select_plan(cloud_decision(), state, now=invalid, api_key_present=True)
        with self.assertRaises(TypeError):
            record_failure(select_plan(cloud_decision(), state,
                                       now=0, api_key_present=True),
                           "rate_limited", now=1)

    def test_success_resets_without_retaining_history(self):
        plan = select_plan(cloud_decision(), FallbackState(),
                           now=0, api_key_present=True)
        self.assertEqual(record_success(plan), FallbackState())
        with self.assertRaises(PermissionError):
            record_success(select_plan(cloud_decision(), FallbackState(),
                                       now=0, api_key_present=False))

    def test_no_network_or_secret_telemetry(self):
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("no HTTP")):
            for origin in Source:
                decision = decide(RoutingRequest(
                    "capri", FIXTURE, origin, True),
                    synthetic_preview=True)
                plan = select_plan(decision, FallbackState(), now=1,
                                   api_key_present=False)
                self.assertEqual(plan.destination, Destination.LOCAL_QWEN)
        lines = "\n".join(fallback_status_lines())
        self.assertNotIn(FIXTURE, lines)
        self.assertNotIn("gsk_", lines)
        self.assertIn("OFFLINE", lines)


if __name__ == "__main__":
    unittest.main()
