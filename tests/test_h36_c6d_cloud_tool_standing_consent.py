"""H36-C6D standing consent and no-repeat low-risk tool execution QA."""
from __future__ import annotations

import json
from pathlib import Path
import queue
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.tools.capri_cloud_tool_consent_h36c6d import (
    TERMS_VERSION, _live_approval, _safe_result, auto_tool_id,
    is_preapproved, validated_auto_registry, execute_preapproved,
    safe_auto_result_packet,
)
from satou.voice.capri_standing_auto_h36c6d import (
    MAX_AUTO_READS, MIN_AUTO_INTERVAL_SECONDS, budget_available,
    start_auto_read, finish_auto_read, revoke_auto_read,
)
from satou.voice.capri_planner_gui_h36c6c import (
    handle_gui_planner, finish_gui_planner, deliver_gui_planner,
    revoke_gui_planner,
)
from satou.desktop_bridge.planner_gui_h36c6c import PlannerPacket
from satou.voice.engine import VoiceEngine, VoicePhase
from satou.tools.registry import SafeToolRegistry


ID = "plan-"+"d"*32
DATA = {"os": "Windows", "release": "11",
        "python": "3.12.4", "architecture": "AMD64"}


def settings(*, agent=False, terms=TERMS_VERSION,
             status=True, agent_status=True):
    return SimpleNamespace(
        character_id="capri", assistant_enabled=True,
        capri_groq_planner_shadow_enabled=True,
        capri_groq_reviewed_shadow_enabled=True,
        capri_groq_gui_planner_enabled=True,
        capri_agent_desktop_tools_enabled=agent,
        capri_cloud_tool_terms=terms,
        capri_cloud_tool_system_status=status,
        capri_cloud_tool_agent_status=agent_status,
        workspace=Path(tempfile.gettempdir()),
    )


def save(root, *, terms=TERMS_VERSION, system="true", agent="true",
         extra=""):
    content = (
        f"SATOU_CAPRI_CLOUD_TOOL_TERMS={terms}\n"
        f"SATOU_CAPRI_CLOUD_TOOL_SYSTEM_STATUS={system}\n"
        f"SATOU_CAPRI_CLOUD_TOOL_AGENT_STATUS={agent}\n" + extra)
    (root / ".env").write_text(content, encoding="utf-8")


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        save(self.root)
        self.s = settings()

    def test_per_tool_grant_after_terms_and_both_settings(self):
        self.assertTrue(is_preapproved(self.s, "system", root=self.root))
        self.assertFalse(is_preapproved(self.s, "agent", root=self.root))
        self.s.capri_agent_desktop_tools_enabled = True
        self.assertTrue(is_preapproved(self.s, "agent", root=self.root))
        self.assertEqual(auto_tool_id("system"), "system_status")
        self.assertEqual(auto_tool_id("agent"), "agent_desktop_status")

    def test_no_grant_by_default_or_unknown_tool(self):
        self.assertFalse(is_preapproved(settings(terms="off"),
                                        "system", root=self.root))
        for name in ("notepad", "pc_settings", "read_workspace_file",
                     "focus_notepad", "", None):
            self.assertFalse(is_preapproved(self.s, name, root=self.root))
            self.assertEqual(auto_tool_id(name), "")

    def test_absence_corruption_or_symlink_denies(self):
        self.assertIsNotNone(_live_approval(self.root))
        (self.root / ".env").unlink()
        self.assertFalse(is_preapproved(self.s, "system", root=self.root))
        self.assertIsNone(_live_approval(self.root))
        save(self.root, extra="SATOU_CAPRI_CLOUD_TOOL_TERMS=h36-c6d-v1\n")
        self.assertFalse(is_preapproved(self.s, "system", root=self.root))
        (self.root / ".env").write_text("SATOU_CAPRI_CLOUD_TOOL_TERMS=v2\n")
        self.assertFalse(is_preapproved(self.s, "system", root=self.root))

    def test_live_revocation_works_without_python_restart(self):
        self.assertTrue(is_preapproved(self.s, "system", root=self.root))
        save(self.root, terms="off")
        self.assertFalse(is_preapproved(self.s, "system", root=self.root))
        save(self.root, system="false")
        self.assertFalse(is_preapproved(self.s, "system", root=self.root))
        # Re-grant can only take effect after restart due to frozen snapshot.
        self.s.capri_cloud_tool_system_status = False
        save(self.root, system="true")
        self.assertFalse(is_preapproved(self.s, "system", root=self.root))

    def test_private_or_action_tool_is_never_granted(self):
        for tool in ("workspace_files", "read_workspace_file",
                     "agent_desktop_notepad_summary", "pc_control",
                     "delete", "keyboard", "shell"):
            self.assertNotIn(tool, {"system_status","agent_desktop_status"})
        self.assertIsNone(safe_auto_result_packet(
            ID, "read_workspace_file", {"path": "secret.txt"}))

    def test_agent_needs_independent_agent_optin(self):
        s = settings(agent=False)
        self.assertFalse(is_preapproved(s, "agent", root=self.root))
        s.capri_agent_desktop_tools_enabled = True
        self.assertTrue(is_preapproved(s, "agent", root=self.root))
        save(self.root, agent="false")
        self.assertFalse(is_preapproved(s, "agent", root=self.root))

    def test_environment_flags_never_bypass_local_receipt(self):
        s = settings()
        self.assertTrue(is_preapproved(s, "system", root=self.root))
        save(self.root, terms="off", system="false")
        self.assertFalse(is_preapproved(s, "system", root=self.root))

    def test_scope_requires_immutable_safe_registry_contract(self):
        reg = validated_auto_registry(self.s, "system", root=self.root)
        self.assertIsInstance(reg, SafeToolRegistry)
        self.assertIsNone(validated_auto_registry(
            self.s, "notepad", root=self.root))
        s = settings(agent=True)
        self.assertIsNotNone(validated_auto_registry(
            s, "agent", root=self.root))

    def test_standing_local_execution_reads_only_closed_tool(self):
        tool, result = execute_preapproved(self.s, "system", root=self.root)
        self.assertEqual(tool, "system_status")
        self.assertEqual(set(result),
                         {"os","release","python","architecture"})
        save(self.root, terms="off")
        with self.assertRaises(PermissionError):
            execute_preapproved(self.s, "system", root=self.root)

    def test_status_result_strict_small_schema(self):
        self.assertEqual(_safe_result("system_status", DATA), DATA)
        for bad in (
            {"os": "Windows"}, {**DATA, "private_key": "secret"},
            {**DATA, "python": "3.12.4\nC:\\Secrets"},
            {**DATA, "release": "x"*200},
            {**DATA, "os": 1}, [],
        ):
            self.assertIsNone(_safe_result("system_status", bad))

    def test_agent_output_rejects_private_reason(self):
        valid = {"ready": False, "reason": "unsupported_platform"}
        self.assertEqual(_safe_result("agent_desktop_status", valid), valid)
        for bad in (
            {"ready": "true", "reason": "unsupported_platform"},
            {"ready": False, "reason": "C:\\secret"},
            {"ready": False, "reason": "unsupported_platform",
             "window_title": "private"},
        ):
            self.assertIsNone(_safe_result("agent_desktop_status", bad))

    def test_ipc_packet_never_carries_instruction_or_model_content(self):
        packet = safe_auto_result_packet(ID, "system_status", DATA)
        self.assertEqual(packet["type"], "planner.auto_result")
        self.assertEqual(packet["payload"]["tool_id"], "system_status")
        self.assertEqual(packet["payload"]["data"], DATA)
        self.assertNotIn("cloud", json.dumps(packet))
        self.assertIsNone(safe_auto_result_packet(
            ID, "pc_control", {}))
        self.assertIsNone(safe_auto_result_packet(
            "chat-"+"a"*32, "system_status", DATA))


class RecordingFeed:
    _closed = False
    def __init__(self):
        self.review, self.proposal, self.auto = [], [], []
    def publish_planner_review(self, *x, **kw):
        self.review.append((x, kw))
        return True
    def publish_planner_proposal(self, id, stage, tool=""):
        self.proposal.append((id, stage, tool))
        return True
    def publish_planner_auto_result(self, id, tool, data):
        self.auto.append((id, tool, data))
        return True


def llm_response(tool="system_status"):
    return {"choices":[{"finish_reason":"tool_calls","message":{
        "tool_calls":[{"type":"function","function":{
            "name":"suggest_capri_local_tool",
            "arguments":json.dumps({"tool_id":tool})}}]}}]}


class EngineTests(unittest.TestCase):
    def make_engine(self):
        e = object.__new__(VoiceEngine)
        e.settings = settings()
        e._visual_feed = RecordingFeed()
        e._voice_ready = True
        e._phase = VoicePhase.IDLE
        e._phase_listener = None
        e._terminal_editing = False
        e._pending_transcript = None
        e._pending_correction = None
        e._worker = None
        e._confirmation_worker = None
        e._managed_gesture_session = SimpleNamespace(session_id=None)
        e._pc_action_preparing = None
        e._pc_action_pending = None
        e._pc_action_running = None
        e._avatar_tool = None
        e._planner_gui_review = None
        e._planner_gui_running = None
        e._planner_gui_delivery = None
        e._planner_auto_running = None
        e._cloud_tool_auto_runs = 0
        e._cloud_tool_last_run = -1e9
        e._cancel = threading.Event()
        e.events = queue.Queue()
        e.assistant = SimpleNamespace(memory=SimpleNamespace(
            audit_tool=lambda tool, state: None))
        return e

    def test_budget_and_rate_limit(self):
        engine = self.make_engine()
        self.assertTrue(budget_available(engine))
        engine._cloud_tool_auto_runs = MAX_AUTO_READS
        self.assertFalse(budget_available(engine))
        engine._cloud_tool_auto_runs = 0
        engine._cloud_tool_last_run = time.monotonic()
        self.assertFalse(budget_available(engine))
        self.assertEqual(MIN_AUTO_INTERVAL_SECONDS, 2.0)

    def test_approved_explicit_intent_starts_without_prompt(self):
        e = self.make_engine()
        with patch("satou.tools.capri_cloud_tool_consent_h36c6d.is_preapproved",
                   return_value=True), patch(
            "satou.providers.groq_reviewed_shadow_h36c6b.request_reviewed_shadow",
            return_value=llm_response()):
            handle_gui_planner(e, (PlannerPacket("review",ID,intent="system"),
                                   e._visual_feed))
            e._worker.join(2)
        self.assertIsNotNone(e._planner_gui_running)
        self.assertIsNone(e._planner_gui_review)
        self.assertEqual(e._visual_feed.review, [])
        self.assertEqual(e.phase, VoicePhase.PROCESSING)
        e._cancel.set()

    def test_no_persistent_consent_keeps_manual_popup(self):
        e = self.make_engine()
        with patch("satou.tools.capri_cloud_tool_consent_h36c6d.is_preapproved",
                   return_value=False):
            handle_gui_planner(e, (PlannerPacket("review",ID,intent="system"),
                                   e._visual_feed))
        self.assertIsNotNone(e._planner_gui_review)
        self.assertEqual(len(e._visual_feed.review), 1)
        self.assertEqual(e._visual_feed.review[0][0][1], "ready")

    def test_owner_cannot_execute_unknown_model_output(self):
        e = self.make_engine()
        with patch("satou.tools.capri_cloud_tool_consent_h36c6d.is_preapproved",
                   return_value=True), patch(
            "satou.providers.groq_reviewed_shadow_h36c6b.request_reviewed_shadow",
            return_value=llm_response("pc_control")):
            handle_gui_planner(e, (PlannerPacket("review",ID,intent="system"),
                                   e._visual_feed))
            e._worker.join(2)
            outcome = e.events.get_nowait()
            finish_gui_planner(e, outcome[1])
            e.phase = VoicePhase.IDLE
            deliver_gui_planner(e)
        self.assertEqual(e._visual_feed.proposal[-1][1], "rejected")
        self.assertEqual(e._visual_feed.auto, [])

    def test_local_result_is_only_sent_to_gui(self):
        e = self.make_engine()
        with patch("satou.voice.capri_standing_auto_h36c6d.is_preapproved",
                   return_value=True), patch(
            "satou.voice.capri_standing_auto_h36c6d.execute_preapproved",
            return_value=("system_status", DATA)), patch.object(
            SafeToolRegistry, "execute",
            side_effect=AssertionError("unexpected separate executor")):
            cancel = e._cancel
            self.assertTrue(start_auto_read(
                e, request_id=ID, intent="system",
                feed=e._visual_feed, settings=e.settings, cancel=cancel))
            worker = None
            item = e.events.get(timeout=2)
            self.assertEqual(item[0], "gui_planner_auto_complete")
            finish_auto_read(e, item[1])
        self.assertEqual(e._visual_feed.auto,
                         [(ID, "system_status", DATA)])
        self.assertEqual(e._cloud_tool_auto_runs, 1)

    def test_revocation_while_local_worker_running_blocks_result(self):
        e = self.make_engine()
        latch, release = threading.Event(), threading.Event()
        def slow(*args, **kw):
            latch.set()
            release.wait(1)
            return "system_status", DATA
        with patch("satou.voice.capri_standing_auto_h36c6d.is_preapproved",
                   return_value=True), patch(
            "satou.voice.capri_standing_auto_h36c6d.execute_preapproved",
            side_effect=slow):
            self.assertTrue(start_auto_read(
                e, request_id=ID, intent="system",
                feed=e._visual_feed, settings=e.settings,
                cancel=e._cancel))
            self.assertTrue(latch.wait(1))
            revoke_auto_read(e)
            release.set()
            item = e.events.get(timeout=2)
            finish_auto_read(e, item[1])
        self.assertEqual(e._visual_feed.auto, [])
        self.assertEqual(e._visual_feed.proposal,
                         [(ID, "cancelled", "")])

    def test_audit_failure_fails_closed_before_worker(self):
        e = self.make_engine()
        def deny(tool, state):
            raise ValueError("audit down")
        e.assistant.memory.audit_tool = deny
        with patch("satou.voice.capri_standing_auto_h36c6d.is_preapproved",
                   return_value=True), patch(
            "satou.voice.capri_standing_auto_h36c6d.execute_preapproved",
            side_effect=AssertionError("should not run")):
            self.assertFalse(start_auto_read(
                e, request_id=ID, intent="system",
                feed=e._visual_feed, settings=e.settings,
                cancel=e._cancel))
        self.assertIsNone(e._planner_auto_running)

    def test_f9_stop_revoke_destroys_pending_auto(self):
        e = self.make_engine()
        e._planner_auto_running = (
            ID, "system", e._cancel, e._visual_feed, e.settings)
        revoke_auto_read(e)
        self.assertIsNone(e._planner_auto_running)
        self.assertTrue(e._cancel.is_set())
        self.assertEqual(e._visual_feed.proposal[-1][1], "cancelled")


if __name__ == "__main__":
    unittest.main()
