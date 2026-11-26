"""S16 A4 injected mock-only runtime regression; no Ollama/Groq required."""
import unittest
from unittest.mock import Mock, patch

from satou.core.cloud_privacy_gateway_h39 import FIXTURE
from satou.core.provider_privacy_contract_s16 import RoutingRequest, Source
from satou.core.provider_runtime_adapter_s16 import (
    LOCAL_MODEL, simulate_turn, runtime_status_lines,
)
from satou.core.provider_fallback_policy_s16 import FallbackState, Failure
from satou.providers.groq_preview_h39 import GroqPreviewError


def synthetic():
    return RoutingRequest("capri", FIXTURE, Source.PUBLIC_SYNTHETIC, True)


class MockedRuntimeTests(unittest.TestCase):
    def test_satou_typed_uses_local_only_and_qwen_target(self):
        local = Mock(return_value="Jawaban lokal.")
        cloud = Mock(side_effect=AssertionError("cloud forbidden"))
        out = simulate_turn(
            RoutingRequest("satou", "Halo.", Source.TYPED_TERMINAL),
            local=local, cloud=cloud)
        self.assertEqual(out.answer, "Jawaban lokal.")
        self.assertEqual(local.call_args.args, ("Halo.", LOCAL_MODEL))
        self.assertTrue(out.provider.startswith("qwen-local-"))
        cloud.assert_not_called()

    def test_capri_microphone_and_desktop_never_hit_cloud_even_with_key(self):
        for source in (Source.MICROPHONE, Source.TYPED_DESKTOP,
                       Source.MEMORY, Source.FILE, Source.SCREEN,
                       Source.TOOL_OUTPUT, Source.MODEL_OUTPUT):
            with self.subTest(source=source):
                local = Mock(return_value="lokal")
                cloud = Mock(side_effect=AssertionError("no private cloud"))
                result = simulate_turn(
                    RoutingRequest("capri", "data saya", source, True),
                    local=local, cloud=cloud,
                    synthetic_preview=True, api_key_present=True)
                self.assertEqual(result.answer, "lokal")
                cloud.assert_not_called()

    def test_no_key_always_local_without_calling_cloud(self):
        local = Mock(return_value="fallback tanpa key")
        cloud = Mock(side_effect=AssertionError("must not call"))
        out = simulate_turn(synthetic(), local=local, cloud=cloud,
                            synthetic_preview=True, api_key_present=False)
        self.assertIn("no_api_key", out.provider)
        self.assertEqual(out.answer, "fallback tanpa key")
        cloud.assert_not_called()

    def test_mock_cloud_exact_fixture_only_with_explicit_opt_in(self):
        local = Mock(side_effect=AssertionError("cloud mock should succeed"))
        received = []
        def cloud(messages):
            received.extend(messages)
            return "Langit tampak biru."
        out = simulate_turn(synthetic(), local=local, cloud=cloud,
                            synthetic_preview=True, api_key_present=True)
        self.assertEqual(out.provider, "groq-synthetic-mock")
        self.assertEqual(received[-1], {"role": "user", "content": FIXTURE})
        self.assertEqual(len(received), 2)
        self.assertEqual(out.state, FallbackState())
        local.assert_not_called()

    def test_rate_limit_falls_back_once_and_cooldown_prevents_second_cloud_call(self):
        local = Mock(return_value="Qwen menjawab.")
        cloud = Mock(side_effect=GroqPreviewError("rate_limited", http_status=429))
        out = simulate_turn(synthetic(), local=local, cloud=cloud,
                            synthetic_preview=True, api_key_present=True, now=10)
        self.assertEqual(out.provider, "qwen-local-rate_limited")
        self.assertEqual(out.failure, Failure.RATE_LIMITED.value)
        self.assertEqual(local.call_count, 1)
        self.assertEqual(cloud.call_count, 1)
        follow = simulate_turn(synthetic(), local=local, cloud=cloud,
                               state=out.state, synthetic_preview=True,
                               api_key_present=True, now=11)
        self.assertIn("cooldown", follow.provider)
        self.assertEqual(cloud.call_count, 1)

    def test_timeout_and_invalid_response_trigger_local(self):
        for error in (TimeoutError("not connected"), "",
                      GroqPreviewError("service_unavailable", http_status=503)):
            with self.subTest(error=str(error)):
                cloud = Mock(side_effect=error if isinstance(error, Exception) else None,
                             return_value=error if isinstance(error, str) else None)
                out = simulate_turn(
                    synthetic(), local=lambda text, model: "Qwen lokal",
                    cloud=cloud, synthetic_preview=True,
                    api_key_present=True, now=20)
                self.assertEqual(out.answer, "Qwen lokal")
                self.assertTrue(out.provider.startswith("qwen-local-"))
                self.assertIsNone(out.state.last_failure) is False

    def test_no_automatic_cloud_request_or_file_access(self):
        with patch("urllib.request.urlopen", side_effect=AssertionError("HTTP forbidden")):
            local = Mock(return_value="lokal")
            result = simulate_turn(
                RoutingRequest("capri", "Halo.", Source.TYPED_DESKTOP),
                local=local, cloud=Mock(side_effect=AssertionError("cloud")),
                api_key_present=True)
        self.assertEqual(result.answer, "lokal")
        lines = "\n".join(runtime_status_lines())
        self.assertIn("BELUM DIHUBUNGKAN", lines)
        self.assertNotIn(FIXTURE, lines)

    def test_invalid_local_response_does_not_bypass_local_safety(self):
        with self.assertRaises(ValueError):
            simulate_turn(
                RoutingRequest("satou", "Halo", Source.TYPED_DESKTOP),
                local=lambda text, model: "", cloud=lambda _: "cloud")
        with self.assertRaises(TypeError):
            simulate_turn(synthetic(), local=None, cloud=lambda _: "anything")

    def test_default_cloud_opt_in_remains_off(self):
        cloud = Mock(side_effect=AssertionError("cloud must be off"))
        result = simulate_turn(
            synthetic(), local=lambda text, model: "lokal",
            cloud=cloud, api_key_present=True)
        self.assertEqual(result.answer, "lokal")
        cloud.assert_not_called()


if __name__ == "__main__":
    unittest.main()
