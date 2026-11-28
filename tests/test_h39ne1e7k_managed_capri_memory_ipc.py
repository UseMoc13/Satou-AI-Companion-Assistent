"""H39-NE1E Capri Memory: managed request -> VoiceEngine -> response.

This specifically reproduces the reported Settings stuck at "Memeriksa izin"
without starting a microphone, actual desktop, Groq, or user-data pipeline.
"""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import queue
import unittest

from satou.memory.capri_manual_consent_h39ne1e7k import (
    validate_capri_memory_request,
)
from satou.voice.engine import VoiceEngine, VoicePhase


class _Feed:
    def __init__(self, *, accept=True):
        self.responses = []
        self.accept = accept

    def publish_capri_memory_result(self, ident, ok, message, profile=None):
        self.responses.append((ident, ok, message, profile))
        return self.accept


class CapriMemoryOwnedIpcTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory(prefix="h39-capri-managed-ipc-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.feed = _Feed()
        # Avoid devices, STT and real desktop. Test actual owner handler.
        self.engine = VoiceEngine.__new__(VoiceEngine)
        self.engine.settings = SimpleNamespace(
            character_id="capri", data_dir=self.root,
        )
        self.engine._visual_feed = self.feed
        self.engine._phase = VoicePhase.IDLE
        self.engine._terminal_editing = False
        self.engine._pending_transcript = None
        self.engine._pending_correction = None
        self.engine._worker = None
        self.engine._confirmation_worker = None

    def send(self, action, *, ident=None, feed=None, **kwargs):
        ident = ident or "caprimem-" + "7" * 32
        body = json.dumps({
            "version": 1,
            "type": "caprimem.request",
            "request_id": ident,
            "payload": {"character": "capri", "action": action, **kwargs},
        }, ensure_ascii=False)
        valid = validate_capri_memory_request(body)
        self.assertIsNotNone(valid)
        self.engine._handle_capri_manual_memory(
            (valid[0], valid[1], feed or self.feed)
        )
        return self.feed.responses[-1] if self.feed.responses else None

    def test_prepare_add_receives_review_ack_to_show_dialog(self):
        ack = self.send("prepare_add", kind="project", subject="Rainfall")
        self.assertIsNotNone(ack)
        self.assertTrue(ack[1])
        self.assertEqual(ack[3]["stage"], "review")
        self.assertEqual(ack[3]["subject"], "Rainfall")
        self.assertFalse((self.root / "satou.db").exists())

    def test_confirm_ack_then_list_ack_and_local_default_off(self):
        prep = self.send("prepare_add", kind="project", subject="Rainfall")
        challenge = prep[3]
        confirmed = self.send("confirm", token=challenge["token"],
                              challenge=challenge["challenge"],
                              ident="caprimem-" + "8" * 32)
        self.assertTrue(confirmed[1])
        self.assertEqual(confirmed[3]["stage"], "recorded")
        listed = self.send("list", ident="caprimem-" + "9" * 32)
        self.assertTrue(listed[1])
        self.assertEqual(listed[3]["count"], 1)
        self.assertFalse(listed[3]["items"][0]["share"])

    def test_cancel_sends_ack_without_writes(self):
        prep = self.send("prepare_add", kind="project", subject="Rainfall")
        ack = self.send("cancel", token=prep[3]["token"],
                        ident="caprimem-" + "8" * 32)
        self.assertEqual(ack[3]["stage"], "cancelled")
        listed = self.send("list", ident="caprimem-" + "9" * 32)
        self.assertEqual(listed[3]["count"], 0)

    def test_wrong_managed_feed_must_never_approve(self):
        self.send("prepare_add", kind="project", subject="Rainfall",
                  feed=_Feed())
        self.assertEqual(self.feed.responses, [])
        self.assertFalse((self.root / "capri_manual_context.db").exists())

    def test_satou_owner_cannot_approve_capri_memory(self):
        self.engine.settings.character_id = "satou"
        with contextlib.redirect_stdout(io.StringIO()):
            self.send("prepare_add", kind="project", subject="Rainfall")
        self.assertEqual(self.feed.responses, [])
        self.assertFalse((self.root / "capri_manual_context.db").exists())

    def test_busy_engine_rejects_with_explicit_ack(self):
        self.engine._phase = VoicePhase.PROCESSING
        ack = self.send("prepare_add", kind="project", subject="Rainfall")
        self.assertFalse(ack[1])
        self.assertIsNone(ack[3])
        self.assertFalse((self.root / "capri_manual_context.db").exists())

    def test_invalid_secret_never_reaches_response(self):
        ident = "caprimem-" + "7" * 32
        raw = json.dumps({
            "version": 1, "type": "caprimem.request",
            "request_id": ident,
            "payload": {"character": "capri", "action": "prepare_add",
                        "kind": "project", "subject": "password 123456"},
        })
        self.assertIsNone(validate_capri_memory_request(raw))
        self.assertEqual(self.feed.responses, [])

    def test_redacted_ack_never_logs_subject_or_token(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            ack = self.send("prepare_add", kind="project",
                            subject="Rainfall")
        text = stdout.getvalue()
        self.assertIn("[H39-CAPRI-MEM] action=prepare_add", text)
        self.assertIn("ack=queued", text)
        self.assertNotIn("Rainfall", text)
        self.assertNotIn(ack[3]["token"], text)
        self.assertNotIn(ack[3]["challenge"], text)

    def test_owner_reports_dropped_response_without_leaking_text(self):
        self.feed.accept = False
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.send("prepare_add", kind="project", subject="Rainfall")
        self.assertIn("ack=unavailable", stdout.getvalue())
        self.assertNotIn("Rainfall", stdout.getvalue())

    def test_real_managed_gui_wire_reader_owner_reply_roundtrip(self):
        """Exact C# JSON contract -> real Python feed parser -> engine ACK."""
        from satou.desktop_bridge.voice_feed import VisualVoiceFeed, _VisualQueue
        body = json.dumps({
            "version": 1, "type": "caprimem.request",
            "request_id": "caprimem-" + "7" * 32,
            "payload": {"character": "capri", "action": "prepare_add",
                        "kind": "project", "subject": "Rainfall"},
        }, ensure_ascii=False, separators=(",", ":"))
        sent = []
        process = SimpleNamespace(
            stdout=io.BytesIO(body.encode("utf-8") + b"\n"),
            poll=lambda: None,
        )
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._process = process
        feed._closed = False
        feed._messages = _VisualQueue(maxsize=16)
        self.engine._visual_feed = feed
        self.engine.events = queue.Queue()

        def on_memory(ident, data):
            self.engine.events.put(("capri_memory_request",
                                    (ident, data, feed)))
            feed._closed = True  # suppress EOF notice without worker threads

        feed.bind_capri_memory_callback(on_memory)
        with contextlib.redirect_stdout(io.StringIO()):
            feed._read_gui_loop()
            action, payload = self.engine.events.get_nowait()
            self.assertEqual(action, "capri_memory_request")
            self.engine._handle_capri_manual_memory(payload)
        wire = feed._messages.get_nowait()
        response = json.loads(wire)
        self.assertEqual(response["type"], "caprimem.result")
        self.assertEqual(response["request_id"], "caprimem-" + "7" * 32)
        self.assertTrue(response["payload"]["ok"])
        self.assertEqual(response["payload"]["profile"]["stage"], "review")


if __name__ == "__main__":
    unittest.main()
