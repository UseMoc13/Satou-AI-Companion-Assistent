"""S16-A6 single local Qwen inference contract; all tests use fake transports."""
import unittest
from unittest.mock import Mock

from satou.core.dual_mode_readiness_s16 import SATOU_TARGET
from satou.core.local_qwen_inference_s16 import (
    run_local_inference, safe_inference_report, validate_response,
)

URL = "http://127.0.0.1:11434"


def model_tags(present=True):
    import json
    return json.dumps({"models": [
        {"name": SATOU_TARGET if present else "gemma3:4b"}
    ]}).encode()


class QwenInferenceTests(unittest.TestCase):
    def test_one_fixed_prompt_with_bounded_options(self):
        chat = Mock(return_value="SIAP.")
        result = run_local_inference(
            URL, fetch_tags=lambda url: model_tags(), chat=chat,
            clock=iter([10.0, 12.2]).__next__,
        )
        self.assertEqual(result.status, "ready")
        self.assertTrue(result.answer_received)
        self.assertEqual(result.seconds, 2.2)
        chat.assert_called_once()
        args, opts = chat.call_args
        self.assertEqual(args[0], SATOU_TARGET)
        self.assertEqual(args[1], [{"role": "user", "content": "Jawab hanya dengan kata SIAP."}])
        self.assertEqual(opts["num_ctx"], 2048)
        self.assertEqual(opts["max_tokens"], 32)

    def test_no_model_no_inference(self):
        chat = Mock(side_effect=AssertionError("chat called"))
        result = run_local_inference(URL, fetch_tags=lambda _: model_tags(False), chat=chat)
        self.assertEqual(result.status, "model_missing")
        chat.assert_not_called()

    def test_bad_remote_endpoints_fail_closed(self):
        chat = Mock(side_effect=AssertionError("chat called"))
        for url in ("https://api.groq.com", "http://localhost:11434",
                    "http://127.0.0.1:11435", "http://127.0.0.1:11434/path"):
            with self.subTest(url=url):
                result = run_local_inference(url, chat=chat,
                                              fetch_tags=lambda _: model_tags())
                self.assertEqual(result.status, "invalid_endpoint")
        chat.assert_not_called()

    def test_tags_error_prevents_chat(self):
        chat = Mock(side_effect=AssertionError("chat called"))
        result = run_local_inference(URL, fetch_tags=lambda _: b"invalid",
                                     chat=chat)
        self.assertEqual(result.status, "invalid_response")
        chat.assert_not_called()

    def test_timeout_sanitized(self):
        def fail(*args, **kwargs):
            raise TimeoutError("confidential local detail")
        result = run_local_inference(URL, fetch_tags=lambda _: model_tags(),
                                     chat=fail)
        self.assertEqual(result.status, "generation_failed")
        self.assertNotIn("confidential", " ".join(safe_inference_report(result)))

    def test_empty_response_fails(self):
        result = run_local_inference(URL, fetch_tags=lambda _: model_tags(),
                                     chat=lambda *a, **k: " ", clock=lambda: 1)
        self.assertEqual(result.status, "empty_response")
        self.assertFalse(result.answer_received)

    def test_output_never_prints_prompt_or_server_response(self):
        result = run_local_inference(URL, fetch_tags=lambda _: model_tags(),
                                     chat=lambda *a, **k: "private-but-local",
                                     clock=lambda: 1)
        output = "\n".join(safe_inference_report(result))
        self.assertNotIn("private-but-local", output)
        self.assertNotIn("Jawab hanya", output)
        self.assertNotIn(SATOU_TARGET, output)

    def test_reject_invalid_provider_text(self):
        self.assertFalse(validate_response(None))
        self.assertFalse(validate_response(""))
        self.assertFalse(validate_response("x" * 1001))
        self.assertFalse(validate_response("x\x00"))
        self.assertTrue(validate_response("SIAP."))

    def test_single_call_and_no_remote_fallback(self):
        call_count = [0]
        def bad_chat(*args, **kwargs):
            call_count[0] += 1
            raise RuntimeError("provider down")
        result = run_local_inference(URL, fetch_tags=lambda _: model_tags(),
                                     chat=bad_chat)
        self.assertEqual(call_count[0], 1)
        self.assertEqual(result.status, "generation_failed")

    def test_health_failure_returned_without_secret(self):
        def broken(_):
            raise ConnectionError("token=secret")
        chat = Mock()
        result = run_local_inference(URL, fetch_tags=broken, chat=chat)
        self.assertEqual(result.status, "unreachable")
        self.assertNotIn("secret", str(safe_inference_report(result)))
        chat.assert_not_called()


if __name__ == "__main__":
    unittest.main()
