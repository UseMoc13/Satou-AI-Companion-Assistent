"""Offline regressions for legacy CLI compatibility and startup cancellation."""
import io
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from satou.cli import main
from satou.settings import Settings
from satou.voice.engine import VoiceEngine


class CharacterStartupTests(unittest.TestCase):
    def test_legacy_cli_without_character_id(self):
        with tempfile.TemporaryDirectory() as directory:
            config = SimpleNamespace(name="Satou", workspace=Path(directory))
            ai = Mock(settings=config)
            with patch("sys.argv", ["satou"]), \
                 patch("satou.cli.Settings", return_value=config), \
                 patch("satou.cli.Assistant", return_value=ai) as create, \
                 patch("builtins.input", return_value="/exit"), redirect_stdout(io.StringIO()):
                main()
            create.assert_called_once_with(config)

    def test_cancel_picker_before_assistant_creation(self):
        with patch("sys.argv", ["satou", "--voice", "--avatar", "--choose-character"]), \
             patch("satou.cli.Settings", return_value=Settings(character_id="")), \
             patch("satou.core.character_session.choose_character", side_effect=KeyboardInterrupt), \
             patch("satou.cli.Assistant") as create, redirect_stdout(io.StringIO()) as out:
            main()
        create.assert_not_called()
        self.assertIn("Pemilihan karakter dibatalkan", out.getvalue())

    def test_close_picker_before_assistant_creation(self):
        with patch("sys.argv", ["satou", "--voice", "--avatar", "--choose-character"]), \
             patch("satou.cli.Settings", return_value=Settings(character_id="")), \
             patch("satou.core.character_session.choose_character", return_value=None), \
             patch("satou.cli.Assistant") as create, redirect_stdout(io.StringIO()):
            main()
        create.assert_not_called()

    def test_avatar_closed_when_engine_construction_interrupted(self):
        for mode, assistant, options in (
            ("off", True, {}),
            ("manual", True, {"research_provider": "tavily"}),
            ("manual", False, {"assistant_enabled": False}),
        ):
            with self.subTest(mode=mode, assistant=assistant), tempfile.TemporaryDirectory() as directory:
                config = Settings(character_id="", workspace=Path(directory), companion_enabled=True,
                                  assistant_enabled=assistant, web_search_mode=mode, search_provider="tavily")
                feed = Mock()
                with patch("sys.argv", ["satou", "--voice", "--avatar", "--character", "capri"]), \
                     patch("satou.cli.Settings", return_value=config), \
                     patch("satou.cli.Assistant"), \
                     patch("satou.desktop_bridge.voice_feed.VisualVoiceFeed.launch", return_value=feed) as launch, \
                     patch("satou.voice.engine.VoiceEngine", side_effect=KeyboardInterrupt), \
                     redirect_stdout(io.StringIO()) as out:
                    main()
                launch.assert_called_once_with(character_id="capri", **options)
                feed.close.assert_called_once_with()
                self.assertIn("Startup voice/avatar dibatalkan", out.getvalue())

    def test_avatar_closed_after_interrupted_run(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Settings(character_id="", workspace=Path(directory))
            feed = Mock()
            engine = Mock()
            engine.run.side_effect = KeyboardInterrupt
            with patch("sys.argv", ["satou", "--voice", "--avatar"]), \
                 patch("satou.cli.Settings", return_value=config), \
                 patch("satou.cli.Assistant"), \
                 patch("satou.desktop_bridge.voice_feed.VisualVoiceFeed.launch", return_value=feed), \
                 patch("satou.voice.engine.VoiceEngine", return_value=engine), \
                 redirect_stdout(io.StringIO()):
                main()
            engine.run.assert_called_once_with()
            feed.close.assert_called_once_with()

    def test_interrupted_warmup_closes_voice_workers(self):
        engine = VoiceEngine(SimpleNamespace(settings=SimpleNamespace(tts_backend="supertonic")))
        keyboard = Mock()
        with patch.dict("sys.modules", {"pynput": SimpleNamespace(keyboard=keyboard)}), \
             patch.object(engine, "warmup", side_effect=KeyboardInterrupt), \
             patch("satou.voice.supertonic_backend.WORKER.close") as close, \
             redirect_stdout(io.StringIO()) as out:
            engine.run()
        keyboard.Listener.assert_not_called()
        close.assert_called_once_with()
        self.assertTrue(engine._cancel.is_set())
        self.assertTrue(engine._confirmation_cancel.is_set())
        self.assertIn("Startup dibatalkan", out.getvalue())


if __name__ == "__main__":
    unittest.main()
