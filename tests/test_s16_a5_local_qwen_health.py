"""S16-A5 Qwen localhost health: no credentials, generation, or real network."""
import json
import unittest
from unittest.mock import patch

from satou.core.dual_mode_readiness_s16 import SATOU_TARGET
from satou.core.local_qwen_health_s16 import (
    LocalHealth, validate_local_endpoint, inspect_tags,
    probe_local_qwen, local_health_lines,
)

URL = "http://127.0.0.1:11434"


def tags(*names):
    return json.dumps({"models": [{"name": n} for n in names]}).encode()


class LocalQwenHealthTests(unittest.TestCase):
    def test_installed_target_detected_without_model_launch(self):
        fetch = lambda url: tags("gemma3:4b", SATOU_TARGET)
        status = probe_local_qwen(URL, fetch=fetch)
        self.assertEqual(status.status, "ready")
        self.assertTrue(status.target_installed)
        self.assertEqual(status.available_models, 2)

    def test_absent_qwen_is_not_mistaken_for_ready(self):
        result = probe_local_qwen(URL, fetch=lambda u: tags("gemma3:4b"))
        self.assertEqual(result.status, "model_missing")
        self.assertFalse(result.target_installed)

    def test_no_url_to_external_or_credentials(self):
        denied = (
            "https://127.0.0.1:11434",
            "http://localhost:11434",
            "http://127.0.0.1:11435",
            "http://192.168.1.1:11434",
            "http://127.0.0.1:11434@evil.org",
            "http://127.0.0.1:11434/redirect",
            "http://127.0.0.1:11434?url=https://evil.org",
            "http://127.0.0.1:11434#fragment",
        )
        for url in denied:
            with self.subTest(url=url):
                self.assertEqual(probe_local_qwen(
                    url, fetch=lambda _: self.fail("external fetch")),
                    LocalHealth("invalid_endpoint"))

    def test_fetch_only_model_listing(self):
        called = []
        def fetch(url):
            called.append(url)
            return tags(SATOU_TARGET)
        probe_local_qwen(URL, fetch=fetch)
        self.assertEqual(called, [URL + "/api/tags"])

    def test_bad_json_and_oversize_fail_closed(self):
        for body in (b"oops", b"", b"[]" , b"x" * 65537):
            with self.subTest(size=len(body)):
                self.assertEqual(probe_local_qwen(
                    URL, fetch=lambda u: body).status,
                    "invalid_response")

    def test_invalid_model_metadata_fails_closed(self):
        for blob in ({"models": None}, {"models": [{}]},
                     {"models": [{"name": None}]},
                     {"models": [{"name": "X" * 181}]},
                     {"models": [{}] * 501}):
            with self.subTest(blob=str(blob)[:50]):
                self.assertEqual(inspect_tags(blob).status, "invalid_response")

    def test_local_network_error_is_safe_and_bounded(self):
        def fail(url):
            raise TimeoutError("sensitive network path")
        out = probe_local_qwen(URL, fetch=fail)
        self.assertEqual(out.status, "unreachable")
        report = "\n".join(local_health_lines(out))
        self.assertNotIn("sensitive", report)
        self.assertNotIn("gemma", report)

    def test_status_does_not_include_model_list_or_credential(self):
        out = inspect_tags({"models": [{"name": "private/model:do-not-print"}]})
        text = "\n".join(local_health_lines(out))
        self.assertIn("model_missing", text)
        self.assertNotIn("private", text)
        self.assertNotIn("gsk_", text)

    def test_import_and_pure_status_never_touch_transport(self):
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("network forbidden")):
            result = inspect_tags({"models": []})
            lines = local_health_lines(result)
        self.assertEqual(result.status, "model_missing")
        self.assertTrue(lines)

    def test_exact_target_only_not_prefix(self):
        result = inspect_tags({"models": [{"name": SATOU_TARGET + "-different"}]})
        self.assertFalse(result.target_installed)


if __name__ == "__main__":
    unittest.main()
