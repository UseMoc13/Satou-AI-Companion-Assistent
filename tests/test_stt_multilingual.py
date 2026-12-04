"""S5 regression tests: baseline preserved, opt-in auto detection, fair scoring."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.voice.stt_language import language_plan, detection_summary
from scripts.benchmark_stt_language import counts, aggregate, benchmark, load_manifest, auto_language_diagnostics


class LanguageRoutingTests(unittest.TestCase):
    def test_default_preserves_indonesian(self):
        self.assertEqual(language_plan().mode, "fixed")
        self.assertEqual(language_plan().whisper_language, "id")

    def test_explicit_english_fixed(self):
        self.assertEqual(language_plan("fixed", "en").whisper_language, "en")

    def test_auto_is_none_for_whisper(self):
        self.assertIsNone(language_plan("auto", "id").whisper_language)

    def test_invalid_settings_fail_to_safe_baseline(self):
        self.assertEqual(language_plan("???", "zz").whisper_language, "id")
        self.assertEqual(language_plan(None, None).mode, "fixed")

    def test_detection_summary_is_diagnostic_only(self):
        info = SimpleNamespace(language="en", language_probability=0.87)
        self.assertIn("NOT correctness", detection_summary(info, mode="auto"))
        self.assertIn("disabled", detection_summary(info, mode="fixed"))


class BenchmarkTests(unittest.TestCase):
    def test_exact_same_text_zero_error(self):
        self.assertEqual(counts("Buka Visual Studio Code.", "buka visual studio code"), {
            "word_errors": 0, "word_reference": 4,
            "char_errors": 0, "char_reference": 20,
        })

    def test_one_word_substitution(self):
        sample = counts("aku main arknights", "aku main ark night")
        self.assertGreater(sample["word_errors"], 0)
        self.assertEqual(sample["word_reference"], 3)

    def test_aggregate_uses_global_counts(self):
        a = {"word_reference": 2, "word_errors": 1, "char_reference": 5, "char_errors": 2, "seconds": 2}
        b = {"word_reference": 8, "word_errors": 1, "char_reference": 35, "char_errors": 0, "seconds": 4}
        result = aggregate([a, b])
        self.assertAlmostEqual(result["wer"], 0.2)
        self.assertAlmostEqual(result["cer"], 0.05)
        self.assertEqual(result["median_seconds"], 3)

    def test_auto_language_diagnostics_separates_errors_from_wer(self):
        rows = [
            {"category": "id", "detected_language": "id", "detected_probability": 0.95},
            {"category": "en", "detected_language": "th", "detected_probability": 0.28},
            {"category": "en", "detected_language": "id", "detected_probability": 0.35},
            {"category": "mixed", "detected_language": "ms", "detected_probability": 0.8},
            {"category": "mixed", "detected_language": None, "detected_probability": None},
        ]
        result = auto_language_diagnostics(rows)
        self.assertEqual(result["total"], 5)
        self.assertEqual(result["unsupported"], 2)
        self.assertEqual(result["missing"], 1)
        self.assertEqual(result["low_score"], 2)
        self.assertEqual(result["id_en_mismatch"], 1)
        self.assertEqual(result["id_en_evaluated"], 3)
        self.assertEqual(result["mixed"], 2)

    def test_auto_language_diagnostics_handles_invalid_scores(self):
        rows = [
            {"category": "id", "detected_language": "EN", "detected_probability": True},
            {"category": "en", "detected_language": "en", "detected_probability": "0.2"},
        ]
        result = auto_language_diagnostics(rows)
        self.assertEqual(result["low_score"], 0)
        self.assertEqual(result["id_en_mismatch"], 1)

    def test_missing_manifest_has_actionable_message(self):
        with tempfile.TemporaryDirectory() as temp:
            missing = Path(temp) / "missing.json"
            with self.assertRaisesRegex(ValueError, "--init-manifest"):
                load_manifest(missing)

    def test_init_manifest_creates_valid_template_without_audio(self):
        from scripts.benchmark_stt_language import main
        with tempfile.TemporaryDirectory() as temp:
            manifest = Path(temp) / "benchmark" / "manifest.json"
            with patch("sys.argv", ["benchmark", "--manifest", str(manifest), "--init-manifest"]):
                main()
            data = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual([entry["category"] for entry in data], ["id", "en", "mixed"])
            self.assertFalse((manifest.parent / "id_01.wav").exists())
            with patch("sys.argv", ["benchmark", "--manifest", str(manifest), "--init-manifest"]):
                with self.assertRaises(SystemExit):
                    main()

    def test_manifest_validates_audio_and_category(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "sample.wav").write_bytes(b"test")
            manifest = folder / "manifest.json"
            manifest.write_text(json.dumps([{
                "audio": "sample.wav", "reference": "Halo Satou", "category": "id",
            }]), encoding="utf-8")
            self.assertEqual(len(load_manifest(manifest)), 1)
            manifest.write_text(json.dumps([{
                "audio": "sample.wav", "reference": "Halo Satou", "category": "unknown",
            }]), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_manifest(manifest)

    def test_benchmark_calls_same_audio_once_per_mode(self):
        fake = Mock()
        def transcribe(audio, **kwargs):
            return iter([SimpleNamespace(text="Halo Satou")]), SimpleNamespace(language="id")
        fake.transcribe.side_effect = transcribe
        settings = SimpleNamespace(
            stt_vocabulary_enabled=False, language="id", stt_beam=5, stt_prompt="",
        )
        samples = [{"audio": "/private/sample.wav", "reference": "Halo Satou", "category": "id"}]
        result = benchmark(samples, settings=settings, model=fake)
        self.assertEqual(set(result), {"fixed_id", "fixed_en", "auto"})
        self.assertEqual(fake.transcribe.call_count, 3)
        self.assertEqual([call.args[0] for call in fake.transcribe.call_args_list],
                         [samples[0]["audio"]] * 3)
        self.assertEqual(
            [call.kwargs["language"] for call in fake.transcribe.call_args_list],
            ["id", "en", None],
        )
        self.assertTrue(all(aggregate(result[name])["wer"] == 0 for name in result))

    def test_benchmark_ignores_env_language_override(self):
        fake = Mock()
        fake.transcribe.side_effect = lambda audio, **kw: (
            iter([SimpleNamespace(text="Hello")]), SimpleNamespace(language=kw["language"]))
        settings = SimpleNamespace(
            stt_vocabulary_enabled=False, language="en", stt_beam=5, stt_prompt="",
        )
        samples = [{"audio": "/private/en.wav", "reference": "Hello", "category": "en"}]
        benchmark(samples, settings=settings, model=fake)
        self.assertEqual(
            [call.kwargs["language"] for call in fake.transcribe.call_args_list],
            ["id", "en", None],
        )


if __name__ == "__main__":
    unittest.main()
