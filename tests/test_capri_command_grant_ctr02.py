"""CTR-02D2 exact per-command standing grant checks."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.tools.capri_command_policy_ctr02 import CATALOG, POLICY_VERSION, policy_for
from satou.tools.capri_local_tool_consent_h36c7b import command_granted


class CapriCommandGrantCtr02Tests(unittest.TestCase):
    def setUp(self):
        self.settings = SimpleNamespace(
            capri_local_tool_terms="h36-c7b-v1",
        )
        self.policy = policy_for("system_status")
        self.live = {
            "SATOU_CAPRI_LOCAL_TOOL_MODE": "auto",
            "SATOU_CAPRI_LOCAL_TOOL_TERMS": "h36-c7b-v1",
            self.policy.command_grant_key: POLICY_VERSION,
        }

    def evaluate(self, *, mode="auto", live=None, terms="h36-c7b-v1"):
        self.settings.capri_local_tool_terms = terms
        with patch(
            "satou.tools.capri_local_tool_consent_h36c7b.mode",
            return_value=mode,
        ), patch(
            "satou.tools.capri_local_tool_consent_h36c7b.live_preferences",
            return_value=self.live if live is None else live,
        ):
            return command_granted(
                self.settings, "system_status", root="unused",
            )

    def test_exact_command_key_and_policy_version_are_required(self):
        self.assertTrue(self.evaluate())

    def test_missing_or_off_command_grant_is_denied(self):
        self.assertFalse(self.evaluate(live={
            "SATOU_CAPRI_LOCAL_TOOL_MODE": "auto",
            "SATOU_CAPRI_LOCAL_TOOL_TERMS": "h36-c7b-v1",
            self.policy.command_grant_key: "off",
        }))
        self.assertFalse(self.evaluate(live={
            "SATOU_CAPRI_LOCAL_TOOL_MODE": "auto",
            "SATOU_CAPRI_LOCAL_TOOL_TERMS": "h36-c7b-v1",
        }))

    def test_wrong_command_key_cannot_authorize_another_tool(self):
        other = policy_for("agent_desktop_status")
        self.assertNotEqual(other.command_grant_key, self.policy.command_grant_key)
        self.assertFalse(self.evaluate(live={
            "SATOU_CAPRI_LOCAL_TOOL_MODE": "auto",
            "SATOU_CAPRI_LOCAL_TOOL_TERMS": "h36-c7b-v1",
            other.command_grant_key: POLICY_VERSION,
        }))

    def test_mode_and_terms_must_remain_live(self):
        self.assertFalse(self.evaluate(mode="suggest"))
        self.assertFalse(self.evaluate(mode="off"))
        self.assertFalse(self.evaluate(terms="off"))
        self.assertFalse(self.evaluate(live={
            "SATOU_CAPRI_LOCAL_TOOL_MODE": "off",
            "SATOU_CAPRI_LOCAL_TOOL_TERMS": "h36-c7b-v1",
            self.policy.command_grant_key: POLICY_VERSION,
        }))

    def test_unknown_command_is_denied(self):
        self.assertFalse(command_granted(
            self.settings, "model_generated_shell", root="unused",
        ))

    def test_catalog_command_grant_keys_are_unique_and_versioned(self):
        keys = [item.command_grant_key for item in CATALOG.values()]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(all(item.command_grant_version == POLICY_VERSION
                            for item in CATALOG.values()))


if __name__ == "__main__":
    unittest.main()
