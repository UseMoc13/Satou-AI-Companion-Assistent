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


    def test_live_preferences_accepts_only_catalogued_versioned_command_grants(self):
        import tempfile
        from pathlib import Path
        from satou.tools.capri_local_tool_consent_h36c7b import (
            ADAPTIVE_KEY, GRANT_KEY, GRANT_VERSION, GRANTS, MODE, TERMS,
            VERSION, live_preferences,
        )
        from satou.tools.agent_desktop_suite_catalog_h36 import (
            GROUPS, PREFIX, group_version,
        )
        from satou.tools.ciae_working_context import KEY as CONTEXT_KEY, VERSION as CONTEXT_VERSION
        from satou.tools.ciae_browser_receipt_h41 import KEYS as BROWSER_KEYS

        required = {
            MODE: "auto", TERMS: VERSION, ADAPTIVE_KEY: "off",
            "SATOU_CAPRI_INTENT_REVIEW": "off",
            CONTEXT_KEY: "off", GRANT_KEY: GRANT_VERSION,
        }
        required.update({key: "false" for key, _ in GRANTS.values()})
        required.update({key: "off" for key, _ in BROWSER_KEYS.values()})
        required.update({f"SATOU_CAPRI_APP_SLOT_{i}": "off" for i in range(1, 9)})
        required.update({PREFIX + suffix: "off" for suffix, _ in GROUPS.values()})
        policy_key = self.policy.command_grant_key
        required[policy_key] = POLICY_VERSION

        with tempfile.TemporaryDirectory() as folder:
            env = Path(folder) / ".env"
            env.write_text(
                "".join(f"{key}={value}\\n" for key, value in required.items()),
                encoding="utf-8",
            )
            parsed = live_preferences(Path(folder))
            self.assertIsNotNone(parsed)
            self.assertEqual(parsed.get(policy_key), POLICY_VERSION)

            required[policy_key] = "true"
            env.write_text(
                "".join(f"{key}={value}\\n" for key, value in required.items()),
                encoding="utf-8",
            )
            self.assertIsNone(live_preferences(Path(folder)))

    def test_csharp_catalog_matches_python_policy_catalog(self):
        import re
        from pathlib import Path

        source = Path("apps/satou-desktop/CapriCommandGrantCatalog.cs").read_text(
            encoding="utf-8",
        )
        block = re.search(r"ToolIds =\\s*\\{(.*?)\\};", source, re.S)
        self.assertIsNotNone(block)
        ui_ids = re.findall(r'"([a-z0-9_]+)"', block.group(1))
        self.assertEqual(len(ui_ids), len(set(ui_ids)))
        self.assertEqual(set(ui_ids), set(CATALOG))

        for field, expected in (("OneShot", "one_shot"), ("Plan", "plan")):
            match = re.search(
                rf"{field} = new\\(StringComparer.Ordinal\\)\\s*\\{{(.*?)\\}};",
                source, re.S,
            )
            self.assertIsNotNone(match)
            declared = set(re.findall(r'"([a-z0-9_]+)"', match.group(1)))
            actual = {tool for tool, policy in CATALOG.items()
                      if policy.approval_mode == expected}
            self.assertEqual(declared, actual)


if __name__ == "__main__":
    unittest.main()
