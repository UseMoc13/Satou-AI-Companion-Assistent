"""Offline contracts for Capri's optional local CUDA synthesis."""
from pathlib import Path
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from satou.core.groq_chat_gateway_h39 import _local_fallback, _local_result, state
from satou.voice.engine import VoiceEngine
from satou.voice.supertonic_backend import _Worker
from satou.voice.supertonic_worker import _load_model


class CudaModelTests(unittest.TestCase):
    def test_cpu_uses_existing_helper_without_importing_cuda(self):
        helper = SimpleNamespace(load_text_to_speech=Mock())
        with patch.dict("sys.modules", {"helper": helper, "onnxruntime": None}):
            result = _load_model(Path("onnx"), "cpu")
        self.assertIs(result, helper.load_text_to_speech.return_value)
        helper.load_text_to_speech.assert_called_once_with("onnx", use_gpu=False)

    def test_cuda_requires_every_session_to_initialize_provider(self):
        cuda = "CUDAExecutionProvider"
        sessions = [Mock(get_providers=Mock(return_value=[cuda, "CPUExecutionProvider"]))
                    for _ in range(4)]
        helper = SimpleNamespace(load_onnx_all=Mock(return_value=sessions),
                                 load_cfgs=Mock(), load_text_processor=Mock(),
                                 TextToSpeech=Mock())
        ort = SimpleNamespace(SessionOptions=Mock(), get_available_providers=Mock(return_value=[cuda]))
        with patch.dict("sys.modules", {"helper": helper, "onnxruntime": ort}):
            self.assertIs(_load_model(Path("onnx"), "cuda"), helper.TextToSpeech.return_value)
            helper.load_onnx_all.assert_called_once_with(
                "onnx", ort.SessionOptions.return_value, [cuda, "CPUExecutionProvider"])
            sessions[-1].get_providers.return_value = ["CPUExecutionProvider"]
            with self.assertRaisesRegex(RuntimeError, "every Supertonic session"):
                _load_model(Path("onnx"), "cuda")
            ort.get_available_providers.return_value = ["CPUExecutionProvider"]
            with self.assertRaisesRegex(RuntimeError, "unavailable"):
                _load_model(Path("onnx"), "cuda")
        helper.TextToSpeech.assert_called_once()


class CudaWorkerTests(unittest.TestCase):
    def test_cuda_failure_retries_cpu_and_cools_down(self):
        worker = _Worker()
        settings = SimpleNamespace(supertonic_timeout=90, supertonic_cuda_python="gpu",
                                   supertonic_use_cuda=True)
        with patch.object(worker, "_synthesize_once", side_effect=[OSError(), True, True]) as attempt:
            for _ in range(2):
                self.assertTrue(worker.synthesize("tes", "id", Path("reply.wav"), settings, Event()))
        self.assertEqual([call.kwargs.get("device", "cpu") for call in attempt.call_args_list],
                         ["cuda", "cpu", "cpu"])
        self.assertEqual([call.args[-1] for call in attempt.call_args_list], [20, 90, 90])

    def test_cancellation_does_not_retry_cpu(self):
        worker = _Worker()
        cancel = Event()

        def fail_on_cancel(*args, **kwargs):
            cancel.set()
            raise RuntimeError("cancelled")

        settings = SimpleNamespace(supertonic_cuda_python="gpu", supertonic_use_cuda=True)
        with patch.object(worker, "_synthesize_once", side_effect=fail_on_cancel) as attempt:
            self.assertFalse(worker.synthesize("tes", "id", Path("reply.wav"), settings, cancel))
        attempt.assert_called_once()

    def test_release_only_stops_cuda_worker(self):
        worker = _Worker()
        with patch.object(worker, "_stop", return_value=True) as stop:
            worker._device = "cpu"
            worker.release_cuda()
            stop.assert_not_called()
            worker._device = "cuda"
            worker.release_cuda()
            stop.assert_called_once()


class CudaRouteTests(unittest.TestCase):
    def test_only_groq_capri_supertonic_reply_requests_cuda(self):
        for character, reply_backend, tts_backend, python, expected in (
            ("capri", "groq", "supertonic", "gpu", True),
            ("capri", "qwen-local-cooldown", "supertonic", "gpu", False),
            ("capri", "groq", "supertonic", "", False),
            ("satou", "groq", "supertonic", "gpu", False),
            ("capri", "groq", "piper", "gpu", False),
        ):
            with self.subTest(character=character, reply_backend=reply_backend, tts_backend=tts_backend):
                engine = VoiceEngine.__new__(VoiceEngine)
                engine.settings = SimpleNamespace(
                    character_id=character, tts_backend=tts_backend, supertonic_cuda_python=python)
                engine._speak = Mock()
                engine._speak_gui_answer(
                    "chat-test", "Jawaban uji.", Event(), None,
                    reply_backend=reply_backend, force_full=True)
                settings = engine._speak.call_args.kwargs.get("settings_override", engine.settings)
                self.assertEqual(getattr(settings, "supertonic_use_cuda", False), expected)
                self.assertFalse(hasattr(engine.settings, "supertonic_use_cuda"))

    def test_managed_qwen_releases_cuda_before_inference(self):
        calls = Mock()
        ai = SimpleNamespace(
            settings=SimpleNamespace(character_id="capri", supertonic_cuda_python="gpu"),
            local=SimpleNamespace(base_url="http://127.0.0.1:11434", chat=calls.chat))
        calls.chat.return_value = "Jawaban lokal."
        with patch("satou.voice.supertonic_backend.WORKER.release_cuda", calls.release):
            self.assertEqual(_local_fallback(ai, "Halo.", cancel=Event()), "Jawaban lokal.")
        self.assertEqual([call[0] for call in calls.mock_calls], ["release", "chat"])

    def test_cooldown_diagnostic_uses_fixed_reason(self):
        ai = SimpleNamespace(settings=SimpleNamespace(profile=True))
        for cause, expected in (("rate_limited", "rate_limited"), ("private prompt", "unknown")):
            state(ai).last_failure = cause
            with (patch("satou.core.groq_chat_gateway_h39._local_fallback", return_value="lokal"),
                  patch("builtins.print") as log):
                self.assertEqual(_local_result(ai, "tes", "qwen-local-cooldown"),
                                 ("lokal", "qwen-local-cooldown"))
            log.assert_called_once_with(f"[Groq] Qwen cooldown; preceding failure={expected}")
