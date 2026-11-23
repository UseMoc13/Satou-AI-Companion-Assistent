"""Character defaults and per-preset model routing use existing session boundaries."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from satou.core.assistant import Assistant
from satou.core.character_session import chat_model_for, configure_character
from satou.core.persona import system_prompt
from satou.core.personality_profiles import Personality, save_personality
from satou.evaluation.natural_dialogue import create_synthetic_assistant
from satou.settings import Settings
from satou.voice.engine import VoiceEngine


class CharacterPresetTests(unittest.TestCase):
    def test_default_capri_lore_is_local_to_the_active_companion(self):
        capri = system_prompt("Capri", character_id="capri", use_saved_style=False)
        self.assertIn("Project Capricorn", capri)
        self.assertIn("biochip", capri)
        self.assertIn("Dalam roleplay fiksi", capri)
        self.assertIn("ikuti format yang diminta", capri)
        self.assertNotIn("Project Capricorn", system_prompt("Satou", character_id="satou", use_saved_style=False))
        self.assertNotIn("Project Capricorn", system_prompt("Capri", character_id="capri", companion_enabled=False))

    def test_existing_enabled_personality_still_takes_precedence(self):
        with TemporaryDirectory() as directory:
            profile = Path(directory) / "personality.json"
            with patch("satou.core.personality_profiles.personality_path", return_value=profile):
                self.assertIn("Project Capricorn", system_prompt("Capri", character_id="capri"))
                save_personality(profile, "capri", Personality(enabled=True, prompt="Jawab dengan tenang."))
                custom = system_prompt("Capri", character_id="capri")
                self.assertIn("Jawab dengan tenang.", custom)
                self.assertNotIn("Project Capricorn", custom)

    def test_switch_selects_each_model_and_keeps_the_shared_fallback(self):
        with TemporaryDirectory() as directory:
            base = Settings(
                data_dir=Path(directory), chat_model="shared:latest", fast_model="fast:latest",
                satou_chat_model="", capri_chat_model="capri-local:4b",
                companion_enabled=True, assistant_enabled=False, enable_cloud=False,
                conversation_log=False, profile=False,
            )
            assistant = Assistant(configure_character(base, "satou"))
            assistant.local = Mock()
            assistant.local.chat.return_value = "Jawaban dari model lokal."
            assistant.local.chat_stream.return_value = iter(["Jawaban streaming."])
            prompt = "Jelaskan perbedaan dua pola desain perangkat lunak."

            assistant.reply(prompt)
            self.assertEqual(assistant.local.chat.call_args.args[0], "shared:latest")
            assistant.activate_character(assistant.prepare_character_switch("capri"))
            assistant.reply(prompt)
            self.assertEqual(assistant.local.chat.call_args.args[0], "capri-local:4b")
            self.assertEqual("".join(assistant.reply_stream(prompt)), "Jawaban streaming.")
            self.assertEqual(assistant.local.chat_stream.call_args.args[0], "capri-local:4b")
            assistant.reply("!fast " + prompt)
            self.assertEqual(assistant.local.chat.call_args.args[0], "fast:latest")
            self.assertFalse(assistant.settings.assistant_enabled)
            assistant.activate_character(assistant.prepare_character_switch("satou"))
            self.assertEqual(chat_model_for(assistant.settings), "shared:latest")
            self.assertEqual(assistant.settings.chat_model, "shared:latest")
            assistant.local.preload.assert_not_called()

    def test_voice_preloads_model_for_the_active_preset(self):
        settings = configure_character(Settings(
            chat_model="shared:latest", satou_chat_model="satou-local:latest",
            warmup_voice=True, profile=False,
        ), "satou")
        assistant = SimpleNamespace(settings=settings, local=Mock())
        engine = VoiceEngine(assistant)
        with (
            patch.dict("sys.modules", {"faster_whisper": SimpleNamespace(WhisperModel=Mock())}),
            patch("satou.voice.tts.warmup_piper"),
            patch("satou.voice.supertonic_backend.warmup_supertonic"),
            patch("builtins.print"),
        ):
            engine.warmup()
        assistant.local.preload.assert_called_once_with(
            "satou-local:latest", keep_alive=settings.keep_alive, num_ctx=settings.num_ctx,
        )

    def test_synthetic_review_keeps_the_explicit_model_even_with_a_user_override(self):
        base = Settings(capri_chat_model="personal:4b", satou_chat_model="personal:2b")
        with TemporaryDirectory() as directory, patch(
            "satou.evaluation.natural_dialogue.Settings", side_effect=lambda **options: replace(base, **options),
        ):
            assistant = create_synthetic_assistant(
                Path(directory), url="http://127.0.0.1:11434", model="review:4b", character_id="capri",
            )
            self.assertEqual(chat_model_for(assistant.settings), "review:4b")


if __name__ == "__main__":
    unittest.main()
