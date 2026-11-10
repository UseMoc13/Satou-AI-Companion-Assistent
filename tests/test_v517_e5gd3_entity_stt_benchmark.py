"""E5g-d3: offline unit/regression tests for candidate-only entity review
and same-audio, opt-in, no-download local Whisper benchmark.
"""
from __future__ import annotations

from contextlib import redirect_stdout, redirect_stderr
import io
from pathlib import Path
import sys
import tempfile
import unittest
import wave
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from satou.voice.entity_review import entity_review_reason
from satou.voice.stt_benchmark import (
    BenchmarkArm, BASE_PROMPT, MAX_PROMPT_CHARS,
    candidate_prompt, contains_entity, load_pcm_wav, main, make_arms,
    parse_candidate_terms, record_pcm, run_arms,
    word_error_rate,
)
from satou.voice.engine import VoiceEngine, VoicePhase


def make_engine(*, review=False, confirmation=True):
    settings = SimpleNamespace(
        name="Satou", profile=False,
        stt_phrase_correction=False,
        voice_confirmation=confirmation,
        voice_review_all=False,
        voice_confirm_logprob=-0.85,
        stt_selective_review_enabled=False,
        stt_entity_review_enabled=review,
        voice_typed_correction_enabled=True,
        voice_spoken_confirmation=False,
        tts_backend="windows", piper_model="",
        llm_streaming=False,
    )
    assistant = SimpleNamespace(
        settings=settings, reply=Mock(return_value=("OK", "chat")),
    )
    engine = VoiceEngine(assistant)
    engine.phase = VoicePhase.PROCESSING
    return engine, assistant


class EntityReviewTests(unittest.TestCase):
    def test_observed_arknight_only_with_game_context(self):
        self.assertEqual(entity_review_reason(
            "Apakah kamu tahu game arknight?"), "possible_game_title")
        self.assertEqual(entity_review_reason(
            "Apa pendapat tentang Arc Knight game?"), "possible_game_title")
        self.assertIsNone(entity_review_reason("Proyek Ark Knight baru."))

    def test_observed_blas_blue_and_blas_buk(self):
        for sample in (
            "Siapa pengembang seri game Blas Blue?",
            "Apakah kamu tahu seri game Blas buk?",
            "Game Blast Blue keren?",
        ):
            with self.subTest(sample=sample):
                self.assertEqual(entity_review_reason(sample), "possible_game_title")

    def test_hollow_night_near_miss_but_correct_title_unaffected(self):
        self.assertEqual(entity_review_reason(
            "Apakah kamu tahu Hollow Night?"), "possible_hollow_title")
        self.assertIsNone(entity_review_reason(
            "Apakah kamu tahu game Hollow Knight?"))

    def test_database_mishearing_prompts_review_not_rewrite(self):
        self.assertEqual(entity_review_reason(
            "Bagaimana cara membuat database post 3 SKL?"
        ), "possible_database_term")
        self.assertEqual(entity_review_reason(
            "Buat database Post-Create SKL"
        ), "possible_database_term")
        self.assertIsNone(entity_review_reason(
            "Cara membuat database PostgreSQL?"
        ))

    def test_legitimate_unknown_names_and_normal_utterances_pass(self):
        for sample in (
            "Halo!", "Apakah kamu tahu game ZELE?",
            "Apakah kamu tahu game Celeste?", "Jelaskan game Arknights.",
            "Apakah Arknight nama aplikasi baru?", "Apa itu post 3 SKL?",
            "Apa perbedaan Python dan JavaScript?", "Apa itu BlazBlue?",
        ):
            with self.subTest(sample=sample):
                self.assertIsNone(entity_review_reason(sample))

    def test_new_owner_samples_only_hold_with_game_context(self):
        for sample in (
            "Apa itu game art kenai?",
            "Apakah kamu tahu game bless Blue?",
            "Apa kamu tahu game holonai?",
        ):
            with self.subTest(sample=sample):
                self.assertEqual(entity_review_reason(sample), "possible_game_title")
        # Novel words without a game anchor must not become guessed aliases.
        self.assertIsNone(entity_review_reason("Apakah kamu tahu tentang arkenek?"))
        self.assertIsNone(entity_review_reason("Nama orang Holonai"))
        self.assertIsNone(entity_review_reason("Apa itu aplikasi bless Blue?"))

    def test_nontext_and_overlong_never_trigger(self):
        for sample in (None, 1, True, ["game arknight"], "", "x" * 501):
            self.assertIsNone(entity_review_reason(sample))

    def test_entity_review_does_not_rewrite_or_call_model_before_confirm(self):
        engine, assistant = make_engine(review=True)
        raw = "Apakah kamu tahu game Arknight?"
        engine._transcribe = Mock(return_value=raw)
        engine._last_stt_score = -0.30
        with redirect_stdout(io.StringIO()):
            engine._process_turn(b"mock", engine._cancel)
        seen = []
        while not engine.events.empty():
            seen.append(engine.events.get_nowait())
        self.assertEqual(seen[0], ("confirm_required", raw))
        assistant.reply.assert_not_called()

    def test_optout_retains_uninterrupted_high_score_path(self):
        e, ai = make_engine(review=False)
        e._transcribe = Mock(return_value="Apakah kamu tahu game Arknight?")
        e._last_stt_score = -0.30
        with patch.object(e, "_speak"), redirect_stdout(io.StringIO()):
            e._process_turn(b"mock", e._cancel)
        ai.reply.assert_called_once_with("Apakah kamu tahu game Arknight?")

    def test_confirmation_disabled_never_forces_review(self):
        e, ai = make_engine(review=True, confirmation=False)
        e._transcribe = Mock(return_value="Apakah kamu tahu game Arknight?")
        e._last_stt_score = -0.30
        with patch.object(e, "_speak"), redirect_stdout(io.StringIO()):
            e._process_turn(b"mock", e._cancel)
        ai.reply.assert_called_once()

    def test_f7_accepted_literal_once_and_no_lexicon(self):
        e, ai = make_engine(review=True)
        with patch.object(e, "_speak"), redirect_stdout(io.StringIO()):
            e._handle("confirm_required", "Game Blas buk?")
            e._handle("f7")
            e._handle("typed_correction", "Apakah kamu tahu game BlazBlue?")
            e._worker.join(timeout=2.0)
        ai.reply.assert_called_once_with("Apakah kamu tahu game BlazBlue?")
        self.assertEqual(e.phase, VoicePhase.PROCESSING)

    def test_esc_discards_untrusted_entity_question(self):
        e, ai = make_engine(review=True)
        with redirect_stdout(io.StringIO()):
            e._handle("confirm_required", "Game Blas buk?")
            e._handle("esc")
        ai.reply.assert_not_called()
        self.assertIsNone(e._pending_transcript)


class BenchmarkAlgorithmsTests(unittest.TestCase):
    def test_explicit_terms_are_bounded_and_safe(self):
        self.assertEqual(parse_candidate_terms("Arknights, BlazBlue"),
                         ("Arknights", "BlazBlue"))
        for invalid in (
            "Arknights\nBlazBlue", "Arknights; shell",
            "Arknights,,BlazBlue", "A," * 7 + "B",
            "Arknights, arknights", "X" * 41, "C:\\Users\\abc",
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                parse_candidate_terms(invalid)

    def test_arms_use_same_base_and_distinct_contexts(self):
        arms = make_arms(BASE_PROMPT, "games", ("Arknights", "BlazBlue"))
        self.assertEqual([x.label for x in arms],
                         ["baseline", "topic", "candidate"])
        self.assertEqual(arms[0].prompt, BASE_PROMPT)
        self.assertIn("Hollow Knight", arms[1].prompt)
        self.assertIn("Arknights", arms[2].prompt)
        self.assertNotIn("Arknights", arms[0].prompt)

    def test_manual_candidate_only_two_arms(self):
        arms = make_arms(BASE_PROMPT, "none", ("Arknights",))
        self.assertEqual([x.label for x in arms], ["baseline", "candidate"])

    def test_identical_missing_or_oversized_arms_fail_closed(self):
        for topic, terms in (("none", ()), ("bad-topic", ())):
            with self.subTest(topic=topic), self.assertRaises(ValueError):
                make_arms(BASE_PROMPT, topic, terms)
        with self.assertRaises(ValueError):
            candidate_prompt("x" * MAX_PROMPT_CHARS, ("Arknights",))
        with self.assertRaises(ValueError):
            make_arms("x" * 241, "games", ())

    def test_lexical_wer_counts_edits_without_inventing_accuracy(self):
        self.assertEqual(word_error_rate("Apa itu JavaScript?", "Apa itu JavaScript!"), 0.0)
        self.assertAlmostEqual(word_error_rate(
            "Apa itu game Arknights?", "Apa itu game Arknight?"
        ), 0.25)
        with self.assertRaises(ValueError):
            word_error_rate("", "halo")

    def test_entity_exact_match_uses_token_boundaries(self):
        self.assertTrue(contains_entity("Game Arknights!", "Arknights"))
        self.assertFalse(contains_entity("Game Arknight", "Arknights"))
        self.assertFalse(contains_entity("JavaScript", "Java"))

    def test_one_identical_waveform_all_arms_and_same_decode_settings(self):
        captured = []
        audio = np.zeros(8000, dtype=np.float32)
        names = ["Game Arknight", "Game Arknights", "Game Arknights"]
        class FakeWhisper:
            def transcribe(self, waveform, **kwargs):
                captured.append((waveform, kwargs))
                return iter([SimpleNamespace(
                    text=names[len(captured) - 1], avg_logprob=-0.50
                )]), None
        arms = make_arms(BASE_PROMPT, "games", ("Arknights",))
        results = run_arms(
            FakeWhisper(), audio, arms,
            reference="Game Arknights", entity="Arknights",
        )
        self.assertEqual(len(results), 3)
        self.assertEqual([r.entity_present for r in results],
                         [False, True, True])
        self.assertEqual([r.wer for r in results], [0.5, 0.0, 0.0])
        for (passed, kwargs), arm in zip(captured, arms):
            self.assertIs(passed, audio)
            self.assertEqual(kwargs["initial_prompt"], arm.prompt)
            self.assertEqual(kwargs["language"], "id")
            self.assertTrue(kwargs["vad_filter"])
            self.assertEqual(kwargs["beam_size"], 5)
            self.assertFalse(kwargs["condition_on_previous_text"])

    def test_record_requires_explicit_and_has_no_file_write(self):
        fake_sd = SimpleNamespace(
            rec=Mock(return_value=np.zeros((16000, 1), dtype=np.int16)),
            wait=Mock(),
        )
        with patch.dict(sys.modules, {"sounddevice": fake_sd}), redirect_stdout(io.StringIO()):
            data = record_pcm(1)
        self.assertEqual(len(data), 32000)
        fake_sd.rec.assert_called_once_with(
            16000, samplerate=16000, channels=1, dtype="int16"
        )
        fake_sd.wait.assert_called_once()
        for duration in (0, 16, True):
            with self.assertRaises(ValueError):
                record_pcm(duration)

    def test_wav_validation_rejects_stereo_and_oversize(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.wav"
            with wave.open(str(path), "wb") as w:
                w.setnchannels(2)
                w.setsampwidth(2)
                w.setframerate(16000)
                w.writeframes(b"\0" * 32000)
            with self.assertRaises(ValueError):
                load_pcm_wav(path)
            with self.assertRaises(ValueError):
                load_pcm_wav(Path(tmp) / "missing.wav")

    def test_wav_validation_read_one_short_pcm(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "valid.wav"
            expected = b"\xe8\x03" * 16000
            with wave.open(str(path), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(16000)
                w.writeframes(expected)
            self.assertEqual(load_pcm_wav(path), expected)

    def test_invalid_cli_arguments_rejected_before_mic_model(self):
        bad_args = [
            ["--record-seconds", "16"],
            ["--record-seconds", "2", "--topic", "none"],
            ["--record-seconds", "3", "--terms", "bad;term"],
            ["--record-seconds", "3", "--beam", "99"],
        ]
        for argv in bad_args:
            with self.subTest(argv=argv), patch(
                "satou.voice.stt_benchmark.record_pcm"
            ) as rec, redirect_stderr(io.StringIO()):
                self.assertEqual(main(argv), 2)
                rec.assert_not_called()

    def test_mock_cli_never_downloads_and_does_not_save_audio(self):
        constructed = []
        class FakeWhisper:
            def __init__(self, *args, **kwargs):
                constructed.append(kwargs)
            def transcribe(self, waveform, **kwargs):
                return iter([SimpleNamespace(
                    text="Apakah kamu tahu game Arknights?",
                    avg_logprob=-0.5,
                )]), None
        fake_fw = SimpleNamespace(WhisperModel=FakeWhisper)
        with patch(
            "satou.voice.stt_benchmark.record_pcm",
            return_value=b"\xe8\x03" * 16000
        ), patch.dict(sys.modules, {"faster_whisper": fake_fw}), redirect_stdout(io.StringIO()) as out:
            code = main([
                "--record-seconds", "1", "--topic", "games",
                "--terms", "Arknights, BlazBlue",
                "--reference", "Apakah kamu tahu game Arknights?",
                "--entity", "Arknights",
            ])
        self.assertEqual(code, 0)
        self.assertEqual(len(constructed), 1)
        self.assertIs(constructed[0]["local_files_only"], True)
        self.assertEqual(out.getvalue().count("Teks STT:"), 3)
        self.assertIn("WER leksikal", out.getvalue())

    def test_manual_capture_can_match_voice_microphone_selection(self):
        fake_sd = SimpleNamespace(
            rec=Mock(return_value=np.zeros((16000, 1), dtype=np.int16)),
            wait=Mock(),
        )
        with patch.dict(sys.modules, {"sounddevice": fake_sd}), redirect_stdout(io.StringIO()):
            payload = record_pcm(1, "2")
        self.assertEqual(len(payload), 32000)
        fake_sd.rec.assert_called_once_with(
            16000, samplerate=16000, channels=1, dtype="int16", device=2
        )
        fake_sd.wait.assert_called_once()

    def test_manual_no_vad_uses_identical_decoder_options_across_arms(self):
        seen = []
        class FakeWhisper:
            def __init__(self, *args, **kwargs):
                self.local_only = kwargs["local_files_only"]
            def transcribe(self, waveform, **kwargs):
                seen.append((waveform, kwargs))
                return iter([SimpleNamespace(text="Arknights", avg_logprob=-0.4)]), None
        with patch("satou.voice.stt_benchmark.record_pcm",
                   return_value=b"\\xe8\\x03" * 16000), patch.dict(
                       sys.modules,
                       {"faster_whisper": SimpleNamespace(WhisperModel=FakeWhisper)}
                   ), redirect_stdout(io.StringIO()) as output:
            status = main(["--record-seconds", "1", "--topic", "games",
                           "--terms", "Arknights", "--disable-vad"])
        self.assertEqual(status, 0)
        self.assertEqual(len(seen), 3)
        self.assertTrue(all(kwargs["vad_filter"] is False for _, kwargs in seen))
        self.assertTrue(all(item is seen[0][0] for item, _ in seen))
        self.assertIn("VAD: nonaktif (diagnostik)", output.getvalue())

    def test_all_empty_transcriptions_return_invalid_comparison_status(self):
        class EmptyWhisper:
            def __init__(self, *args, **kwargs):
                self.local_only = kwargs["local_files_only"]
            def transcribe(self, waveform, **kwargs):
                return iter([]), None
        with patch("satou.voice.stt_benchmark.record_pcm",
                   return_value=b"\\xe8\\x03" * 16000), patch.dict(
                       sys.modules,
                       {"faster_whisper": SimpleNamespace(WhisperModel=EmptyWhisper)}
                   ), redirect_stdout(io.StringIO()) as output:
            status = main(["--record-seconds", "1", "--topic", "games",
                           "--terms", "Arknights", "--reference", "Arknights"])
        self.assertEqual(status, 3)
        self.assertIn("TIDAK VALID", output.getvalue())
        self.assertIn("semua transkripsi kosong", output.getvalue())

    def test_cli_explicit_mic_is_used_without_saving_audio(self):
        class FakeWhisper:
            def __init__(self, *args, **kwargs):
                pass
            def transcribe(self, waveform, **kwargs):
                return iter([SimpleNamespace(text="Halo", avg_logprob=-0.5)]), None
        with patch("satou.voice.stt_benchmark.record_pcm",
                   return_value=b"\\xe8\\x03" * 16000) as record, patch.dict(
                       sys.modules,
                       {"faster_whisper": SimpleNamespace(WhisperModel=FakeWhisper)}
                   ), redirect_stdout(io.StringIO()):
            status = main(["--record-seconds", "1", "--topic", "games",
                           "--mic-device", "3"])
        self.assertEqual(status, 0)
        record.assert_called_once_with(1, "3")

    def test_reference_is_optional_no_fabricated_accuracy_metrics(self):
        class FakeWhisper:
            def transcribe(self, waveform, **kwargs):
                return iter([SimpleNamespace(text="Arknights", avg_logprob=-0.5)]), None
        results = run_arms(
            FakeWhisper(), np.zeros(1000, dtype=np.float32),
            (BenchmarkArm("baseline", "Satou"), BenchmarkArm("topic", "Games")),
        )
        self.assertTrue(all(r.wer is None for r in results))
        self.assertTrue(all(r.entity_present is None for r in results))


if __name__ == "__main__":
    unittest.main()
