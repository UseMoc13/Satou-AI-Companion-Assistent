"""Offline tests for voice warmup and the Ollama preload request."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.voice.engine import VoiceEngine
from satou.providers.ollama import Ollama


class WarmupTests(unittest.TestCase):
    def test_preload_payload(self):
        model = Ollama("http://127.0.0.1:11434")
        with patch.object(model, "_post", return_value={"load_duration": 100}) as request:
            result = model.preload("qwen3.5:2b", "30m", num_ctx=4096)
        self.assertEqual(result["load_duration"], 100)
        request.assert_called_once_with(
            "/api/generate",
            {"model": "qwen3.5:2b", "stream": False, "keep_alive": "30m",
             "options": {"num_ctx": 4096}},
        )

    def test_warmup_off_is_noop(self):
        config = SimpleNamespace(warmup_voice=False)
        ai = SimpleNamespace(settings=config)
        engine = VoiceEngine(ai)
        engine.warmup()
        self.assertIsNone(engine._model)

    def test_warmup_ollama_failure_does_not_crash(self):
        config = SimpleNamespace(
            warmup_voice=True,
            chat_model="qwen3.5:2b",
            keep_alive="30m",
            num_ctx=4096,
            stt_model="base",
            stt_device="cpu",
            stt_compute="int8",
            profile=False,
            tts_backend="windows",
            piper_model="",
        )
        provider = SimpleNamespace(preload=lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError("offline")))
        ai = SimpleNamespace(settings=config, local=provider)
        engine = VoiceEngine(ai)
        # Whisper absent in the test environment? Warmup catches import/load
        # failures; patch the import to avoid loading real models.
        with patch.dict("sys.modules", {"faster_whisper": None}):
            engine.warmup()
        self.assertIsNone(engine._model)


if __name__ == "__main__":
    unittest.main()
