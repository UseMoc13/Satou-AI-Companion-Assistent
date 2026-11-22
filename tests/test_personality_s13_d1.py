"""Offline personality profile, prompt, transport and runtime regression."""
from dataclasses import asdict, replace
import json
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.core.persona import system_prompt
from satou.core.personality_profiles import (
    Personality, DEFAULTS, load_personality, save_personality, style_for,
    validate_personality_request, process_personality,
)
from satou.desktop_bridge.voice_feed import VisualVoiceFeed, _VisualQueue
from satou.settings import Settings
from satou.voice.engine import VoiceEngine, VoicePhase


def payload(action="load", character="capri", **extra):
    data = {"character": character, "action": action}
    if action == "save":
        data["profile"] = asdict(Personality(enabled=True, warmth=2, energy=0, humor=0))
    data.update(extra)
    return data


def wire(data, ident="persona-test"):
    return json.dumps({"version": 1, "type": "persona.request",
                       "request_id": ident, "payload": data})


class PersonalityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "personality.json"
        patcher = patch("satou.core.personality_profiles.personality_path", return_value=self.path)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_missing_defaults_preserve_original_styles(self):
        self.assertEqual(load_personality(self.path, "satou"), DEFAULTS["satou"])
        self.assertIn("Hangat, tenang", style_for("satou"))
        self.assertIn("Energik, playful", style_for("capri"))
        self.assertFalse(self.path.exists())

    def test_save_independent_profiles(self):
        a = Personality(True, energy=0, humor=0)
        b = Personality(True, energy=2, humor=2)
        save_personality(self.path, "satou", a)
        save_personality(self.path, "capri", b)
        self.assertEqual(load_personality(self.path, "satou"), a)
        self.assertEqual(load_personality(self.path, "capri"), b)

    def test_reset_only_selected(self):
        a = Personality(True, energy=1)
        save_personality(self.path, "satou", a)
        save_personality(self.path, "capri", Personality(True, energy=0))
        self.assertEqual(process_personality(self.path, payload("reset")), DEFAULTS["capri"])
        self.assertEqual(load_personality(self.path, "satou"), a)
        self.assertIn("Energik, playful", style_for("capri"))

    def test_invalid_profile_rejected_without_write(self):
        for profile in (Personality(enabled=1), Personality(energy=3), Personality(warmth=True),
                        Personality(humor="funny"), Personality(detail=-1)):
            with self.assertRaises(ValueError):
                save_personality(self.path, "satou", profile)
        self.assertFalse(self.path.exists())

    def test_corrupt_file_falls_back_and_is_not_overwritten(self):
        self.path.write_text('{"schema":1,"schema":1,"characters":{}}', encoding="utf-8")
        old = self.path.read_bytes()
        self.assertIn("Energik, playful", style_for("capri"))
        with self.assertRaises(ValueError):
            save_personality(self.path, "capri", Personality(True))
        self.assertEqual(self.path.read_bytes(), old)

    def test_prompt_uses_custom_style_without_changing_identity_or_rules(self):
        save_personality(self.path, "capri", Personality(True, energy=0, humor=0, formality=2))
        prompt = system_prompt("Capri", ["user.likes: Python"], character_id="capri")
        self.assertIn("Gaya komunikasi: hangat sewajarnya; tenang; hindari humor", prompt)
        self.assertIn("lebih formal dan sopan", prompt)
        self.assertIn("Identitas karakter aktif: Capri", prompt)
        self.assertIn("tidak mengubah batas izin", prompt)
        self.assertIn("Jangan mengarang fakta", prompt)
        self.assertIn("user.likes: Python", prompt)
        self.assertNotIn("Gaya komunikasi: Energik, playful", prompt)

    def test_legacy_prompt_ignores_personality_file(self):
        legacy = system_prompt("Satou")
        save_personality(self.path, "satou", Personality(True, energy=2))
        self.assertEqual(system_prompt("Satou"), legacy)

    def test_next_direct_and_stream_turn_read_saved_profile(self):
        settings = configure_character(Settings(data_dir=self.root, character_id="",
            conversation_log=False, companion_memory=False, companion_auto_capture=False,
            knowledge_enabled=False, enable_cloud=False, profile=False), "capri")
        ai = Assistant(settings)
        ai.local = Mock()
        ai.local.chat.return_value = "Halo!"
        ai.reply("Halo")
        self.assertIn("Energik, playful", ai.local.chat.call_args.args[1][0]["content"])
        save_personality(self.path, "capri", Personality(True, energy=0, humor=0))
        ai.local.chat_stream.return_value = iter(["Halo lagi."])
        self.assertEqual("".join(ai.reply_stream("Halo lagi", threading.Event())), "Halo lagi.")
        self.assertIn("tenang; hindari humor", ai.local.chat_stream.call_args.args[1][0]["content"])
        ai.local.preload.assert_not_called()
        self.assertEqual(ai.reply("Siapa nama kamu?")[0], "Namaku Capri.")

    def test_valid_requests(self):
        for action in ("load", "save", "reset"):
            data = payload(action)
            self.assertEqual(validate_personality_request(wire(data)), ("persona-test", data))

    def test_invalid_requests(self):
        for data in (payload(character="../capri"), payload("delete"), payload(path="file"),
                     payload("save", profile={"enabled": True, "system_prompt": "unsafe"}),
                     payload("save", profile=asdict(Personality(energy=10)))):
            self.assertIsNone(validate_personality_request(wire(data)))
        self.assertIsNone(validate_personality_request(wire(payload(), "chat-test")))
        self.assertIsNone(validate_personality_request(wire(payload()).replace('"version": 1', '"version": 1, "version": 1')))
        self.assertIsNone(validate_personality_request("x"*1025))

    def test_ack_survives_phase_updates(self):
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(poll=lambda: None)
        feed._messages = _VisualQueue(maxsize=16)
        feed._sequence = 0
        self.assertTrue(feed.publish_personality_result("persona-test", "capri", True,
                                                       "ok", DEFAULTS["capri"]))
        for _ in range(32):
            feed.publish("idle")
        messages = [json.loads(feed._messages.get_nowait()) for _ in range(feed._messages.qsize())]
        ack = [m for m in messages if m["type"] == "persona.result"]
        self.assertEqual(len(ack), 1)
        self.assertEqual(ack[0]["payload"]["profile"], asdict(DEFAULTS["capri"]))

    def test_idle_save_preserves_active_runtime(self):
        feed = Mock()
        config = SimpleNamespace(character_id="satou", name="Satou")
        ai = Mock(settings=config)
        engine = VoiceEngine(ai, visual_feed=feed)
        self.assertTrue(engine._handle("personality_request", ("persona-test", payload("save"), feed)))
        self.assertEqual(engine.settings, config)
        self.assertTrue(load_personality(self.path, "capri").enabled)
        self.assertTrue(feed.publish_personality_result.call_args.args[2])
        ai.reply.assert_not_called()
        ai.reply_stream.assert_not_called()

    def test_busy_or_pending_confirmation_disallows_write(self):
        feed = Mock()
        engine = VoiceEngine(Mock(settings=SimpleNamespace(character_id="capri")), visual_feed=feed)
        for phase in (VoicePhase.RECORDING, VoicePhase.CONFIRMING,VoicePhase.PROCESSING, VoicePhase.SPEAKING):
            engine.phase = phase
            engine._handle("personality_request", ("persona-test", payload("save"), feed))
            self.assertFalse(feed.publish_personality_result.call_args.args[2])
        engine.phase = VoicePhase.IDLE
        engine._pending_transcript = "Halo"
        engine._handle("personality_request", ("persona-test", payload("save"), feed))
        self.assertFalse(feed.publish_personality_result.call_args.args[2])
        self.assertFalse(self.path.exists())

    def test_unbound_feed_and_legacy_session_ignored(self):
        feed, other = Mock(), Mock()
        ai = Mock(settings=SimpleNamespace(character_id="satou"))
        engine = VoiceEngine(ai, visual_feed=feed)
        engine._handle("personality_request", ("persona-test", payload("save"), other))
        engine.settings = SimpleNamespace(character_id="")
        engine._handle("personality_request", ("persona-test", payload("save"), feed))
        feed.publish_personality_result.assert_not_called()
        other.publish_personality_result.assert_not_called()
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
