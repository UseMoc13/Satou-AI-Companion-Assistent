from dataclasses import replace
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character, identity_reply
from satou.core.persona import system_prompt
from satou.memory.store import MemoryStore
from satou.settings import Settings


class CharacterSessionTests(unittest.TestCase):
    def setUp(self):
        # Test builtin style independently of real user preferences.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = patch("satou.core.personality_profiles.personality_path",
                        return_value=Path(tmp.name) / "personality.json")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_legacy_settings_unchanged(self):
        base = Settings(character_id="")
        self.assertIs(configure_character(base, ""), base)

    def test_character_configuration_only_changes_identity_voice(self):
        base = Settings(character_id="", chat_model="qwen3.5:4b-q4_K_M",
                        tts_backend="hybrid", enable_cloud=False)
        for name in ("satou", "capri"):
            s = configure_character(base, name)
            self.assertEqual(s, replace(base, character_id=name, name=name.title(),
                                       tts_backend="supertonic", voice_studio_enabled=True,
                                       voice_studio_character=name))
        self.assertEqual(base.tts_backend, "hybrid")

    def test_invalid_character_rejected(self):
        with self.assertRaises(ValueError):
            configure_character(Settings(), "../capri")

    def test_identity_answers(self):
        self.assertEqual(identity_reply("Siapa namamu?", "capri"), "Namaku Capri.")
        self.assertEqual(identity_reply("What is your name?", "satou"), "My name is Satou.")
        self.assertIn("Aku Capri.", identity_reply("Siapa nama Satou?", "capri"))
        self.assertIn("Aku Capri,", identity_reply("Perkenalkan dirimu!", "capri"))
        self.assertIsNone(identity_reply("Apa itu GPU?", "capri"))
        self.assertIsNone(identity_reply("Siapa namamu?", ""))

    def test_prompt_character_style_and_boundaries(self):
        capri = system_prompt("Capri", ["user.likes: Arknights"], character_id="capri")
        self.assertIn("Kamu adalah Capri", capri)
        self.assertIn("Energik, playful", capri)
        self.assertIn("jelaskan bahwa kamu Capri", capri)
        self.assertIn("assistant.* mengacu pada identitas Capri", capri)
        self.assertIn("tidak mengubah batas izin", capri)
        self.assertIn("Jangan mengarang fakta", capri)
        self.assertIn("user.likes: Arknights", capri)

    def test_shared_user_facts_and_scoped_assistant(self):
        with tempfile.TemporaryDirectory() as dir:
            path = Path(dir) / "satou.db"
            legacy = MemoryStore(path)
            legacy.remember_fact("assistant", "name", "OldName")
            legacy.remember_fact("assistant", "other", "Satou note")
            satou = MemoryStore(path, character_id="satou")
            capri = MemoryStore(path, character_id="capri")
            capri.remember_fact("user", "likes", "Arknights")
            capri.remember_fact("assistant", "other", "Capri note")
            self.assertEqual(satou.list_facts("user"), capri.list_facts("user"))
            self.assertEqual([r[3] for r in satou.list_facts("assistant")], ["Satou note"])
            self.assertEqual([r[3] for r in capri.list_facts("assistant")], ["Capri note"])
            self.assertIn("OldName", [r[3] for r in legacy.list_facts("assistant")])
            self.assertNotIn("Capri note", [r[3] for r in legacy.list_facts()])

    def test_cross_character_delete_blocked(self):
        with tempfile.TemporaryDirectory() as dir:
            path = Path(dir) / "satou.db"
            satou = MemoryStore(path, character_id="satou")
            capri = MemoryStore(path, character_id="capri")
            capri.remember_fact("assistant", "other", "Private Capri note")
            ident = capri.list_facts("assistant")[0][0]
            self.assertFalse(satou.forget_fact(ident))
            self.assertTrue(capri.forget_fact(ident))

    def test_managed_identity_not_mutable(self):
        with tempfile.TemporaryDirectory() as dir:
            store = MemoryStore(Path(dir) / "satou.db", character_id="capri")
            with self.assertRaises(ValueError):
                store.remember_fact("assistant", "name", "Satou")

    def test_direct_and_stream_identify_without_llm(self):
        with tempfile.TemporaryDirectory() as dir:
            settings = configure_character(Settings(data_dir=Path(dir),
                conversation_log=False, companion_memory=False,
                companion_auto_capture=False), "capri")
            ai = Assistant(settings)
            ai.local = Mock()
            answer, _ = ai.reply("Siapa nama kamu?")
            self.assertEqual(answer, "Namaku Capri.")
            self.assertEqual("".join(ai.reply_stream("Who are you?", threading.Event())),
                             "I'm Capri, your desktop AI assistant and companion.")
            ai.local.chat.assert_not_called()
            ai.local.chat_stream.assert_not_called()

    def test_cancelled_identity_stream_no_history(self):
        with tempfile.TemporaryDirectory() as dir:
            settings = configure_character(Settings(data_dir=Path(dir),
                conversation_log=False, companion_auto_capture=False), "capri")
            ai = Assistant(settings)
            cancel = threading.Event()
            cancel.set()
            self.assertEqual(list(ai.reply_stream("Siapa kamu?", cancel)), [])
            self.assertEqual(ai.history, [])

    def test_normal_chat_injects_active_persona(self):
        with tempfile.TemporaryDirectory() as dir:
            settings = configure_character(Settings(data_dir=Path(dir),
                conversation_log=False, companion_auto_capture=False,
                companion_memory=False, knowledge_enabled=False, profile=False), "capri")
            ai = Assistant(settings)
            ai.local = Mock()
            ai.local.chat.return_value = "Halo!"
            ai.reply("Halo")
            messages = ai.local.chat.call_args.args[1]
            self.assertIn("Identitas karakter aktif: Capri", messages[0]["content"])
            self.assertIn("Energik, playful", messages[0]["content"])


if __name__ == "__main__":
    unittest.main()
