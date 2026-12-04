"""H36-C5 focused synthetic QA: never treat voice/F8 as PC approval."""
from __future__ import annotations

import json
import queue
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace

from satou.voice.capri_tool_voice_h36c5 import (
    PC_SETTINGS_ONLY, TTL_SECONDS, VoiceToolSession, classify,
    is_trigger, normalize_spoken, offered_ids,
)
from satou.voice.engine import VoiceEngine, VoicePhase
from satou.desktop_bridge.voice_feed import VisualVoiceFeed


class VoiceToolPolicyTests(unittest.TestCase):
    def setUp(self):
        self.session = VoiceToolSession("a" * 32, 130.0)
        self.allowed = frozenset({
            "system_status", "workspace_files", "agent_desktop_status",
            "agent_desktop_notepad_summary", "pc_control",
        })

    def test_exact_trigger_with_case_and_sentence_punctuation(self):
        for text in ("Capri tool", "capri tools", " CAPRI TOOL! "):
            self.assertTrue(is_trigger(text))
            self.assertEqual(
                classify(text, session=None, now=100.0, allowed=self.allowed),
                ("start", ""))

    def test_incomplete_or_command_injection_is_not_a_trigger(self):
        for text in ("capri", "tool", "capri tool bukakan cmd",
                     "capri tool; rm -rf", "tolong capri tool",
                     "capri tool\nstatus sistem", "/capri tool",
                     "Capri tool && powershell"):
            self.assertFalse(is_trigger(text))
            self.assertIsNone(
                classify(text, session=None, now=100.0, allowed=self.allowed))

    def test_select_only_closed_exact_aliases(self):
        cases = {
            "status komputer": "system_status",
            "status sistem": "system_status",
            "daftar file workspace": "workspace_files",
            "status agent desktop": "agent_desktop_status",
            "status agen desktop": "agent_desktop_status",
            "ringkasan notepad": "agent_desktop_notepad_summary",
            "jumlah elemen notepad": "agent_desktop_notepad_summary",
            "fokus notepad": "pc_control",
            "pengaturan pc": "pc_control",
        }
        for phrase, expected in cases.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(
                    classify(phrase, session=self.session,
                             now=101.0, allowed=self.allowed),
                    ("select", expected))

    def test_unknown_natural_language_cannot_become_tool_or_model_chat(self):
        for phrase in ("coba klik semua", "buka powershell",
                       "fokus notepad lalu ketik halo",
                       "fokus notepad dan hapus file", "tolong status komputer",
                       "daftar file workspace dan baca isi"):
            self.assertEqual(
                classify(phrase, session=self.session,
                         now=101.0, allowed=self.allowed),
                ("unknown", ""))

    def test_session_expiry_precedes_any_selection(self):
        self.assertEqual(classify(
            "status komputer", session=self.session,
            now=130.0, allowed=self.allowed), ("expired", ""))

    def test_cancel_does_not_select(self):
        self.assertEqual(classify(
            "batal", session=self.session, now=101.0,
            allowed=self.allowed), ("cancel", ""))

    def test_registry_and_agent_opt_in_required(self):
        self.assertEqual(offered_ids(
            agent_opt_in=False, permitted_read_tools={
                "system_status", "workspace_files", "agent_desktop_status",
                "agent_desktop_notepad_summary"}),
            frozenset({"system_status", "workspace_files",
                       "agent_desktop_status", "agent_desktop_notepad_summary"}))
        self.assertNotIn(PC_SETTINGS_ONLY, offered_ids(
            agent_opt_in=False, permitted_read_tools={"system_status"}))
        self.assertIn(PC_SETTINGS_ONLY, offered_ids(
            agent_opt_in=True, permitted_read_tools={"system_status"}))
        self.assertNotIn("unsafe_execute", offered_ids(
            agent_opt_in=True, permitted_read_tools={"unsafe_execute"}))

    def test_missing_tool_is_blocked(self):
        self.assertEqual(classify(
            "status agent desktop", session=self.session, now=101.0,
            allowed=frozenset({"system_status"})), ("blocked", ""))

    def test_bad_tokens_cannot_own_selection(self):
        for token in ("nothex", "A" * 32, "a" * 31, ""):
            self.assertFalse(VoiceToolSession(token, 200).active(now=101.0))

    def test_transcript_bounds_and_private_ui_text(self):
        for text in ("", "a" * 121, "status komputer\nsecret",
                     "password: 123", "notepad: data@domain.com"):
            self.assertIsNone(normalize_spoken(text))

    def test_stale_modes_are_not_automatically_rearmed(self):
        self.assertEqual(TTL_SECONDS, 30.0)
        self.assertFalse(self.session.active(now=131.0))


class VoiceToolEngineTests(unittest.TestCase):
    def _engine(self, *, enabled=True, agent=False):
        e = object.__new__(VoiceEngine)
        e.settings = SimpleNamespace(
            character_id="capri", assistant_enabled=True,
            capri_voice_tool_selection_enabled=enabled,
            voice_confirmation=True, workspace=Path(tempfile.gettempdir()),
            capri_agent_desktop_tools_enabled=agent,
            profile=False, stt_phrase_correction=False,
        )
        e._visual_feed = SimpleNamespace(_closed=False)
        e._cancel = threading.Event()
        e._phase = VoicePhase.PROCESSING
        e._capri_voice_tool_mode = None
        e._capri_voice_tool_delivery = None
        e.events = queue.Queue()
        return e

    def test_owner_start_only_creates_ephemeral_mode(self):
        e = self._engine()
        e._handle_capri_voice_tool_intent((e._cancel, "start", "", ""))
        self.assertIsInstance(e._capri_voice_tool_mode, VoiceToolSession)
        self.assertEqual(e._capri_voice_tool_delivery, ("choose", ""))
        self.assertIsNone(getattr(e, "_avatar_tool", None))
        self.assertIsNone(getattr(e, "_pc_action_pending", None))

    def test_second_review_selects_existing_local_tool_only(self):
        e = self._engine()
        e._handle_capri_voice_tool_intent((e._cancel, "start", "", ""))
        token = e._capri_voice_tool_mode.token
        e._handle_capri_voice_tool_intent((
            e._cancel, "select", "system_status", token))
        self.assertEqual(e._capri_voice_tool_delivery,
                         ("selected", "system_status"))
        self.assertIsNone(e._capri_voice_tool_mode)

    def test_agent_tool_refused_without_opt_in(self):
        e = self._engine(agent=False)
        e._handle_capri_voice_tool_intent((e._cancel, "start", "", ""))
        token = e._capri_voice_tool_mode.token
        e._handle_capri_voice_tool_intent((
            e._cancel, "select", "agent_desktop_status", token))
        self.assertEqual(e._capri_voice_tool_delivery, ("blocked", ""))

    def test_settings_navigation_refused_without_agent_opt_in(self):
        e = self._engine(agent=False)
        e._handle_capri_voice_tool_intent((e._cancel, "start", "", ""))
        token = e._capri_voice_tool_mode.token
        e._handle_capri_voice_tool_intent((
            e._cancel, "select", "pc_control", token))
        self.assertEqual(e._capri_voice_tool_delivery, ("blocked", ""))

    def test_stale_and_replayed_token_fail_closed(self):
        e = self._engine()
        e._handle_capri_voice_tool_intent((e._cancel, "start", "", ""))
        token = e._capri_voice_tool_mode.token
        e._handle_capri_voice_tool_intent((
            e._cancel, "select", "system_status", "b" * 32))
        self.assertEqual(e._capri_voice_tool_delivery, ("expired", ""))
        self.assertIsNone(e._capri_voice_tool_mode)
        e._handle_capri_voice_tool_intent((
            e._cancel, "select", "system_status", token))
        self.assertNotEqual(e._capri_voice_tool_delivery,
                            ("selected", "system_status"))

    def test_cancelled_job_cannot_select_tool(self):
        e = self._engine()
        e._cancel.set()
        e._handle_capri_voice_tool_intent((e._cancel, "start", "", ""))
        self.assertIsNone(e._capri_voice_tool_mode)

    def test_disabled_feature_cannot_start_owner_session(self):
        e = self._engine(enabled=False)
        e._handle_capri_voice_tool_intent((e._cancel, "start", "", ""))
        self.assertIsNone(e._capri_voice_tool_mode)

    def test_audio_always_requires_f8_for_trigger(self):
        e = self._engine()
        e._transcribe = lambda _: "Capri tool"
        e.assistant = SimpleNamespace(reply=lambda *_: self.fail(
            "Voice trigger must not invoke a model"))
        e._process_turn(b"", e._cancel)
        events = list(e.events.queue)
        self.assertTrue(any(t == "confirm_required" for t, _ in events))
        self.assertFalse(any(t == "capri_voice_tool_intent" for t, _ in events))

    def test_f8_routes_to_local_owner_not_groq(self):
        e = self._engine()
        e.assistant = SimpleNamespace(reply=lambda *_: self.fail(
            "F8 should propose local tool mode, not invoke a model"))
        e._process_turn(None, e._cancel, confirmed_text="Capri tool")
        events = list(e.events.queue)
        self.assertTrue(any(t == "capri_voice_tool_intent" and
                            payload[1] == "start" for t, payload in events))
        self.assertFalse(any(t == "voice_tool_approval" for t, _ in events))

    def test_feature_off_does_not_route_trigger_to_model(self):
        e = self._engine(enabled=False)
        e._transcribe = lambda _: "Capri tool"
        e.assistant = SimpleNamespace(reply=lambda *_: self.fail(
            "Disabled trigger must not go to cloud/local model"))
        e._process_turn(b"", e._cancel)
        self.assertFalse(any(t == "capri_voice_tool_intent"
                             for t, _ in list(e.events.queue)))

    def test_unknown_second_utterance_does_not_fall_into_model(self):
        e = self._engine()
        e._capri_voice_tool_mode = VoiceToolSession("a" * 32, 999999999.0)
        e.assistant = SimpleNamespace(reply=lambda *_: self.fail(
            "Unknown choice cannot fall into model"))
        e._process_turn(None, e._cancel, confirmed_text="hapus seluruh folder")
        self.assertTrue(any(t == "capri_voice_tool_intent" and
                            payload[1] == "unknown"
                            for t, payload in list(e.events.queue)))


class VoiceToolWireTests(unittest.TestCase):
    def test_outbound_packet_fixed_enum_only(self):
        feed = object.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(poll=lambda: None)
        packets = []
        feed._enqueue = lambda item: packets.append(item)
        valid_id = "vtool-" + "a" * 32
        self.assertTrue(feed.publish_capri_voice_tool(
            valid_id, "selected", "system_status"))
        packet = json.loads(packets[-1])
        self.assertEqual(packet["type"], "voice.tool.choice")
        self.assertEqual(packet["payload"]["tool_id"], "system_status")
        self.assertEqual(set(packet["payload"]), {"stage", "tool_id"})
        before = len(packets)
        for request, stage, tool in (
            ("vtool-" + "g" * 32, "selected", "system_status"),
            (valid_id, "selected", "read_workspace_file"),
            (valid_id, "selected", "powershell"),
            (valid_id, "choose", "system_status"),
            (valid_id, "execute", "system_status"),
        ):
            self.assertFalse(feed.publish_capri_voice_tool(
                request, stage, tool))
        self.assertEqual(len(packets), before)


if __name__ == "__main__":
    unittest.main()
