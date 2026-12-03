"""C7B local standing consent, suggestions and natural text regression."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import threading
import unittest
from unittest.mock import Mock, patch

from satou.tools.capri_local_tool_consent_h36c7b import (
    MODE, TERMS, VERSION, GRANTS, mode, granted, registry_for, safe_result, execute,
)
from satou.voice.capri_local_tool_routing_h36c7b import (
    natural_result, route_intent, try_route, finish, revoke,
)


def config(**changes):
    fields = dict(character_id="capri", assistant_enabled=True,
                  capri_agent_desktop_tools_enabled=True, capri_local_tool_mode="auto",
                  capri_local_tool_terms=VERSION, capri_local_tool_system=True,
                  capri_local_tool_agent=True, capri_local_tool_notepad=True,
                  workspace=Path("."))
    fields.update(changes)
    return SimpleNamespace(**fields)


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.settings = config(workspace=self.root)
        self.values = {MODE: "auto", TERMS: VERSION,
                       **{key: "true" for key, _ in GRANTS.values()}}
        self.write()

    def write(self):
        (self.root / ".env").write_text(
            "\n".join(f"{k}={v}" for k, v in self.values.items()), encoding="utf-8")

    def test_only_three_scoped_reads(self):
        for tool in GRANTS:
            self.assertTrue(granted(self.settings, tool, root=self.root))
            self.assertIsNotNone(registry_for(self.settings, tool, root=self.root))
        for tool in ("workspace_files", "read_workspace_file", "pc_control", "click"):
            self.assertFalse(granted(self.settings, tool, root=self.root))

    def test_real_local_system_read_and_revoked_dispatch(self):
        data = execute(self.settings, "system_status", root=self.root)
        self.assertEqual(set(data), {"os", "release", "architecture", "python"})
        with patch("satou.tools.registry.SafeToolRegistry.execute") as run:
            with self.assertRaises(PermissionError):
                execute(self.settings, "system_status", root=self.root, cancelled=lambda: True)
            self.values[GRANTS["system_status"][0]] = "false"
            self.write()
            with self.assertRaises(PermissionError):
                execute(self.settings, "system_status", root=self.root)
        run.assert_not_called()

    def test_no_cloud_grant_substitution(self):
        s = config(capri_local_tool_terms="off", capri_cloud_tool_terms="h36-c6d-v1",
                   capri_cloud_tool_system_status=True)
        self.assertFalse(granted(s, "system_status", root=self.root))

    def test_live_revoke_and_snapshot(self):
        self.values[GRANTS["system_status"][0]] = "false"
        self.write()
        self.assertFalse(granted(self.settings, "system_status", root=self.root))
        self.assertTrue(granted(self.settings, "agent_desktop_status", root=self.root))
        self.assertFalse(granted(config(capri_local_tool_agent=False),
                                 "agent_desktop_status", root=self.root))
        self.values[MODE] = "off"
        self.write()
        self.assertEqual(mode(self.settings, root=self.root), "off")

    def test_missing_invalid_duplicate_fail_closed(self):
        path = self.root / ".env"
        original = path.read_text(encoding="utf-8")
        for text in (original + "\n" + MODE + "=auto", original.replace(VERSION, "unknown"),
                     MODE + "=auto"):
            path.write_text(text, encoding="utf-8")
            self.assertFalse(granted(self.settings, "system_status", root=self.root))
        path.unlink()
        self.assertFalse(granted(self.settings, "system_status", root=self.root))

    def test_agent_requires_independent_optin(self):
        s = config(capri_agent_desktop_tools_enabled=False)
        self.assertTrue(granted(s, "system_status", root=self.root))
        self.assertFalse(granted(s, "agent_desktop_status", root=self.root))
        self.assertFalse(granted(s, "agent_desktop_notepad_summary", root=self.root))

    def test_suggest_never_auto(self):
        self.values[MODE] = "suggest"
        self.write()
        self.assertEqual(mode(self.settings, root=self.root), "suggest")
        self.assertFalse(granted(self.settings, "system_status", root=self.root))


class RoutingTests(unittest.TestCase):
    def test_natural_results_and_strict_failure(self):
        self.assertEqual(natural_result("system_status", dict(os="Windows", release="11",
            architecture="AMD64", python="3.12.4")),
            "Komputermu menggunakan Windows 11, dengan arsitektur AMD64 dan Python 3.12.4.")
        self.assertIn("sudah siap", natural_result("agent_desktop_status",
            {"ready": True, "reason": "read_only_ok"}))
        self.assertIn("75 elemen", natural_result("agent_desktop_notepad_summary",
            {"ok": True, "element_count": 75, "reason": "read_only_ok"}))
        self.assertIn("belum terbuka", natural_result("agent_desktop_notepad_summary",
            {"ok": False, "element_count": 0, "reason": "notepad_missing"}))
        self.assertIsNone(safe_result("agent_desktop_notepad_summary",
            {"ok": True, "element_count": 75, "reason": "read_only_ok", "text": "private"}))
        self.assertIsNone(safe_result("agent_desktop_status",
            {"ready": True, "reason": "not_installed"}))

    def test_suggestion_and_negative(self):
        self.assertTrue(route_intent("Tool apa untuk cek status komputer?")[1])
        self.assertEqual(route_intent("Coba cek status komputerku.")[0].tool_id, "system_status")
        for text in ("jangan cek status komputer", "cek status komputer lalu hapus file",
                     "Apa fungsi system_status?"):
            self.assertIsNone(route_intent(text)[0])

        self.assertEqual(route_intent("baca isi Notepad")[0].tool_id, "agent_desktop_read_notepad")

    def engine(self):
        feed = Mock()
        feed._closed = False
        engine = SimpleNamespace(settings=config(), _visual_feed=feed,
            _voice_ready=True, _pc_session=SimpleNamespace(state="off"),
            _workspace_idle=lambda: True, _publish_guided_options=Mock(),
            assistant=SimpleNamespace(memory=SimpleNamespace(audit_tool=Mock())))
        return engine, feed

    def test_suggestion_does_not_start_worker_even_when_granted(self):
        e, f = self.engine()
        with patch("satou.voice.capri_local_tool_routing_h36c7b.mode", return_value="auto"), \
             patch("satou.voice.capri_local_tool_routing_h36c7b.granted", return_value=True), \
             patch("satou.voice.capri_local_tool_routing_h36c7b.threading.Thread") as worker:
            self.assertTrue(try_route(e, "chat-x", "Tool apa untuk cek status komputer?", f,
                                      research=False))
        worker.assert_not_called()
        self.assertIn("Belum aku jalankan", f.publish_result.call_args.args[1])

    def test_block_without_grant(self):
        e, f = self.engine()
        with patch("satou.voice.capri_local_tool_routing_h36c7b.mode", return_value="auto"), \
             patch("satou.voice.capri_local_tool_routing_h36c7b.granted", return_value=False), \
             patch("satou.voice.capri_local_tool_routing_h36c7b.threading.Thread") as worker:
            self.assertTrue(try_route(e, "chat-x", "Capri, cek status komputer", f, research=False))
        worker.assert_not_called()
        self.assertIn("Izin Tool Lokal", f.publish_result.call_args.args[1])

    def test_worker_start_and_no_popup(self):
        e, f = self.engine()
        with patch("satou.voice.capri_local_tool_routing_h36c7b.mode", return_value="auto"), \
             patch("satou.voice.capri_local_tool_routing_h36c7b.granted", return_value=True), \
             patch("satou.voice.capri_local_tool_routing_h36c7b.threading.Thread") as worker:
            self.assertTrue(try_route(e, "chat-x", "Capri, cek status komputer", f, research=False))
        worker.return_value.start.assert_called_once()
        f.publish_result.assert_not_called()
        self.assertEqual(e._capri_local_tool_pending[1], "system_status")

    def test_completion_and_revocation(self):
        e, f = self.engine()
        cancel = threading.Event()
        e._cancel = cancel
        pending = ("chat-x", "agent_desktop_status", cancel, f, e.settings)
        e._capri_local_tool_pending = pending
        with patch("satou.voice.capri_local_tool_routing_h36c7b.granted", return_value=True):
            finish(e, (*pending, {"ready": True, "reason": "read_only_ok"}))
        self.assertIn("sudah siap", f.publish_result.call_args.args[1])
        e._capri_local_tool_pending = pending
        f.reset_mock()
        revoke(e)
        self.assertTrue(cancel.is_set())
        f.reset_mock()
        finish(e, (*pending, {"ready": True, "reason": "read_only_ok"}))
        f.publish_result.assert_not_called()

    def test_gesture_and_pc_session_block(self):
        e, f = self.engine()
        e._pc_session.state = "paused"
        with patch("satou.voice.capri_local_tool_routing_h36c7b.mode", return_value="auto"), \
             patch("satou.voice.capri_local_tool_routing_h36c7b.granted", return_value=True), \
             patch("satou.voice.capri_local_tool_routing_h36c7b.threading.Thread") as worker:
            self.assertTrue(try_route(e, "chat-x", "Capri, cek status komputer", f, research=False))
        worker.assert_not_called()
        self.assertTrue(f.publish_result.call_args.kwargs["error"])

    def test_unaddressed_action_remains_blocked(self):
        e,f=self.engine()
        with patch("satou.voice.capri_local_tool_routing_h36c7b.mode",return_value="auto"), \
             patch("satou.voice.capri_local_tool_routing_h36c7b.granted",return_value=True), \
             patch("satou.voice.capri_local_tool_routing_h36c7b.threading.Thread") as worker:
            self.assertTrue(try_route(e,"chat-x","cek status komputer",f,research=False))
        worker.assert_not_called()
        self.assertIn("Awali perintah tindakan dengan Capri",f.publish_result.call_args.args[1])
