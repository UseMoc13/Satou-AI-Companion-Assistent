"""E5g-b voice quality: rate semantics & opt-in local English phrase routing.

Entirely offline: no Piper model download, speaker, cloud, Ollama, mic,
background event, personal transcript, or persistent user data.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
import tempfile
import threading
import unittest
import wave

from satou.voice.phrase_language import speech_phrase_language
from satou.voice.phrase_voice import (
    PhrasePiperVoice, english_model_ready, routed_piper_engine,
)
from satou.voice.live_stream import speak_token_stream
from satou.voice.piper_backend import PiperEngine


class FakeSynth:
    def __init__(self, *, fail_load=False):
        self.loads = []
        self.calls = []
        self.fail_load = fail_load

    def load(self, model):
        self.loads.append(str(model))
        if self.fail_load:
            raise RuntimeError("model path should not appear in output")
        return 0.01

    def synthesize(self, text, path, cancel, speed=1.0):
        self.calls.append((text, speed))
        with wave.open(str(path), "wb") as writer:
            writer.setnchannels(1)
            writer.setsampwidth(2)
            writer.setframerate(22050)
            writer.writeframes(b"\x00\x00" * 90)
        return 0.01


def config(**kwargs):
    return SimpleNamespace(**{
        "piper_english_enabled": False, "piper_english_model": "",
        "piper_speed": 1.0, "tts_chunk_chars": 145, "profile": False,
        **kwargs,
    })


def make_model(root):
    model = Path(root) / "en_test.onnx"
    model.write_bytes(b"mock model file, never loaded")
    Path(str(model) + ".json").write_text("{}", encoding="utf-8")
    return model


class LanguageTests(unittest.TestCase):
    def test_short_technical_names_are_not_english_sentences(self):
        for phrase in ("Python", "JavaScript", "Python Java", "Ollama", "AI"):
            with self.subTest(phrase=phrase):
                self.assertEqual(speech_phrase_language(phrase), "id")

    def test_indonesian_sentence_with_technical_terms_stays_id(self):
        for phrase in (
            "Python dan Java lebih mudah dipahami.",
            "Framework ini dapat digunakan untuk web.",
            "Apa perbedaan Java dengan JavaScript?",
            "Python dikenal karena sintaksnya sederhana.",
            "Bahasa programming ini juga digunakan di Windows.",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(speech_phrase_language(phrase), "id")

    def test_clear_english_sentence_selects_english(self):
        for phrase in (
            "Hello, how are you?",
            "Python is a programming language.",
            "JavaScript is different from Java.",
            "Please explain the difference between Python and Java.",
            "I love Python.",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(speech_phrase_language(phrase), "en")

    def test_ambiguous_or_other_language_keeps_primary(self):
        for phrase in (
            "", "bonjour monde", "hola mundo", "Python is Java",
            "JavaScript!",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(speech_phrase_language(phrase), "id")

    def test_invalid_or_unbounded_input_stays_primary(self):
        self.assertEqual(speech_phrase_language(None), "id")
        self.assertEqual(speech_phrase_language(True), "id")
        self.assertEqual(speech_phrase_language("x" * 1001), "id")


class LocalVoiceTests(unittest.TestCase):
    def test_default_off_never_checks_path_or_loads_english(self):
        settings = config(piper_english_model="unused.onnx")
        primary = FakeSynth()
        with patch.object(PiperEngine, "validate_model") as validate:
            self.assertIs(routed_piper_engine(settings, primary=primary),
                          primary)
        validate.assert_not_called()

    def test_requires_separate_opt_in_and_existing_local_files(self):
        with tempfile.TemporaryDirectory() as d:
            model = make_model(d)
            self.assertFalse(english_model_ready(config(piper_english_model=str(model))))
            self.assertTrue(english_model_ready(config(
                piper_english_enabled=True, piper_english_model=str(model))))
            self.assertFalse(english_model_ready(config(
                piper_english_enabled=True,
                piper_english_model=str(model) + "_missing")))

    def test_missing_english_model_fails_open_to_original_piper(self):
        primary = FakeSynth()
        settings = config(
            piper_english_enabled=True, piper_english_model="no_voice_here.onnx"
        )
        self.assertIs(routed_piper_engine(settings, primary=primary), primary)

    def test_en_phrase_only_secondary_is_loaded_on_demand(self):
        with tempfile.TemporaryDirectory() as d:
            primary, english = FakeSynth(), FakeSynth()
            route = PhrasePiperVoice(primary, make_model(d), secondary=english)
            audio = Path(d) / "one.wav"
            self.assertFalse(english.loads)
            route.synthesize("Halo, kamu suka Python dan Java?", audio,
                             threading.Event(), speed=0.9)
            self.assertFalse(english.loads)
            self.assertEqual(len(primary.calls), 1)
            route.synthesize("Python is a programming language.", audio,
                             threading.Event(), speed=0.9)
            self.assertEqual(len(english.loads), 1)
            self.assertEqual(english.calls[-1],
                             ("Python is a programming language.", 0.9))
            self.assertEqual(len(primary.calls), 1)

    def test_unusable_secondary_does_not_interrupt_indonesian(self):
        with tempfile.TemporaryDirectory() as d:
            primary, english = FakeSynth(), FakeSynth(fail_load=True)
            route = PhrasePiperVoice(primary, make_model(d), secondary=english)
            audio = Path(d) / "fallback.wav"
            route.synthesize("Hello, how are you?", audio,
                             threading.Event(), speed=0.85)
            route.synthesize("Please explain the difference between Java and Python.",
                             audio, threading.Event(), speed=0.85)
            self.assertEqual(len(english.loads), 1)
            self.assertEqual(len(primary.calls), 2)
            self.assertEqual(primary.calls[0][1], 0.85)

    def test_cancel_does_not_load_english_or_synthesize(self):
        primary, english = FakeSynth(), FakeSynth()
        route = PhrasePiperVoice(primary, "unused.onnx", secondary=english)
        cancel = threading.Event()
        cancel.set()
        self.assertEqual(route.synthesize("Hello, how are you?",
                                          Path("unused.wav"), cancel), 0)
        self.assertEqual(english.loads, [])
        self.assertEqual(primary.calls, [])

    def test_language_router_has_no_network_or_model_download(self):
        with tempfile.TemporaryDirectory() as d:
            primary = FakeSynth()
            model = make_model(d)
            settings = config(
                piper_english_enabled=True, piper_english_model=str(model))
            with patch("satou.voice.phrase_voice.PiperEngine") as cls:
                cls.validate_model.return_value = model
                alt = FakeSynth()
                cls.return_value = alt
                routed = routed_piper_engine(settings, primary=primary)
                self.assertFalse(alt.loads)
                routed.synthesize("Halo, saya Satou dan Python.",
                                  Path(d) / "out.wav", threading.Event())
                self.assertFalse(alt.loads)
            self.assertEqual(primary.calls[0][0],
                             "Halo, saya Satou dan Python.")

    def test_streamed_english_and_indonesian_chunks_use_distinct_voices(self):
        with tempfile.TemporaryDirectory() as d:
            primary, english = FakeSynth(), FakeSynth()
            route = PhrasePiperVoice(primary, make_model(d), secondary=english)
            callbacks = []
            def player(path, cancel, on_speaking):
                if on_speaking:
                    on_speaking()
                    callbacks.append(True)
                self.assertTrue(path.is_file())
                return 0.01
            settings = config(piper_speed=0.9, tts_chunk_chars=100)
            result = speak_token_stream(
                iter(["Halo, kita membahas Python dan Java. ",
                      "Please explain the difference between Python and Java."]),
                settings, threading.Event(), engine=route, player=player,
            )
            self.assertTrue(result["complete"])
            self.assertEqual(result["chunks"], 2)
            self.assertEqual(len(primary.calls), 1)
            self.assertEqual(len(english.calls), 1)
            self.assertEqual(len(callbacks), 1)
            self.assertEqual(english.calls[0][1], 0.9)

    def test_speed_below_one_is_forwarded_as_piper_length_scale(self):
        with tempfile.TemporaryDirectory() as d:
            path = make_model(d)
            from types import SimpleNamespace as NS
            class FakeVoice:
                @classmethod
                def load(cls, path, use_cuda=False):
                    return cls()
                def synthesize_wav(self, text, writer, syn_config=None):
                    self_scale.append(syn_config.length_scale)
                    writer.setnchannels(1)
                    writer.setsampwidth(2)
                    writer.setframerate(22050)
                    writer.writeframes(b"\x00\x00" * 50)
            class FakeConfig:
                def __init__(self, length_scale):
                    self.length_scale = length_scale
            self_scale = []
            with patch.dict("sys.modules", {
                "piper": NS(PiperVoice=FakeVoice, SynthesisConfig=FakeConfig)
            }):
                engine = PiperEngine()
                engine.load(path)
                engine.synthesize("Halo", Path(d) / "sample.wav",
                                  threading.Event(), speed=0.9)
            self.assertEqual(self_scale, [0.9])


if __name__ == "__main__":
    unittest.main()
