"""S10.5-D1: fake WAVs and fake Whisper; no hardware, network or tool calls."""
from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
import wave
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from scripts.benchmark_stt_audio_s10_5 import (
    SCHEMA, evaluate_profiles, load_audio_manifest, initialize_single_manifest,
    append_audio_sample, main,
)
from satou.tools.registry import SafeToolRegistry


class LocalSttAudioBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.audio = self.root / "mic01.wav"
        with wave.open(str(self.audio), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(16000)
            wav.writeframes(b"\x00\x00" * 16000)
        self.manifest = self.root / "manifest.json"
        self.rows = [{
            "id": "mic-01", "language": "id",
            "reference": "Cari teks Error di layar", "audio": self.audio.name,
        }]
        self.write_manifest(self.rows)

    def write_manifest(self, rows):
        self.manifest.write_text(json.dumps({
            "schema": SCHEMA, "samples": rows,
        }, ensure_ascii=False), encoding="utf-8")

    def test_load_audio_manifest_requires_real_pcm16_wav(self):
        data = load_audio_manifest(self.manifest)
        self.assertEqual(len(data), 1)
        self.assertAlmostEqual(data[0]["_duration"], 1, places=2)
        self.assertTrue(os.path.samefile(data[0]["_wav"], self.audio))

    def test_windows_powershell_utf8_bom_manifest_is_accepted(self):
        data = self.manifest.read_text(encoding="utf-8")
        self.manifest.write_text(data, encoding="utf-8-sig")
        self.assertEqual(len(load_audio_manifest(self.manifest)), 1)

    def test_append_wav_adds_one_validated_sample_and_preserves_existing(self):
        second = self.root / "mic02.wav"
        with wave.open(str(second), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(16000)
            wav.writeframes(b"\x00\x00" * 16000)
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([
                "--manifest", str(self.manifest), "--add-sample",
                "--id", "mic-02", "--audio", "mic02.wav",
                "--language", "en", "--reference", "Find text Save on screen",
            ]), 0)
        self.assertNotIn("Find text", output.getvalue())
        rows = load_audio_manifest(self.manifest)
        self.assertEqual([r["id"] for r in rows], ["mic-01", "mic-02"])
        self.assertEqual(rows[0]["reference"], "Cari teks Error di layar")
        self.assertEqual(rows[1]["language"], "en")
        before = self.manifest.read_bytes()
        for supplied_id, audio in (("mic-02", "mic02.wav"),
                                  ("mic-03", "mic02.wav"),
                                  ("mic-03", "missing.wav")):
            with self.subTest(supplied_id=supplied_id, audio=audio), \
                 redirect_stderr(io.StringIO()) as error, \
                 self.assertRaises(SystemExit) as caught:
                main([
                    "--manifest", str(self.manifest), "--add-sample",
                    "--id", supplied_id, "--audio", audio,
                    "--language", "en", "--reference", "Find text Safe",
                ])
            self.assertEqual(caught.exception.code, 2)
            self.assertEqual(self.manifest.read_bytes(), before)
            self.assertNotIn("Find text Safe", error.getvalue())
        self.assertFalse(list(self.root.glob(".satou-stt-audio-*.json")))

    def test_append_rejects_invalid_metadata_without_changing_manifest(self):
        prior = self.manifest.read_bytes()
        with self.assertRaises(ValueError):
            append_audio_sample(
                self.manifest, sample_id="../escape", audio="mic02.wav",
                language="id", reference="Sensitive testing",
            )
        self.assertEqual(self.manifest.read_bytes(), prior)

    def test_d1_manifest_initializer_uses_existing_audio_and_never_overwrites(self):
        self.manifest.unlink()
        with redirect_stdout(io.StringIO()) as output:
            rc = main([
                "--manifest", str(self.manifest),
                "--init-manifest", "--audio", "mic01.wav",
                "--language", "id",
                "--reference", "Cari teks Error di layar",
            ])
        self.assertEqual(rc, 0)
        self.assertEqual(load_audio_manifest(self.manifest)[0]["audio"], "mic01.wav")
        self.assertNotIn("Cari teks Error", output.getvalue())
        saved = self.manifest.read_bytes()
        with redirect_stderr(io.StringIO()) as error, \
             self.assertRaises(SystemExit) as raised:
            main([
                "--manifest", str(self.manifest),
                "--init-manifest", "--audio", "mic01.wav",
                "--language", "id", "--reference", "Do not overwrite",
            ])
        self.assertEqual(raised.exception.code, 2)
        self.assertEqual(saved, self.manifest.read_bytes())
        self.assertIn("tidak akan ditimpa", error.getvalue())

    def test_confusing_c2_manifest_is_identified_without_raw_transcripts(self):
        self.manifest.write_text(
            json.dumps({"schema": "satou.stt_intent_pairs.s10.5-c.v1",
                        "samples": [{"id": "c2", "reference": "secret",
                                     "hypothesis": "different"}]}),
            encoding="utf-8",
        )
        with redirect_stderr(io.StringIO()) as error, \
             self.assertRaises(SystemExit) as raised:
            main(["--manifest", str(self.manifest), "--check"])
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("S10.5-C", error.getvalue())
        self.assertIn("S10.5-D1", error.getvalue())
        self.assertNotIn("secret", error.getvalue())

    def test_unset_manifest_variable_reports_init_instructions(self):
        with redirect_stderr(io.StringIO()) as error, \
             self.assertRaises(SystemExit) as raised:
            main(["--manifest", "", "--check"])
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("--init-manifest", error.getvalue())
        self.assertNotIn("Traceback", error.getvalue())

    def test_invalid_manifest_rejects_traversal_duplicated_and_non_pcm(self):
        invalid = [
            [{**self.rows[0], "audio": "../private.wav"}],
            [{**self.rows[0], "audio": "C:\\private.wav"}],
            self.rows * 2,
            [{**self.rows[0], "language": "jp"}],
            [{**self.rows[0], "reference": ""}],
            [{**self.rows[0], "unexpected": "field"}],
        ]
        for rows in invalid:
            with self.subTest(rows=rows):
                self.write_manifest(rows)
                with self.assertRaises(ValueError):
                    load_audio_manifest(self.manifest)
        with wave.open(str(self.root / "stereo.wav"), "wb") as wav:
            wav.setnchannels(2)
            wav.setsampwidth(2)
            wav.setframerate(16000)
            wav.writeframes(b"\x00\x00\x00\x00" * 16000)
        self.write_manifest([{**self.rows[0], "audio": "stereo.wav"}])
        with self.assertRaises(ValueError):
            load_audio_manifest(self.manifest)

    def test_symlinks_disallowed(self):
        other = self.root / "linked.wav"
        try:
            other.symlink_to(self.audio)
        except OSError:
            self.skipTest("Windows symlink privileges unavailable")
        self.write_manifest([{**self.rows[0], "audio": "linked.wav"}])
        with self.assertRaises(ValueError):
            load_audio_manifest(self.manifest)

    def test_check_is_metadata_only_no_whisper_or_tool(self):
        with patch.dict("sys.modules", {"faster_whisper": None}), \
             patch.object(SafeToolRegistry, "execute") as execute, \
             redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([
                "--manifest", str(self.manifest), "--check",
            ]), 0)
        result = json.loads(output.getvalue())
        self.assertEqual(result["mode"], "metadata_only")
        self.assertEqual(result["samples"], 1)
        self.assertEqual(result["profiles"], ["auto", "fixed-id"])
        self.assertNotIn("reference", output.getvalue())
        execute.assert_not_called()

    def test_fake_model_scores_auto_vs_fixed_and_hides_text(self):
        class FakeModel:
            def __init__(self):
                self.calls = []

            def transcribe(self, filename, *, language, **kwargs):
                self.calls.append((filename, language, kwargs))
                text = ("Cari teks Error di layar" if language is None
                        else "Cari pegs error di layar")
                def segments():
                    yield SimpleNamespace(text=text)
                return segments(), SimpleNamespace(language="id")

        fake = FakeModel()
        data = load_audio_manifest(self.manifest)
        result = evaluate_profiles(data, ("auto", "fixed-id"), fake)
        self.assertEqual(result["auto"]["wer"], 0)
        self.assertGreater(result["fixed-id"]["wer"], 0)
        self.assertEqual(result["fixed-id"]["named_target_drift"], 1)
        self.assertEqual(result["fixed-id"]["clarity_review_flagged"], 1)
        self.assertEqual([x[1] for x in fake.calls], [None, "id"])
        self.assertTrue(all(call[2]["vad_filter"] is False for call in fake.calls))
        text = json.dumps(result, ensure_ascii=False)
        self.assertNotIn("Cari teks", text)
        self.assertNotIn("Cari pegs", text)
        self.assertNotIn(str(self.audio), text)

    def test_case_only_ocr_target_difference_is_not_target_drift(self):
        class FakeModel:
            def transcribe(self, filename, *, language, **kwargs):
                return iter([
                    SimpleNamespace(text="Cari text error di layar")
                ]), SimpleNamespace(language="id")

        result = evaluate_profiles(
            load_audio_manifest(self.manifest), ("fixed-id",), FakeModel()
        )["fixed-id"]
        self.assertEqual(result["wer"], 0.2)
        self.assertEqual(result["named_target_drift"], 0)
        self.assertEqual(result["intent_changes"], 0)
        self.assertEqual(result["clarity_review_flagged"], 0)

    def test_different_ocr_target_still_counts_as_real_drift(self):
        class FakeModel:
            def transcribe(self, filename, *, language, **kwargs):
                return iter([
                    SimpleNamespace(text="Cari teks Safe di layar")
                ]), SimpleNamespace(language="id")

        result = evaluate_profiles(
            load_audio_manifest(self.manifest), ("auto",), FakeModel()
        )["auto"]
        self.assertEqual(result["named_target_drift"], 1)

    def test_inspect_id_is_explicit_and_only_discloses_selected_sample(self):
        factory = Mock()
        fake_model = factory.return_value
        fake_model.transcribe.return_value = (
            iter([SimpleNamespace(text="Cari text error di layar")]),
            SimpleNamespace(language="id"),
        )
        with patch.dict("sys.modules", {
            "faster_whisper": SimpleNamespace(WhisperModel=factory)
        }), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([
                "--manifest", str(self.manifest), "--run",
                "--inspect-id", "mic-01", "--profiles", "fixed-id",
            ]), 0)
        printed = output.getvalue()
        self.assertIn("PRIVASI", printed)
        self.assertIn("Cari text error di layar", printed)
        self.assertIn("Cari teks Error di layar", printed)
        self.assertEqual(
            json.loads(printed[printed.index("{"):])["profiles"]
            ["fixed-id"]["named_target_drift"], 0,
        )

    def test_inspect_id_rejected_in_metadata_mode(self):
        with redirect_stderr(io.StringIO()) as error, \
             self.assertRaises(SystemExit) as caught:
            main([
                "--manifest", str(self.manifest), "--check",
                "--inspect-id", "mic-01",
            ])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("--run", error.getvalue())

    def test_mic02_whisper_screen_to_script_is_lost_intent_not_wrong_routed_target(self):
        """Observed Windows hypotheses must be scored as loss, never an OCR scan."""
        class FakeModel:
            def transcribe(self, filename, *, language, **kwargs):
                phrase = ("FIND TEXT ERROR ON DESCRIPT" if language == "id"
                          else "find text error on the script")
                return iter([SimpleNamespace(text=phrase)]), SimpleNamespace()

        sample = {
            **load_audio_manifest(self.manifest)[0],
            "id": "mic-02",
            "language": "en",
            "reference": "Find text errors on the screen",
        }
        data = evaluate_profiles(
            [sample], ("auto", "fixed-id", "fixed-en"), FakeModel()
        )
        for mode in ("auto", "fixed-id", "fixed-en"):
            with self.subTest(mode=mode):
                row = data[mode]
                self.assertEqual(row["intent_changes"], 1)
                self.assertEqual(row["screen_intent_lost"], 1)
                self.assertEqual(row["screen_target_changed"], 0)
                self.assertEqual(row["screen_intent_added"], 0)
                self.assertEqual(row["named_target_drift"], 1)
                self.assertEqual(row["clarity_review_flagged"], 0)
                self.assertTrue(row["issues"][0]["screen_intent_lost"])
                self.assertNotIn("script", str(row))
                self.assertNotIn("DESCRIPT", str(row))

    def test_explicit_screen_label_substitution_is_not_intent_loss(self):
        class FakeModel:
            def transcribe(self, filename, *, language, **kwargs):
                return iter([
                    SimpleNamespace(text="Find text Safe on the screen")
                ]), SimpleNamespace()

        sample = {
            **load_audio_manifest(self.manifest)[0],
            "reference": "Find text Save on the screen",
        }
        row = evaluate_profiles([sample], ("auto",), FakeModel())["auto"]
        self.assertEqual(row["screen_intent_lost"], 0)
        self.assertEqual(row["screen_target_changed"], 1)
        self.assertEqual(row["named_target_drift"], 1)
        self.assertEqual(row["intent_changes"], 0)

    def test_non_screen_reference_falsely_looks_like_screen_after_stt(self):
        class FakeModel:
            def transcribe(self, filename, *, language, **kwargs):
                return iter([
                    SimpleNamespace(text="Find text Save on the screen")
                ]), SimpleNamespace()

        sample = {
            **load_audio_manifest(self.manifest)[0],
            "reference": "I want to play music",
        }
        result = evaluate_profiles([sample], ("auto",), FakeModel())["auto"]
        self.assertEqual(result["screen_intent_added"], 1)
        self.assertEqual(result["screen_intent_lost"], 0)
        self.assertEqual(result["screen_target_changed"], 0)
        self.assertEqual(result["intent_changes"], 1)
        self.assertEqual(result["named_target_drift"], 0)

    def test_run_explicitly_enforces_cached_model_no_download(self):
        factory = Mock()
        model = factory.return_value
        model.transcribe.return_value = (
            iter([SimpleNamespace(text="Cari teks Error di layar")]),
            SimpleNamespace(language="id"),
        )
        with patch.dict("sys.modules", {
            "faster_whisper": SimpleNamespace(WhisperModel=factory)
        }), patch.object(SafeToolRegistry, "execute") as execute, \
             redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([
                "--manifest", str(self.manifest), "--run",
                "--model", "small", "--profiles", "auto"
            ]), 0)
        factory.assert_called_once_with(
            "small", device="cpu", compute_type="int8",
            local_files_only=True,
        )
        self.assertEqual(model.transcribe.call_count, 1)
        self.assertEqual(json.loads(output.getvalue())["profiles"]["auto"]["wer"], 0)
        execute.assert_not_called()

    def test_bad_manifest_and_profile_produce_actionable_cli_errors(self):
        bad = self.manifest.with_name("missing.json")
        for args in (
            ["--manifest", str(bad), "--check"],
            ["--manifest", str(self.manifest), "--check", "--profiles", "auto,auto"],
            ["--manifest", str(self.manifest), "--run", "--profiles", "remote"],
        ):
            with self.subTest(args=args), \
                 redirect_stderr(io.StringIO()) as error, \
                 self.assertRaises(SystemExit) as caught:
                main(args)
            self.assertEqual(caught.exception.code, 2)
            self.assertNotIn("Traceback", error.getvalue())


if __name__ == "__main__":
    unittest.main()
