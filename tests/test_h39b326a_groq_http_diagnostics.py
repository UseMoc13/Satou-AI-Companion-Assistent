"""Offline tests for safe Groq HTTP differential diagnostics."""
import json
import unittest
from satou.core.cloud_privacy_gateway_h39 import FIXTURE, prepare_synthetic_messages
from satou.providers.groq_preview_h39 import call_synthetic_groq, GroqPreviewError
from scripts.diagnose_groq_http_h39 import main


class Response:
    status = 200
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, n):
        return b'{"choices":[{"message":{"content":"ok"}}],"usage":{"total_tokens":7}}'


class DiagnosticsTests(unittest.TestCase):
    def test_offline_default_never_calls_provider(self):
        self.assertEqual(main([], provider=lambda *a, **kw: 1/0, emit=lambda v: None), 0)

    def test_minimal_and_full_use_same_fixed_public_fixture(self):
        seen = {}
        def transport(req, timeout):
            body = json.loads(req.data)
            variant = "minimal" if len(body["messages"]) == 1 else "full"
            seen[variant] = body
            return Response()
        for variant in ("minimal", "full"):
            call_synthetic_groq(prepare_synthetic_messages(FIXTURE, consent=True),
                                live_opt_in=True, request_variant=variant,
                                key="example_key_123456", transport=transport)
        self.assertEqual(seen["minimal"]["messages"][0]["content"], FIXTURE)
        self.assertEqual(seen["minimal"]["messages"][0]["role"], "user")
        self.assertNotIn("reasoning_effort", seen["minimal"])
        self.assertNotIn("include_reasoning", seen["minimal"])
        self.assertEqual(seen["full"]["messages"][1]["content"], FIXTURE)
        self.assertEqual(seen["full"]["reasoning_effort"], "low")

    def test_unknown_variant_rejected_before_network(self):
        with self.assertRaises(ValueError):
            call_synthetic_groq(prepare_synthetic_messages(FIXTURE, consent=True),
                                live_opt_in=True, request_variant="external",
                                key="example_key_123456", transport=lambda *a, **kw: 1/0)

    def test_diagnostic_two_calls_no_private_text(self):
        calls = []
        def fake(messages, *, live_opt_in, request_variant):
            calls.append(request_variant)
            self.assertEqual(messages[-1]["content"], FIXTURE)
            if request_variant == "full":
                raise GroqPreviewError("model_or_account_forbidden", http_status=403)
            return {"usage": {"total_tokens": 7}}
        lines = []
        self.assertEqual(main(["--live-groq"], provider=fake, emit=lines.append), 0)
        self.assertEqual(calls, ["minimal", "full"])
        self.assertIn("Difference is in request payload", "\n".join(lines))


if __name__ == "__main__":
    unittest.main()
