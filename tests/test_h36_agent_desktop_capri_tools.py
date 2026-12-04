"""H36 offline QA: GUI opt-in Agent Desktop never grants PC input or leaks UI text."""
import json
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.tools.agent_desktop_readonly_h36 import capri_agent_desktop_enabled
from satou.tools.permission_gateway import ToolPermissionGateway
from satou.tools.registry import SafeToolRegistry, ToolValidationError


class CapriDesktopReadOnlyToolsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = self.enterContext(TemporaryDirectory())
        self.workspace = Path(self.tmp)

    def reg(self, enabled=False):
        return SafeToolRegistry(self.workspace, enable_agent_desktop=enabled)

    def test_capri_startup_palette_contains_tools_only_when_explicitly_enabled(self):
        import json
        from satou.desktop_bridge.voice_feed import _avatar_tool_catalog

        def names(**kwargs):
            payload = _avatar_tool_catalog(self.workspace, **kwargs)
            return [entry["tool_id"] for entry in json.loads(payload)] if payload else []

        base = dict(character_id="capri", assistant_enabled=True,
                    capri_agent_desktop_tools_enabled=True)
        opt_in = names(**base)
        self.assertEqual(opt_in[-2:], ["agent_desktop_status",
                                       "agent_desktop_notepad_summary"])
        for scenario in (
            {**base, "capri_agent_desktop_tools_enabled": False},
            {**base, "capri_agent_desktop_tools_enabled": "true"},
            {**base, "character_id": "satou"},
        ):
            self.assertEqual(names(**scenario),
                             ["system_status", "workspace_files",
                              "read_workspace_file"])
        self.assertEqual(names(**{**base, "assistant_enabled": False}), [])

    def test_real_memory_audit_accepts_new_desktop_tool_without_runtime_crash(self):
        from satou.memory.store import MemoryStore
        from satou.voice.engine import VoiceEngine
        memory = MemoryStore(self.workspace / "h36-audit.sqlite", character_id="capri")
        for name in ("agent_desktop_status", "agent_desktop_notepad_summary"):
            with self.subTest(name=name):
                settings = SimpleNamespace(
                    workspace=self.workspace, character_id="capri",
                    assistant_enabled=True, capri_agent_desktop_tools_enabled=True)
                assistant = Mock(settings=settings, memory=memory)
                feed = Mock()
                engine = VoiceEngine(assistant, visual_feed=feed)
                request_id = "chat-audit-" + name[-6:]
                engine._prepare_gui_tool(
                    (request_id, name, {}, feed, time.monotonic()))
                feed.publish_tool_preview.assert_called_once()
                token = engine._avatar_tool[1]
                with patch("satou.tools.agent_desktop_readonly_h36.sys.platform", "linux"):
                    engine._decide_gui_tool((request_id, token, True, feed))
                self.assertIsNone(engine._avatar_tool)
                decisions = [d for n, d, _ in memory.recent_tool_audit()
                             if n == name]
                self.assertEqual(decisions[:3], ["completed", "approved", "proposed"])

        with self.assertRaises(ValueError):
            memory.audit_tool("untrusted_model_command", "proposed")

    def test_missing_audit_allowlist_fails_closed_without_crash(self):
        from satou.voice.engine import VoiceEngine
        settings = SimpleNamespace(
            workspace=self.workspace, character_id="capri",
            assistant_enabled=True, capri_agent_desktop_tools_enabled=True)
        memory = Mock()
        memory.audit_tool.side_effect = ValueError("Tool tidak dikenal")
        assistant = Mock(settings=settings, memory=memory)
        feed = Mock()
        engine = VoiceEngine(assistant, visual_feed=feed)
        engine._prepare_gui_tool(
            ("chat-audit-block", "agent_desktop_status", {}, feed, time.monotonic()))
        self.assertIsNone(engine._avatar_tool)
        feed.publish_tool_preview.assert_not_called()
        feed.publish_result.assert_called_once()
        self.assertTrue(feed.publish_result.call_args.kwargs["error"])

    def test_optin_requires_capri_assistant_and_literal_true(self):
        for character, assistant, flag, expected in (
            ("capri", True, True, True),
            ("satou", True, True, False),
            ("capri", False, True, False),
            ("capri", True, False, False),
            ("capri", True, "true", False),
            ("capri", True, 1, False),
        ):
            with self.subTest(character=character, assistant=assistant, flag=flag):
                settings = SimpleNamespace(character_id=character,
                    assistant_enabled=assistant,
                    capri_agent_desktop_tools_enabled=flag)
                self.assertIs(capri_agent_desktop_enabled(settings), expected)

    def test_default_registry_unchanged_even_with_installed_cli(self):
        self.assertEqual([s.name for s in self.reg().list_tools()],
                         ["system_status", "workspace_files", "read_workspace_file"])
        for name in ("agent_desktop_status", "agent_desktop_notepad_summary"):
            with self.assertRaises(ToolValidationError):
                self.reg().execute(name, {})

    def test_optin_adds_only_two_local_read_closed_schema_tools(self):
        reg = self.reg(True)
        names = [spec.name for spec in reg.list_tools()]
        self.assertEqual(names[-2:], ["agent_desktop_status",
                                       "agent_desktop_notepad_summary"])
        for contract in reg.list_contracts()[-2:]:
            self.assertEqual(contract.permission_tier.value, "local_read")
            self.assertEqual(contract.side_effects, ())
            self.assertFalse(contract.parameter_schema["additionalProperties"])
        with self.assertRaises(ToolValidationError):
            reg.execute("agent_desktop_status", {"command": "click"})
        with self.assertRaises(TypeError):
            self.reg("true")

    def test_other_platform_never_spawns_tool(self):
        with patch("satou.tools.agent_desktop_readonly_h36.sys.platform", "linux"), \
             patch("satou.control.agent_desktop_probe_c16.probe_agent_desktop") as probe, \
             patch("satou.control.agent_desktop_observer_c16.observe_notepad") as observe:
            a = self.reg(True).execute("agent_desktop_status", {})
            b = self.reg(True).execute("agent_desktop_notepad_summary", {})
        probe.assert_not_called()
        observe.assert_not_called()
        self.assertFalse(a["ready"])
        self.assertFalse(b["ok"])

    def test_probe_returns_only_bounded_safe_codes(self):
        with patch("satou.tools.agent_desktop_readonly_h36.sys.platform", "win32"), \
             patch("satou.control.agent_desktop_probe_c16.probe_agent_desktop",
                   return_value=SimpleNamespace(ready=True, reason="read_only_ok")):
            self.assertEqual(self.reg(True).execute("agent_desktop_status", {}),
                             {"ready": True, "reason": "read_only_ok"})
        with patch("satou.tools.agent_desktop_readonly_h36.sys.platform", "win32"), \
             patch("satou.control.agent_desktop_probe_c16.probe_agent_desktop",
                   return_value=SimpleNamespace(ready=False, reason="PRIVATE_DOC_NAME")):
            response = self.reg(True).execute("agent_desktop_status", {})
        self.assertFalse(response["ready"])
        self.assertNotIn("PRIVATE", repr(response))

    def test_notepad_summary_requires_pc_lease_and_return_count_only(self):
        from satou.control.exclusive_modes_c16 import ControlMode
        from satou.control.agent_desktop_observer_c16 import ObservationSummary, ObservationKind
        calls = []
        def observe(kind, *, control, lease):
            self.assertIs(control.mode, ControlMode.PC)
            self.assertTrue(control.allows(lease))
            calls.append(kind)
            return ObservationSummary(kind, True,
                                      1 if kind is ObservationKind.WINDOWS else 75,
                                      "read_only_ok")
        with patch("satou.tools.agent_desktop_readonly_h36.sys.platform", "win32"), \
             patch("satou.control.desktop_input_lock_g7.run_with_input_lock",
                   side_effect=lambda fn: fn()), \
             patch("satou.control.agent_desktop_observer_c16.observe_notepad",
                   side_effect=observe):
            response = self.reg(True).execute("agent_desktop_notepad_summary", {})
        self.assertEqual(calls, [ObservationKind.WINDOWS, ObservationKind.SNAPSHOT])
        self.assertEqual(response, {"ok": True, "element_count": 75,
                                    "reason": "read_only_ok"})

    def test_notepad_absent_returns_clear_code_without_snapshot(self):
        from satou.control.agent_desktop_observer_c16 import (
            ObservationSummary, ObservationKind,
        )
        with patch("satou.tools.agent_desktop_readonly_h36.sys.platform", "win32"), \
             patch("satou.control.desktop_input_lock_g7.run_with_input_lock",
                   side_effect=lambda fn: fn()), \
             patch("satou.control.agent_desktop_observer_c16.observe_notepad",
                   return_value=ObservationSummary(ObservationKind.WINDOWS,
                                                    True, 0, "read_only_ok")) as observe:
            response = self.reg(True).execute("agent_desktop_notepad_summary", {})
        self.assertEqual(response, {"ok": False, "element_count": 0,
                                    "reason": "notepad_missing"})
        observe.assert_called_once()
        self.assertEqual(observe.call_args.args[0], ObservationKind.WINDOWS)

    def test_ambiguous_notepad_denies_without_snapshot_or_titles(self):
        from satou.control.agent_desktop_observer_c16 import (
            ObservationSummary, ObservationKind,
        )
        with patch("satou.tools.agent_desktop_readonly_h36.sys.platform", "win32"), \
             patch("satou.control.desktop_input_lock_g7.run_with_input_lock",
                   side_effect=lambda fn: fn()), \
             patch("satou.control.agent_desktop_observer_c16.observe_notepad",
                   return_value=ObservationSummary(ObservationKind.WINDOWS,
                                                    True, 2, "read_only_ok")) as observe:
            response = self.reg(True).execute("agent_desktop_notepad_summary", {})
        self.assertEqual(response, {"ok": False, "element_count": 0,
                                    "reason": "ambiguous_notepad"})
        observe.assert_called_once()

    def test_notepad_closes_between_preflight_and_snapshot(self):
        from satou.control.agent_desktop_observer_c16 import (
            ObservationSummary, ObservationKind,
        )
        kinds = []
        def read(kind, *, control, lease):
            kinds.append(kind)
            if kind is ObservationKind.WINDOWS:
                return ObservationSummary(kind, True, 1, "read_only_ok")
            return ObservationSummary(kind, False, 0, "command_failed")
        with patch("satou.tools.agent_desktop_readonly_h36.sys.platform", "win32"), \
             patch("satou.control.desktop_input_lock_g7.run_with_input_lock",
                   side_effect=lambda fn: fn()), \
             patch("satou.control.agent_desktop_observer_c16.observe_notepad",
                   side_effect=read):
            response = self.reg(True).execute("agent_desktop_notepad_summary", {})
        self.assertEqual(kinds, [ObservationKind.WINDOWS, ObservationKind.SNAPSHOT])
        self.assertEqual(response, {"ok": False, "element_count": 0,
                                    "reason": "command_failed"})

    def test_notepad_busy_fails_closed_before_observation(self):
        from satou.control.desktop_input_lock_g7 import InputLockDenied
        with patch("satou.tools.agent_desktop_readonly_h36.sys.platform", "win32"), \
             patch("satou.control.desktop_input_lock_g7.run_with_input_lock",
                   side_effect=InputLockDenied()), \
             patch("satou.control.agent_desktop_observer_c16.observe_notepad") as observe:
            response = self.reg(True).execute("agent_desktop_notepad_summary", {})
        observe.assert_not_called()
        self.assertEqual(response["reason"], "desktop_input_busy")
        self.assertFalse(response["ok"])

    def test_private_observation_codes_and_bad_counts_are_never_reflected(self):
        from satou.control.agent_desktop_observer_c16 import ObservationSummary, ObservationKind
        for status, number in (("Patient Jane Doe", 10), ("read_only_ok", 20001),
                               ("read_only_ok", True)):
            with self.subTest(status=status, number=number), \
                 patch("satou.tools.agent_desktop_readonly_h36.sys.platform", "win32"), \
                 patch("satou.control.desktop_input_lock_g7.run_with_input_lock",
                       side_effect=lambda fn: fn()), \
                 patch("satou.control.agent_desktop_observer_c16.observe_notepad",
                       side_effect=[
                           ObservationSummary(ObservationKind.WINDOWS,
                                              True, 1, "read_only_ok"),
                           ObservationSummary(ObservationKind.SNAPSHOT,
                                              True, number, status),
                       ]):
                out = self.reg(True).execute("agent_desktop_notepad_summary", {})
            self.assertEqual(out["element_count"], 0)
            self.assertFalse(out["ok"])
            self.assertNotIn("Patient", repr(out))

    def test_avatar_gateway_denies_without_approval_and_consumes_once(self):
        reg = self.reg(True)
        blocked = ToolPermissionGateway(reg, "agent_desktop_status", {},
                                        available=lambda: True)
        with self.assertRaises(ToolValidationError):
            blocked.execute(blocked.preview)
        # The existing ApprovalGate closes on an unapproved consume attempt.
        # A later approval must not revive that same preview.
        self.assertFalse(blocked.approve_avatar(blocked.preview, accepted=True))
        gate = ToolPermissionGateway(reg, "agent_desktop_status", {},
                                     available=lambda: True)
        with patch("satou.tools.agent_desktop_readonly_h36.sys.platform", "linux"):
            self.assertTrue(gate.approve_avatar(gate.preview, accepted=True))
            self.assertIn("reason", gate.execute(gate.preview))
        with self.assertRaises(ToolValidationError):
            gate.execute(gate.preview)


    def test_capri_gui_catalog_and_preview_wiring_is_optin_and_one_shot(self):
        from satou.voice.engine import VoiceEngine, VoicePhase
        settings = SimpleNamespace(
            workspace=self.workspace, character_id="capri",
            assistant_enabled=True, capri_agent_desktop_tools_enabled=True,
        )
        assistant = Mock(settings=settings)
        feed = Mock()
        engine = VoiceEngine(assistant, visual_feed=feed)
        self.assertEqual(engine.phase, VoicePhase.IDLE)
        engine._handle("gui_catalog", ("chat-read", "/tools --json", feed))
        catalog = json.loads(feed.publish_result.call_args.args[1])
        self.assertIn("agent_desktop_status", [entry["tool_id"] for entry in catalog])
        engine._prepare_gui_tool(
            ("chat-read", "agent_desktop_status", {}, feed, time.monotonic()))
        feed.publish_tool_preview.assert_called_once()
        token = engine._avatar_tool[1]
        with patch("satou.tools.agent_desktop_readonly_h36.sys.platform", "linux"):
            engine._decide_gui_tool(("chat-read", token, True, feed))
        outcome = json.loads(feed.publish_result.call_args.args[1])
        self.assertEqual(outcome["reason"], "unsupported_platform")
        self.assertIsNone(engine._avatar_tool)

        settings.capri_agent_desktop_tools_enabled = False
        feed.publish_tool_preview.reset_mock()
        engine._handle("gui_catalog", ("chat-next", "/tools --json", feed))
        catalog = json.loads(feed.publish_result.call_args.args[1])
        self.assertNotIn("agent_desktop_status", [entry["tool_id"] for entry in catalog])
        engine._prepare_gui_tool(
            ("chat-next", "agent_desktop_status", {}, feed, time.monotonic()))
        feed.publish_tool_preview.assert_not_called()


if __name__ == "__main__":
    unittest.main()
