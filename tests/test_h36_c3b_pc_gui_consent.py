"""H36-C3B offline wire/interrupt tests: no Windows focus command executed."""
from __future__ import annotations

import json
import queue
import threading
import time
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from satou.control.agent_desktop_window_focus_h36c import (
    Outcome, Window, focus_notepad_once,
)
from satou.desktop_bridge.pc_action_wire_h36c3b import (
    PcActionEvent, validate_pc_action_packet,
)
from satou.desktop_bridge.pc_session_h36c2 import PcSessionEvent, PcSessionOwner

NONCE = "a" * 64
SID = "1" * 32
RID = "pca-" + "2" * 32
TOKEN = "f" * 32


def packet(kind="prepare", **updates):
    payload = {"character": "capri", "nonce": NONCE,
               "session_id": SID, "generation": 1}
    payload.update({"action": "focus_notepad", "arguments": {}} if kind == "prepare"
                   else {"token": TOKEN, "accepted": True})
    payload.update(updates)
    return json.dumps({"version": 1, "type": f"pc.action.{kind}",
                       "request_id": RID, "payload": payload},
                      separators=(",", ":"))


class _Lock:
    def __enter__(self): return self
    def __exit__(self, *args): return False


class PcActionWireTests(unittest.TestCase):
    def parse(self, raw):
        return validate_pc_action_packet(raw, expected_nonce=NONCE)

    def test_prepare_is_typed_and_never_authorizes_mutation(self):
        event = self.parse(packet())
        self.assertEqual(event, PcActionEvent("prepare", RID, SID, 1))
        self.assertFalse(event.accepted)
        self.assertIsNone(event.token)

    def test_decision_requires_specific_one_time_token_and_boolean(self):
        event = self.parse(packet("decision", accepted=False))
        self.assertEqual(event, PcActionEvent("decision", RID, SID, 1, TOKEN, False))
        self.assertIs(type(event.accepted), bool)
        for value in (1, "true", None, [], {}):
            self.assertIsNone(self.parse(packet("decision", accepted=value)))

    def test_no_other_action_app_or_arguments(self):
        for updates in ({"action": "launch_app"}, {"action": "focus_notepad",
                        "arguments": {"app": "explorer.exe"}},
                        {"arguments": ["notepad.exe"]},
                        {"title": "PRIVATE"},
                        {"command": "powershell"},
                        {"confirmed": True}):
            self.assertIsNone(self.parse(packet(**updates)))

    def test_wrong_nonce_and_replay_identity_rejected(self):
        self.assertIsNone(validate_pc_action_packet(
            packet(), expected_nonce="b" * 64))
        self.assertIsNone(validate_pc_action_packet(
            packet(), expected_nonce=None))
        self.assertIsNone(self.parse(packet(nonce="b" * 64)))
        self.assertIsNone(self.parse(packet(session_id="9" * 31)))
        self.assertIsNone(self.parse(packet(generation=0)))
        self.assertIsNone(self.parse(packet(generation=True)))
        self.assertIsNone(self.parse(packet(generation=2**53)))

    def test_bad_token_never_matches_approval_schema(self):
        for token in ("", "private-window-id", "Z" * 32, 123, "f" * 33):
            self.assertIsNone(self.parse(packet("decision", token=token)))

    def test_duplicate_fields_and_extra_top_level_rejected(self):
        self.assertIsNone(self.parse(packet().replace(
            '"nonce":"', '"nonce":"'+ NONCE + '","nonce":"', 1)))
        raw = json.loads(packet())
        raw["unsafe"] = 1
        self.assertIsNone(self.parse(json.dumps(raw)))

    def test_wrong_types_and_oversize_are_rejected(self):
        for raw in ("", "{", "[]", "{}", 12, "x" * 513, "\ud800"):
            self.assertIsNone(self.parse(raw))
        for kind in ("execute", "tools.prepare", "cancel"):
            self.assertIsNone(self.parse(packet(kind)))

    def test_explicit_character_and_request_namespace_required(self):
        self.assertIsNone(self.parse(packet(character="satou")))
        raw = json.loads(packet())
        raw["request_id"] = "pc-" + "0" * 32
        self.assertIsNone(self.parse(json.dumps(raw)))

    def test_owner_atomic_lease_changes_on_pause_resume_stop(self):
        owner = PcSessionOwner()
        def evt(action, generation, sequence):
            return PcSessionEvent(action, SID, generation,
                                  "pc-" + f"{sequence:032x}",
                                  action in {"start", "resume"}, sequence)
        self.assertIsNone(owner.lease(now=10))
        self.assertTrue(owner.accept(evt("start", 1, 1), now=10))
        self.assertEqual(owner.lease(now=10.1), (SID, 1))
        self.assertTrue(owner.accept(evt("pause", 2, 2), now=10.2))
        self.assertIsNone(owner.lease(now=10.3))
        self.assertTrue(owner.accept(evt("resume", 3, 3), now=10.4))
        self.assertEqual(owner.lease(now=10.5), (SID, 3))
        self.assertTrue(owner.accept(evt("stop", 4, 4), now=10.6))
        self.assertIsNone(owner.lease(now=10.7))

    def test_stopped_lease_cannot_be_rearmed_by_heartbeat(self):
        owner = PcSessionOwner()
        self.assertFalse(owner.fresh(now=1.0))
        self.assertIsNone(owner.lease(now=1.1))
        owner.revoke()
        self.assertIsNone(owner.lease(now=2.0))

    def test_authorization_can_prevent_any_preflight_after_approval(self):
        calls = []
        def runner(args, **kwargs):
            calls.append(args)
            raise AssertionError("must never execute")
        target = Outcome(True, "ready", Window("w-123", 100, "inst"), "2.6")
        result = focus_notepad_once(
            target, confirmed=True, authorized=lambda: False,
            platform="win32", locate=lambda _: "FAKE_BIN",
            runner=runner, lock_factory=_Lock)
        self.assertEqual(result.reason, "session_revoked")
        self.assertEqual(calls, [])

    def test_stop_between_last_read_and_focus_prevents_os_command(self):
        calls = []
        checks = []
        def authorized():
            checks.append(True)
            return len(checks) == 1
        def runner(args, **kwargs):
            calls.append(args)
            self.assertEqual(args[1], "list-windows")
            data = [{"id": "w-123", "pid": 100, "app_name": "notepad.exe",
                     "process_instance": "inst", "is_focused": False}]
            return SimpleNamespace(returncode=0, stdout=json.dumps({
                "ok": True, "version": "2.6", "command": "list-windows",
                "data": data}))
        target = Outcome(True, "ready", Window("w-123", 100, "inst"), "2.6")
        result = focus_notepad_once(
            target, confirmed=True, authorized=authorized,
            platform="win32", locate=lambda _: "FAKE_BIN",
            runner=runner, lock_factory=_Lock)
        self.assertEqual(result.reason, "session_revoked")
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(checks), 2)

    def test_authorization_exception_fails_closed(self):
        def broken():
            raise RuntimeError("PRIVATE FILE")
        target = Outcome(True, "ready", Window("w-123", 100, "inst"), "2.6")
        self.assertEqual(focus_notepad_once(
            target, confirmed=True, authorized=broken,
            platform="win32", locate=lambda _: "FAKE_BIN",
            runner=lambda *a, **kw: self.fail("must not execute"),
            lock_factory=_Lock).reason, "session_revoked")


class _Feed:
    def __init__(self):
        self._closed = False
        self._process = SimpleNamespace(poll=lambda: None)
        self.previews = []
        self.results = []

    def publish_pc_action_preview(self, ident, token, description):
        self.previews.append((ident, token, description))
        return True

    def publish_pc_action_result(self, ident, ok, reason):
        self.results.append((ident, ok, reason))
        return True


class PcActionOwnerLoopTests(unittest.TestCase):
    """One-session synthetic owner dispatch; never runs agent-desktop."""

    def setUp(self):
        from satou.voice.engine import VoiceEngine, VoicePhase
        self.engine = VoiceEngine.__new__(VoiceEngine)
        self.feed = _Feed()
        e = self.engine
        e.settings = SimpleNamespace(
            character_id="capri", capri_agent_desktop_tools_enabled=True)
        e._visual_feed = self.feed
        e._phase = VoicePhase.IDLE
        e._worker = None
        e._avatar_tool = None
        e._managed_gesture_session = SimpleNamespace(session_id=None)
        e._gesture_mic_adapter = SimpleNamespace(owner=None)
        e._pc_action_preparing = None
        e._pc_action_pending = None
        e._pc_action_running = None
        e.events = queue.Queue()
        e._pc_session = PcSessionOwner()
        self.assertTrue(e._pc_session.accept(
            PcSessionEvent("start", SID, 1, "pc-" + "0"*31 + "1",
                           True, 1), now=time.monotonic()))

    def _fake(self, focus=None):
        from satou.control.pc_action_gateway_h36c3a import PcActionGateway
        class MockGateway(PcActionGateway):
            def __init__(self, *args, **kwargs):
                kwargs["preview"] = lambda: Outcome(
                    True, "ready", Window("private-window", 99, "private-instance"),
                    "2.6")
                kwargs["focus"] = focus or (lambda value, *, confirmed:
                    Outcome(True, "focus_verified"))
                super().__init__(*args, **kwargs)
        return patch("satou.control.pc_action_gateway_h36c3a.PcActionGateway",
                     MockGateway)

    def _prepare(self):
        self.engine._handle_gui_pc_action(
            (PcActionEvent("prepare", RID, SID, 1), self.feed))
        action, payload = self.engine.events.get(timeout=3.0)
        self.assertEqual(action, "gui_pc_action_prepared")
        self.engine._handle(action, payload)
        self.assertEqual(len(self.feed.previews), 1)
        self.assertIn("Notepad", self.feed.previews[0][2])
        return self.feed.previews[0][1]

    def _complete(self):
        action, payload = self.engine.events.get(timeout=3.0)
        self.assertEqual(action, "gui_pc_action_complete")
        self.engine._handle(action, payload)

    def test_slow_preflight_can_process_heartbeat_then_cancel_on_pause(self):
        from satou.control.pc_action_gateway_h36c3a import PcActionGateway
        entered = threading.Event()
        release = threading.Event()
        def slow_preview():
            entered.set()
            release.wait(2)
            return Outcome(True, "ready", Window("private-window", 9, "p"),
                           "2.6")
        class SlowGateway(PcActionGateway):
            def __init__(self, *args, **kwargs):
                kwargs["preview"] = slow_preview
                kwargs["focus"] = lambda value, *, confirmed: Outcome(
                    True, "focus_verified")
                super().__init__(*args, **kwargs)
        with patch("satou.control.pc_action_gateway_h36c3a.PcActionGateway",
                   SlowGateway):
            self.engine._handle_gui_pc_action(
                (PcActionEvent("prepare", RID, SID, 1), self.feed))
            self.assertTrue(entered.wait(2))
            # The owner event loop is not blocked in agent-desktop preflight.
            self.assertTrue(self.engine._pc_session.accept(PcSessionEvent(
                "heartbeat", SID, 1, "pc-" + "0"*31 + "2", False, 2),
                now=time.monotonic()))
            self.engine._revoke_pc_action()
            self.assertTrue(self.engine._pc_session.accept(PcSessionEvent(
                "pause", SID, 2, "pc-" + "0"*31 + "3", False, 3),
                now=time.monotonic()))
            release.set()
            action, payload = self.engine.events.get(timeout=3)
            self.assertEqual(action, "gui_pc_action_prepared")
            self.engine._handle(action, payload)
            self.assertEqual(self.feed.previews, [])
            self.assertEqual(self.feed.results[-1], (RID, False, "cancelled"))

    def test_gui_prepare_is_read_only_and_approval_is_distinct(self):
        with self._fake():
            token = self._prepare()
            self.assertEqual(self.feed.results, [])
            self.assertIsNone(self.engine._pc_action_running)
            self.engine._handle_gui_pc_action(
                (PcActionEvent("decision", RID, SID, 1, token, False), self.feed))
            self.assertEqual(self.feed.results[-1], (RID, False, "denied"))
            self.assertIsNone(self.engine._pc_action_running)

    def test_approved_one_shot_returns_result_without_private_target(self):
        with self._fake():
            token = self._prepare()
            self.engine._handle_gui_pc_action(
                (PcActionEvent("decision", RID, SID, 1, token, True), self.feed))
            self._complete()
            self.assertEqual(self.feed.results, [(RID, True, "focus_verified")])
            self.engine._handle_gui_pc_action(
                (PcActionEvent("decision", RID, SID, 1, token, True), self.feed))
            self.assertEqual(self.feed.results[-1], (RID, False, "not_pending"))
            self.assertNotIn("private-window", repr(self.feed.results))

    def test_pause_cancels_pending_preview_and_blocks_stale_decision(self):
        with self._fake():
            token = self._prepare()
            self.engine._revoke_pc_action()
            self.assertTrue(self.engine._pc_session.accept(
                PcSessionEvent("pause", SID, 2, "pc-" + "0"*31 + "2",
                               False, 2), now=time.monotonic()))
            self.engine._handle_gui_pc_action(
                (PcActionEvent("decision", RID, SID, 1, token, True), self.feed))
            self.assertEqual(self.feed.results[-1][1], False)
            self.assertIsNone(self.engine._pc_action_running)

    def test_stop_while_focus_worker_inflight_never_reports_success(self):
        entered = threading.Event()
        release = threading.Event()
        def delayed(value, *, confirmed):
            self.assertTrue(confirmed)
            entered.set()
            release.wait(2)
            return Outcome(True, "focus_verified")
        with self._fake(delayed):
            token = self._prepare()
            self.engine._handle_gui_pc_action(
                (PcActionEvent("decision", RID, SID, 1, token, True), self.feed))
            self.assertTrue(entered.wait(2))
            self.engine._pc_session.revoke()
            self.engine._revoke_pc_action()
            release.set()
            self._complete()
            self.assertEqual(self.feed.results[-1], (RID, False, "cancelled"))


if __name__ == "__main__":
    unittest.main()
