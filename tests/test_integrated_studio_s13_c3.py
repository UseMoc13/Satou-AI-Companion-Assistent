"""Managed desktop studio tests: no real audio, model or user files."""
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from satou.desktop_bridge.voice_feed import VisualVoiceFeed, _VisualQueue
from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.studio_control import (
    validate_studio_request, process_preset, public_profile, preview_voice,
)
from satou.voice.studio_profiles import StudioProfile, load_profile, save_profile


def payload(action="load", character="capri", **extra):
    p = {"action": action, "character": character}
    if action in {"save", "preview"}:
        p["preset"] = public_profile(StudioProfile(supertonic_voice="F3", gain3=.1))
    if action == "preview":
        p.update(language="id", dry=False)
    p.update(extra)
    return p


def wire(p, ident="studio-test"):
    return json.dumps({"version": 1, "type": "studio.request",
                       "request_id": ident, "payload": p})


class StudioProtocolTests(unittest.TestCase):
    def test_load_save_preview_valid(self):
        for action in ("load", "save", "preview"):
            p = payload(action)
            self.assertEqual(validate_studio_request(wire(p)), ("studio-test", p))

    def test_unknown_action_id_character_rejected(self):
        for p, ident in ((payload("delete"), "studio-test"),
                         (payload(character="../capri"), "studio-test"),
                         (payload(), "chat-foo"),
                         (payload(character=[]), "studio-test")):
            self.assertIsNone(validate_studio_request(wire(p, ident)))

    def test_file_paths_text_permissions_rejected(self):
        for extra in ({"path": "other.json"}, {"text": "run tool"},
                      {"permission": True}, {"ffmpeg": "cmd.exe"}):
            self.assertIsNone(validate_studio_request(wire(payload(**extra))))
        bad = payload("save")
        bad["preset"]["kokoro_speaker"] = 53
        self.assertIsNone(validate_studio_request(wire(bad)))

    def test_out_of_range_or_wrong_type_rejected(self):
        for key, value in (("gain3", 2), ("delay4", 10.5), ("pitch1", 13),
                           ("speed", 100.0), ("robot", True), ("enabled", 1),
                           ("output_db", float("nan")), ("engine", ["native"])):
            p = payload("save")
            p["preset"][key] = value
            self.assertIsNone(validate_studio_request(wire(p)), key)
        self.assertIsNone(validate_studio_request(wire(payload("preview", language="na"))))
        self.assertIsNone(validate_studio_request(wire(payload("preview", dry=0))))

    def test_save_preserves_other_character_and_legacy_speaker(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"studio.json"
            satou = StudioProfile(supertonic_voice="F1", main_pitch=1)
            capri = StudioProfile(kokoro_speaker=53)
            save_profile(path, "satou", satou)
            save_profile(path, "capri", capri)
            saved = process_preset(path, payload("save"))
            self.assertEqual(saved.supertonic_voice, "F3")
            self.assertEqual(saved.kokoro_speaker, 53)
            self.assertEqual(load_profile(path, "satou"), satou)
            self.assertEqual(load_profile(path, "capri"), saved)

    def test_preview_does_not_write(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"studio.json"
            candidate = process_preset(path, payload("preview"))
            self.assertEqual(candidate.supertonic_voice, "F3")
            self.assertFalse(path.exists())

    def test_dry_preview_preserves_speaker_but_removes_dsp(self):
        p = StudioProfile(enabled=True, supertonic_voice="F2", main_pitch=3,
                          robot=50, glitch=20, output_db=2, warmth_db=1)
        settings = SimpleNamespace(supertonic_voice="F1")
        def synth(text, cfg, cancel, on_speaking, player):
            self.assertIn("Capri", text)
            self.assertEqual(cfg.supertonic_voice, "F2")
            self.assertEqual(cfg.supertonic_language, "en")
            on_speaking()
        with patch("satou.voice.supertonic_backend.speak_supertonic", side_effect=synth), \
             patch("satou.voice.runtime_style.styled_player") as style:
            self.assertTrue(preview_voice(settings, "capri", "en", True, p,
                                          threading.Event(), Mock()))
        dry = style.call_args.kwargs["preset"]
        self.assertEqual(dry, replace(p, enabled=False, main_pitch=0,
                                      speed=100, robot=0, glitch=0, output_db=0,
                                      warmth_db=0, brightness_db=0))

    def test_cancel_before_preview_does_not_synthesize(self):
        cancel = threading.Event()
        cancel.set()
        with patch("satou.voice.supertonic_backend.speak_supertonic") as synth:
            self.assertFalse(preview_voice(None, "satou", "id", False,
                                           StudioProfile(), cancel, Mock()))
        synth.assert_not_called()

    def test_result_ack_is_bounded_and_survives_phase_updates(self):
        f = VisualVoiceFeed.__new__(VisualVoiceFeed)
        f._closed = False
        f._process = SimpleNamespace(poll=lambda: None)
        f._messages = _VisualQueue(maxsize=16)
        f._sequence = 0
        self.assertTrue(f.publish_studio_result("studio-test", "capri", True, "ok",
                                                StudioProfile()))
        for i in range(40):
            f.publish("speaking" if i % 2 else "idle")
        packets = [json.loads(f._messages.get_nowait()) for _ in range(f._messages.qsize())]
        ack = [packet for packet in packets if packet["type"] == "studio.result"]
        self.assertEqual(len(ack), 1)
        self.assertNotIn("kokoro_speaker", ack[0]["payload"]["preset"])


class StudioRuntimeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/"studio.json"
        self.feed = Mock()
        self.ai = Mock(settings=SimpleNamespace(character_id="satou", name="Satou",
                                                tts_backend="supertonic"))
        self.runtime = VoiceEngine(self.ai, visual_feed=self.feed)
        patcher = patch("satou.voice.studio_control.studio_path", return_value=self.path)
        patcher.start()
        self.addCleanup(patcher.stop)

    def send(self, p, feed=None):
        return self.runtime._handle("studio_request",
            ("studio-test", p, self.feed if feed is None else feed))

    def test_save_and_load_do_not_change_active_character_or_model(self):
        self.send(payload("save"))
        self.send(payload())
        self.assertEqual(self.runtime.settings.character_id, "satou")
        self.assertEqual(load_profile(self.path, "capri").supertonic_voice, "F3")
        self.assertEqual(self.feed.publish_studio_result.call_args.args[4].supertonic_voice, "F3")
        self.ai.reply.assert_not_called()
        self.ai.reply_stream.assert_not_called()

    def test_non_idle_request_cannot_save_or_preview(self):
        for phase in (VoicePhase.RECORDING, VoicePhase.CONFIRMING, VoicePhase.PROCESSING, VoicePhase.SPEAKING):
            self.runtime.phase = phase
            with patch("satou.voice.studio_control.preview_voice") as preview:
                self.send(payload("save"))
                self.send(payload("preview"))
            preview.assert_not_called()
            self.assertFalse(self.path.exists())
            self.assertFalse(self.feed.publish_studio_result.call_args.args[2])

    def test_unbound_feed_ignored(self):
        other = Mock()
        self.send(payload("save"), other)
        self.feed.publish_studio_result.assert_not_called()
        other.publish_studio_result.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_preview_uses_turn_slot_and_no_history(self):
        with patch("satou.voice.studio_control.preview_voice", return_value=True) as preview:
            self.send(payload("preview"))
            self.runtime._worker.join(2)
            self.assertFalse(self.runtime._worker.is_alive())
            self.assertEqual(self.runtime.phase, VoicePhase.PROCESSING)
            self.assertEqual(preview.call_args.args[1:4], ("capri", "id", False))
            self.assertEqual(preview.call_args.args[4].supertonic_voice, "F3")
        self.ai.reply_stream.assert_not_called()
        self.assertFalse(self.path.exists())
        self.assertTrue(self.feed.publish_studio_result.call_args.args[2])
        action, data = self.runtime.events.get_nowait()
        self.assertEqual(action, "done")
        self.runtime._handle(action, data)
        self.assertEqual(self.runtime.phase, VoicePhase.IDLE)

    def test_escape_cancels_preview(self):
        playing = threading.Event()
        def play(settings, who, lang, dry, profile, cancel, callback):
            playing.set()
            cancel.wait(2)
            return False
        with patch("satou.voice.studio_control.preview_voice", side_effect=play):
            self.send(payload("preview"))
            try:
                self.assertTrue(playing.wait(1))
                self.runtime._handle("esc")
                self.assertTrue(self.runtime._cancel.is_set())
            finally:
                self.runtime._cancel.set()
                self.runtime._worker.join(3)
        self.assertFalse(self.feed.publish_studio_result.call_args.args[2])
        self.assertIn("dibatalkan", self.feed.publish_studio_result.call_args.args[3])
        self.runtime._handle(*self.runtime.events.get_nowait())
        self.assertEqual(self.runtime.phase, VoicePhase.IDLE)


if __name__ == "__main__":
    unittest.main()
