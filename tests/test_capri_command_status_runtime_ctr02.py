"""CTR-02D3A bounded read-only status adapter tests."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from satou.tools.capri_command_status_runtime_ctr02 import dispatch_status_command


class CapriCommandStatusRuntimeCtr02Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.settings = object()

    def tearDown(self):
        self.temp.cleanup()

    def call(self, text="Capri, cek status sistem", **kwargs):
        args = {
            "source": "text",
            "request_id": "status-ctr02d3-001",
            "settings_provider": lambda: self.settings,
            "root": self.root,
        }
        args.update(kwargs)
        return dispatch_status_command(text, **args)

    def test_non_capri_input_abstains_without_reading_settings(self):
        provider = unittest.mock.Mock(side_effect=AssertionError("must not read settings"))
        result = self.call("cek status sistem", settings_provider=provider)
        self.assertEqual(result.status, "abstained")
        self.assertEqual(result.reason, "not_an_explicit_capri_command")
        provider.assert_not_called()

    def test_other_capri_command_is_outside_d3a_allowlist(self):
        provider = unittest.mock.Mock(side_effect=AssertionError("must not read settings"))
        result = self.call("Capri, buka Notepad", settings_provider=provider)
        self.assertEqual(result.status, "abstained")
        self.assertEqual(result.reason, "command_outside_d3a_allowlist")
        provider.assert_not_called()

    def test_gesture_or_unknown_source_is_rejected(self):
        result = self.call(source="gesture")
        self.assertEqual(result.status, "abstained")
        self.assertEqual(result.reason, "invalid_command_envelope")

    def test_missing_legacy_consent_blocks_dispatch(self):
        from satou.tools import capri_local_tool_consent_h36c7b as consent
        with patch.object(consent, "live_preferences", return_value={
            consent.MODE: "auto", consent.TERMS: consent.VERSION,
        }), patch.object(consent, "mode", return_value="auto"), \
             patch.object(consent, "granted", return_value=False), \
             patch.object(consent, "command_granted", return_value=True), \
             patch.object(consent, "execute") as execute:
            result = self.call()
        self.assertEqual(result.status, "denied")
        self.assertEqual(result.reason, "permission_denied:legacy_consent_missing_or_mismatched")
        execute.assert_not_called()

    def test_missing_command_grant_blocks_dispatch(self):
        from satou.tools import capri_local_tool_consent_h36c7b as consent
        with patch.object(consent, "live_preferences", return_value={
            consent.MODE: "auto", consent.TERMS: consent.VERSION,
        }), patch.object(consent, "mode", return_value="auto"), \
             patch.object(consent, "granted", return_value=True), \
             patch.object(consent, "command_granted", return_value=False), \
             patch.object(consent, "execute") as execute:
            result = self.call()
        self.assertEqual(result.status, "denied")
        self.assertEqual(result.reason, "permission_denied:command_grant_missing_or_mismatched")
        execute.assert_not_called()

    def test_valid_status_request_uses_gate_and_local_executor(self):
        from satou.tools import capri_local_tool_consent_h36c7b as consent
        settings_reads = []
        def provider():
            settings_reads.append(True)
            return self.settings

        expected = {"ok": True, "status": "ready"}
        with patch.object(consent, "live_preferences", return_value={
            consent.MODE: "auto", consent.TERMS: consent.VERSION,
        }), patch.object(consent, "mode", return_value="auto"), \
             patch.object(consent, "granted", return_value=True), \
             patch.object(consent, "command_granted", return_value=True), \
             patch.object(consent, "execute", return_value=expected) as execute:
            result = self.call(settings_provider=provider)

        self.assertEqual(result.status, "dispatched")
        self.assertEqual(result.reason, "dispatch_returned_unverified")
        self.assertEqual(result.data, expected)
        self.assertGreaterEqual(len(settings_reads), 2)
        execute.assert_called_once_with(self.settings, "system_status", root=self.root)

    def test_settings_provider_failure_fails_closed(self):
        result = self.call(settings_provider=lambda: (_ for _ in ()).throw(OSError("synthetic")))
        self.assertEqual(result.status, "denied")
        self.assertEqual(result.reason, "permission_denied:consent_revoked_or_not_live")


if __name__ == "__main__":
    unittest.main()
