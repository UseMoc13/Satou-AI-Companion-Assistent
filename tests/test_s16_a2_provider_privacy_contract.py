"""S16-A2 offline synthetic-only provenance contract and no-network regression."""
import unittest
from dataclasses import FrozenInstanceError
from unittest.mock import patch

from satou.core.cloud_privacy_gateway_h39 import FIXTURE
from satou.core.provider_privacy_contract_s16 import (
    Source, Destination, RoutingRequest, RoutingDecision, decide,
    synthetic_preview_messages, status_lines,
)


class ProviderPrivacyS16Tests(unittest.TestCase):
    def test_satou_remains_local_even_for_synthetic_optin(self):
        request = RoutingRequest("satou", FIXTURE, Source.PUBLIC_SYNTHETIC, True)
        self.assertEqual(decide(request, synthetic_preview=True).destination,
                         Destination.LOCAL_QWEN)

    def test_capri_private_origins_are_local_even_with_consent(self):
        for origin in (
            Source.TYPED_TERMINAL, Source.TYPED_DESKTOP, Source.MICROPHONE,
            Source.MODEL_OUTPUT, Source.TOOL_OUTPUT, Source.SCREEN,
            Source.CAMERA, Source.FILE, Source.MEMORY,
        ):
            with self.subTest(source=origin):
                request = RoutingRequest("capri", FIXTURE, origin, True)
                decision = decide(request, synthetic_preview=True)
                self.assertEqual(decision.destination, Destination.LOCAL_QWEN)
                self.assertIsNone(decision.cloud_payload)

    def test_capri_synthetic_requires_both_optins(self):
        request = RoutingRequest("capri", FIXTURE, Source.PUBLIC_SYNTHETIC, True)
        self.assertEqual(decide(request).destination, Destination.LOCAL_QWEN)
        denied = RoutingRequest("capri", FIXTURE, Source.PUBLIC_SYNTHETIC, False)
        self.assertEqual(decide(denied, synthetic_preview=True).destination,
                         Destination.LOCAL_QWEN)
        allowed = decide(request, synthetic_preview=True)
        self.assertEqual(allowed.destination, Destination.CLOUD_GROQ)
        self.assertEqual(allowed.cloud_payload, FIXTURE)

    def test_arbitrary_or_personal_synthetic_text_denied(self):
        for text in ("Halo Capri", "password=secret",
                     "Saya sedang bermain game", "Kirim file saya"):
            request = RoutingRequest("capri", text, Source.PUBLIC_SYNTHETIC, True)
            self.assertEqual(decide(request, synthetic_preview=True).destination,
                             Destination.LOCAL_QWEN)

    def test_cloud_payload_contains_only_fixed_fixture_and_public_role(self):
        request = RoutingRequest("capri", FIXTURE, Source.PUBLIC_SYNTHETIC, True)
        messages = synthetic_preview_messages(decide(request, synthetic_preview=True))
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[1], {"role": "user", "content": FIXTURE})
        self.assertNotIn("history", str(messages))
        with self.assertRaises(PermissionError):
            synthetic_preview_messages(decide(RoutingRequest(
                "capri", "Hello", Source.MICROPHONE)))

    def test_decisions_immutable_and_provenance_not_free_string(self):
        from dataclasses import FrozenInstanceError
        decision = decide(RoutingRequest("capri", FIXTURE,
                                        Source.PUBLIC_SYNTHETIC, True),
                          synthetic_preview=True)
        with self.assertRaises(FrozenInstanceError):
            decision.destination = Destination.LOCAL_QWEN
        with self.assertRaises(TypeError):
            RoutingRequest("capri", FIXTURE, "public_synthetic", True)
        with self.assertRaises(TypeError):
            RoutingRequest("capri", FIXTURE, Source.PUBLIC_SYNTHETIC, 1)

    def test_status_has_no_content_and_cannot_trigger_network(self):
        with patch("satou.providers.groq_preview_h39.GroqPreview",
                   create=True, side_effect=AssertionError("network forbidden")):
            output = "\n".join(status_lines())
            for source in Source:
                request = RoutingRequest("capri", FIXTURE, source, True)
                decide(request, synthetic_preview=True)
        self.assertNotIn(FIXTURE, output)
        self.assertIn("belum dihubungkan", output)
        self.assertNotIn("gsk_", output)


if __name__ == "__main__":
    unittest.main()
