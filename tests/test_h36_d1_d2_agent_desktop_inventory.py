"""D1/D2: installed command audit, count-only adapter and independent grants."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from satou.control.agent_desktop_capabilities_h36d1 import audit_cli, COMMANDS
from satou.tools.agent_desktop_inventory_h36d2 import (
    TOOL_ID, GRANT_KEY, GRANT_VERSION, count_inventory, validated_result,
)
from satou.tools.capri_local_tool_consent_h36c7b import (
    MODE, TERMS, VERSION, GRANTS, granted, registry_for,
)
from satou.tools.registry import describe_registered_contracts
from satou.voice.capri_local_tool_routing_h36c7b import natural_result, route_intent


def reply(command, data):
    return SimpleNamespace(returncode=0, stdout=json.dumps(
        {"ok": True, "command": command, "data": data}))


class AuditTests(unittest.TestCase):
    def test_only_version_and_help(self):
        runner = Mock(side_effect=[
            reply("version", {"version": "1.3.1", "target": "PRIVATE"}),
            SimpleNamespace(returncode=0, stdout="Commands:\n  status  health\n  version  version\n  list-apps  apps\n  unknown  private\nOptions:\n  click  not a command"),
        ])
        result = audit_cli(locate=lambda _: "fake-cli", runner=runner)
        self.assertTrue(result.ok)
        self.assertEqual(result.version, "1.3.1")
        self.assertEqual(set(result.advertised), {"status", "version", "list-apps"})
        self.assertEqual([c.args[0] for c in runner.call_args_list],
                         [["fake-cli", "version"], ["fake-cli", "--help"]])
        self.assertEqual(len(COMMANDS), len(set(COMMANDS)))
        self.assertNotIn("PRIVATE", repr(result))

    def test_unrecognized_help_fails_closed(self):
        runner = Mock(side_effect=[reply("version", {"version": "1.3.1"}),
            SimpleNamespace(returncode=0, stdout="unknown help")])
        self.assertFalse(audit_cli(locate=lambda _: "fake-cli", runner=runner).ok)


class InventoryTests(unittest.TestCase):
    def test_only_counts_and_fixed_commands(self):
        runner = Mock(side_effect=[reply("list-apps", [{"name": "SECRET"}]),
                                   reply("list-windows", [{"title": "PRIVATE"}, {"pid": 123}])])
        result = count_inventory(locate=lambda _: "fake-cli", runner=runner)
        self.assertEqual(result, {"ok": True, "app_count": 1, "window_count": 2,
                                  "reason": "read_only_ok"})
        self.assertEqual([c.args[0] for c in runner.call_args_list],
                         [["fake-cli", "list-apps"], ["fake-cli", "list-windows"]])
        for call in runner.call_args_list:
            self.assertFalse(call.kwargs["shell"])
        self.assertNotIn("SECRET", repr(result))

    def test_bad_envelope_or_partial_failure(self):
        for replies in ([reply("snapshot", [])],
                        [reply("list-apps", [{}]), reply("list-windows", {"title": "SECRET"})],
                        [reply("list-apps", [1])]):
            result = count_inventory(locate=lambda _: "fake-cli", runner=Mock(side_effect=replies))
            self.assertFalse(result["ok"])
            self.assertEqual(result["app_count"], 0)
            self.assertEqual(result["window_count"], 0)

    def test_closed_result_and_natural_output(self):
        data = {"ok": True, "app_count": 3, "window_count": 4, "reason": "read_only_ok"}
        self.assertIn("3 aplikasi GUI dan 4 jendela", natural_result(TOOL_ID, data))
        self.assertIsNone(validated_result({**data, "titles": ["private"]}))
        self.assertIsNone(validated_result({**data, "app_count": True}))
        self.assertIsNone(validated_result({**data, "window_count": 501}))

    def test_explicit_registry_optin(self):
        self.assertNotIn(TOOL_ID, {c.tool_id for c in describe_registered_contracts(
            enable_agent_desktop=True)})
        self.assertIn(TOOL_ID, {c.tool_id for c in describe_registered_contracts(
            enable_agent_desktop=True, enable_inventory=True)})
        self.assertNotIn(TOOL_ID, {c.tool_id for c in describe_registered_contracts(
            enable_inventory=True)})

    def test_independent_grant_no_legacy_migration(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            settings = SimpleNamespace(character_id="capri", assistant_enabled=True,
                capri_agent_desktop_tools_enabled=True, capri_local_tool_mode="auto",
                capri_local_tool_terms=VERSION, capri_local_tool_system=True,
                capri_local_tool_inventory=GRANT_VERSION, workspace=root)
            base = {MODE: "auto", TERMS: VERSION,
                    **{key: "true" for key, _ in GRANTS.values()}}
            path = root / ".env"
            def save(extra=""):
                path.write_text("\n".join(f"{k}={v}" for k, v in base.items()) +
                                "\n" + extra, encoding="utf-8")
            save()
            self.assertTrue(granted(settings, "system_status", root=root))
            self.assertFalse(granted(settings, TOOL_ID, root=root))
            save(GRANT_KEY + "=" + GRANT_VERSION)
            self.assertTrue(granted(settings, TOOL_ID, root=root))
            self.assertIsNotNone(registry_for(settings, TOOL_ID, root=root))
            settings.capri_local_tool_inventory = "off"
            self.assertFalse(granted(settings, TOOL_ID, root=root))
            settings.capri_local_tool_inventory = GRANT_VERSION
            save(GRANT_KEY + "=off")
            self.assertFalse(granted(settings, TOOL_ID, root=root))
            self.assertTrue(granted(settings, "system_status", root=root))

    def test_intent_and_recommendation(self):
        intent, suggestion = route_intent("Capri, hitung aplikasi dan jendela terbuka.")
        self.assertEqual(intent.tool_id, TOOL_ID)
        self.assertFalse(suggestion)
        intent, suggestion = route_intent("Tool apa yang cocok untuk menghitung aplikasi dan jendela?")
        self.assertEqual(intent.tool_id, TOOL_ID)
        self.assertTrue(suggestion)
        for text in ("Jangan hitung aplikasi dan jendela", "Hitung aplikasi dan jendela lalu klik",
                     "Baca judul jendela"):
            self.assertIsNone(route_intent(text)[0])

        self.assertEqual(route_intent("Aplikasi apa saja yang terbuka?")[0].tool_id, "agent_desktop_list_apps")
