"""C5.2 offline benchmark QA with synthetic numeric-only Supertonic profiles.

No actual owner log/database, Groq, model, webcam, microphone, WinForms or
audio mixer. Content-bearing fake lines verify they never reach output.
"""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from satou.voice.supertonic_latency_benchmark_c52 import (
    _MAX_LINES,
    _MAX_TURNS,
    _text_report,
    analyze_profile_lines,
    compare_reports,
    main,
)


TURN_ONE = """\
[Profile] Supertonic first phrase ready: 227ms; chars=20
[Profile] Supertonic first synthesis: 1439ms
[Profile] Supertonic ready WAV 1: dsp=483ms audio=1699ms prepare_rtf=1.16
[Profile] Ollama-to-Supertonic first audio: 2.20s
[Profile] Supertonic first playback callback: 2.20s
[Profile] Supertonic queue health: underruns_ge_1s=0; peak_wait_ms=0; total_wait_ms=0; synth_vs_playback=0.84x
[Profile] Supertonic stream chunks: 1/1; synth=1.44s; dsp=0.46s; playback=1.71s; elapsed=3.94s
"""

TURN_TWO = """\
[Profile] Supertonic first phrase ready: 29ms; chars=75
[Profile] Supertonic first synthesis: 2633ms
[Profile] Supertonic ready WAV 1: dsp=834ms audio=4797ms prepare_rtf=0.73
[Profile] Ollama-to-Supertonic first audio: 3.54s
[Profile] Supertonic first playback callback: 3.54s
[Profile] Supertonic queue health: underruns_ge_1s=0; peak_wait_ms=0; total_wait_ms=0; synth_vs_playback=0.55x
[Profile] Supertonic stream chunks: 1/1; synth=2.63s; dsp=0.80s; playback=4.81s; elapsed=8.38s
"""

TURN_THREE = """\
[Profile] Supertonic first phrase ready: 35ms; chars=106
[Profile] Supertonic first synthesis: 3040ms
[Profile] Supertonic ready WAV 1: dsp=1240ms audio=6524ms prepare_rtf=0.66
[Profile] Ollama-to-Supertonic first audio: 4.35s
[Profile] Supertonic first playback callback: 4.36s
[Profile] Supertonic queue health: underruns_ge_1s=0; peak_wait_ms=7; total_wait_ms=7; synth_vs_playback=0.47x
[Profile] Supertonic stream chunks: 3/3; synth=8.45s; dsp=3.35s; playback=17.85s; elapsed=22.25s
"""


class C52VoiceLatencyBenchmarkTests(unittest.TestCase):
    def analyze(self, text):
        return analyze_profile_lines(text.splitlines(keepends=True))

    def test_three_observed_metric_sets_have_correct_percentiles(self):
        result = self.analyze(TURN_ONE + TURN_TWO + TURN_THREE)
        self.assertEqual(result["completed_turns"], 3)
        self.assertEqual(result["incomplete_or_interrupted_turns"], 0)
        self.assertEqual(result["sample_quality"],
                         "small_sample_descriptive_only")
        self.assertEqual(result["metrics"]["first_playback_callback_ms"][
            "p50_ms"], 3540.0)
        self.assertEqual(result["metrics"]["first_playback_callback_ms"][
            "p90_ms"], 4360.0)
        self.assertEqual(result["metrics"]["first_audio_ready_ms"][
            "p50_ms"], 3540.0)
        self.assertEqual(result["metrics"]["first_phrase_ms"][
            "p50_ms"], 35.0)
        self.assertEqual(result["metrics"]["first_synthesis_ms"][
            "p50_ms"], 2633.0)
        self.assertEqual(result["metrics"]["total_elapsed_ms"][
            "max_ms"], 22250.0)
        self.assertEqual(result["queue"]["max_peak_wait_ms"], 7)
        self.assertEqual(result["chunks"], {"played": 5, "produced": 5})

    def test_no_raw_text_password_or_file_path_in_report(self):
        secret = "SECRET_BANK_TOKEN_123abc"
        raw = (
            "KAMU: " + secret + "\n"
            + "CAPRI: " + secret + "\n"
            + "[H39-NE1D.1] typed Capri reply backend=groq\n"
            + "Path: C:\\Secret\\" + secret + "\n"
            + TURN_ONE
            + "[Profile] raw transcript: " + secret + "\n"
        )
        report = self.analyze(raw)
        serialized = json.dumps(report, ensure_ascii=False)
        view = _text_report(report)
        self.assertEqual(report["completed_turns"], 1)
        self.assertFalse(report["contains_conversation_text"])
        for forbidden in (secret, "C:\\Secret", "KAMU:", "CAPRI:",
                          "raw transcript", "groq"):
            self.assertNotIn(forbidden, serialized + view)

    def test_old_log_without_first_playback_does_not_fabricate_it(self):
        result = self.analyze(TURN_ONE.replace(
            "[Profile] Supertonic first playback callback: 2.20s\n", ""))
        self.assertEqual(result["completed_turns"], 1)
        self.assertEqual(
            result["metrics"]["first_playback_callback_ms"]["count"], 0)
        self.assertEqual(
            result["metrics"]["first_audio_ready_ms"]["count"], 1)
        self.assertEqual(
            result["metrics"]["queue_to_playback_ms"]["count"], 0)

    def test_ready_and_callback_are_not_physical_audio_measurements(self):
        result = self.analyze(TURN_THREE)
        self.assertEqual(result["metrics"]["queue_to_playback_ms"][
            "p50_ms"], 10.0)
        self.assertIn("bukan sensor speaker/telinga", _text_report(result))

    def test_incomplete_tail_not_counted_as_finished(self):
        result = self.analyze(
            TURN_ONE + "[Profile] Supertonic first phrase ready: 45ms; chars=17\n"
            + "[Profile] Supertonic first synthesis: 300ms\n")
        self.assertEqual(result["completed_turns"], 1)
        self.assertEqual(result["incomplete_or_interrupted_turns"], 1)

    def test_new_turn_discard_incomplete_previous_start(self):
        result = self.analyze(
            "[Profile] Supertonic first phrase ready: 15ms; chars=8\n"
            + TURN_TWO)
        self.assertEqual(result["completed_turns"], 1)
        self.assertEqual(result["incomplete_or_interrupted_turns"], 1)
        self.assertEqual(result["metrics"]["first_phrase_ms"]["p50_ms"], 29)

    def test_duplicate_profile_lines_do_not_rewrite_first_onset(self):
        mutated = TURN_ONE.replace(
            "[Profile] Supertonic first playback callback: 2.20s\n",
            "[Profile] Supertonic first playback callback: 2.20s\n"
            "[Profile] Supertonic first playback callback: 2.99s\n")
        result = self.analyze(mutated)
        self.assertEqual(result["metrics"]["first_playback_callback_ms"][
            "p50_ms"], 2200.0)

    def test_impossible_timestamp_order_flagged_not_zeroed(self):
        mutated = TURN_ONE.replace(
            "Supertonic first playback callback: 2.20s",
            "Supertonic first playback callback: 1.90s")
        result = self.analyze(mutated)
        self.assertEqual(result["timing_order_inconsistent_turns"], 1)
        self.assertEqual(result["metrics"]["queue_to_playback_ms"]["count"], 0)
        self.assertIn("Peringatan:", _text_report(result))

    def test_rounding_tolerance_does_not_fake_negative_latency(self):
        mutated = TURN_ONE.replace(
            "Supertonic first playback callback: 2.20s",
            "Supertonic first playback callback: 2.19s")
        result = self.analyze(mutated)
        self.assertEqual(result["timing_order_inconsistent_turns"], 0)
        self.assertEqual(
            result["metrics"]["queue_to_playback_ms"]["p50_ms"], 0.0)

    def test_more_than_one_second_underrun_is_counted(self):
        mutated = TURN_TWO.replace(
            "underruns_ge_1s=0; peak_wait_ms=0; total_wait_ms=0",
            "underruns_ge_1s=1; peak_wait_ms=1200; total_wait_ms=1200")
        result = self.analyze(TURN_ONE + mutated)
        self.assertEqual(result["queue"]["turns_with_underrun_ge_1s"], 1)
        self.assertEqual(result["queue"]["underruns_ge_1s_total"], 1)
        self.assertEqual(result["queue"]["max_peak_wait_ms"], 1200)

    def test_inconsistent_played_produced_rejected_as_complete(self):
        mutated = TURN_TWO.replace(
            "Supertonic stream chunks: 1/1",
            "Supertonic stream chunks: 3/1")
        result = self.analyze(mutated)
        self.assertEqual(result["completed_turns"], 0)
        self.assertEqual(result["incomplete_or_interrupted_turns"], 1)

    def test_malformed_profile_or_unbounded_ms_ignored(self):
        raw = TURN_ONE.replace("first synthesis: 1439ms",
                               "first synthesis: 9999999ms")
        result = self.analyze(raw)
        self.assertEqual(result["completed_turns"], 1)
        self.assertEqual(result["metrics"]["first_synthesis_ms"]["count"], 0)
        self.assertNotIn("9999999", json.dumps(result))

    def test_strict_line_prefix_does_not_read_fake_profile_fields(self):
        modified = TURN_ONE.replace(
            "[Profile] Supertonic first playback callback: 2.20s",
            "injected [Profile] Supertonic first playback callback: 9.99s")
        result = self.analyze(modified)
        self.assertEqual(
            result["metrics"]["first_playback_callback_ms"]["count"], 0)

    def test_no_sample_reports_zero_without_inventing_statistics(self):
        result = self.analyze("Kamu: Halo\nCAPRI: Hai\n")
        self.assertEqual(result["completed_turns"], 0)
        self.assertEqual(result["metrics"]["first_playback_callback_ms"][
            "p50_ms"], None)
        self.assertEqual(result["sample_quality"], "no_complete_turns")

    def test_500_turn_limit_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "voice_benchmark_turn_limit"):
            analyze_profile_lines((TURN_ONE * (_MAX_TURNS + 1)).splitlines())

    def test_input_line_cap_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "voice_benchmark_input_too_long"):
            analyze_profile_lines(["garbage\n"] * (_MAX_LINES + 1))

    def test_insufficient_baseline_samples_declines_percent_comparison(self):
        small = self.analyze(TURN_ONE + TURN_TWO)
        result = compare_reports(small, small)
        self.assertEqual(result["status"], "insufficient_comparable_samples")
        self.assertNotIn("delta_p50_percent", result)

    def test_five_turn_baseline_comparison_is_descriptive_not_causal(self):
        baseline = self.analyze(TURN_ONE * 5)
        current = self.analyze(TURN_TWO * 5)
        comparison = compare_reports(current, baseline)
        self.assertEqual(comparison["status"], "descriptive_only")
        self.assertEqual(comparison["baseline_p50_ms"], 2200.0)
        self.assertEqual(comparison["current_p50_ms"], 3540.0)
        self.assertEqual(comparison["delta_p50_ms"], 1340.0)
        self.assertTrue(comparison["improvement_not_proven"])

    def test_invalid_baseline_schema_cannot_poison_summary(self):
        report = self.analyze(TURN_ONE * 5)
        with self.assertRaisesRegex(ValueError, "voice_benchmark_invalid_baseline"):
            compare_reports(report, {"schema": "private-content"})
        with self.assertRaisesRegex(ValueError, "voice_benchmark_invalid_baseline"):
            compare_reports(report, {"schema": report["schema"],
                                      "completed_turns": 5,
                                      "metrics": {"first_playback_callback_ms": {
                                          "count": 5, "p50_ms": -900}}})

    def test_cli_text_only_reads_owner_selected_log_without_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.log"
            payload = "PRIVACY_TEST_SECRET__\n" + TURN_ONE
            path.write_text(payload, encoding="utf-8")
            before = path.read_bytes()
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                exit_code = main(["--log", str(path)])
            self.assertEqual(exit_code, 0)
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual([x.name for x in Path(folder).iterdir()],
                             ["session.log"])
            self.assertIn("2200ms", stdout.getvalue())
            self.assertNotIn("PRIVACY_TEST_SECRET__", stdout.getvalue())
            self.assertNotIn(str(path), stdout.getvalue())

    def test_cli_optional_json_is_numeric_and_safe_for_owner_export(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.log"
            path.write_text(
                "\ufeff" + TURN_ONE + "\nPelanggan: PRIVACY_TEST_SECRET__\n",
                encoding="utf-8")
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                exit_code = main([
                    "--log", str(path), "--format", "json"])
            self.assertEqual(exit_code, 0)
            report = json.loads(stdout.getvalue())
            self.assertEqual(report["completed_turns"], 1)
            self.assertFalse(report["contains_conversation_text"])
            self.assertNotIn("PRIVACY_TEST_SECRET__", stdout.getvalue())

    def test_cli_optional_baseline_from_numeric_json(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            log = folder / "session.log"
            base = folder / "baseline.json"
            log.write_text(TURN_TWO * 5, encoding="utf-8")
            base.write_text("\ufeff" + json.dumps(
                self.analyze(TURN_ONE * 5)), encoding="utf-8")
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                exit_code = main([
                    "--log", str(log), "--baseline", str(base)])
            self.assertEqual(exit_code, 0)
            self.assertIn("Perbandingan p50 callback:", stdout.getvalue())
            self.assertNotIn(str(log), stdout.getvalue())

    def test_cli_refuses_private_missing_path_without_echoing_name(self):
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            result = main(["--log", "/NO_SUCH_PATH/PRIVACY_SECRET_LOG.txt"])
        self.assertEqual(result, 2)
        self.assertNotIn("PRIVACY_SECRET_LOG", stderr.getvalue())

    def test_cli_requires_finished_stream_footer(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.log"
            path.write_text(
                "[Profile] Supertonic first phrase ready: 10ms; chars=5\n",
                encoding="utf-8")
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                result = main(["--log", str(path)])
            self.assertEqual(result, 2)
            self.assertIn("Tidak ada data yang diubah", stderr.getvalue())


    def test_windows_transcript_header_with_native_profiles_remains_parseable(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "transcript.log"
            path.write_text(
                "**********************\n"
                "Windows PowerShell transcript start\n"
                "Start time: synthetic\n"
                "**********************\n"
                "PS C:\\\\Example> .\\\\Start-Capri-Full.cmd\n"
                + TURN_ONE + TURN_TWO,
                encoding="utf-8")
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                result = main(["--log", str(path)])
            self.assertEqual(result, 0)
            self.assertIn("Respons selesai: 2", stdout.getvalue())
            self.assertNotIn("Start time:", stdout.getvalue())

    def test_windows_transcript_utf16_bom_is_supported(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "transcript.log"
            path.write_bytes(("Transcription header\n" + TURN_ONE).encode(
                "utf-16"))
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                result = main(["--log", str(path)])
            self.assertEqual(result, 0)
            self.assertIn("Respons selesai: 1", stdout.getvalue())

    def test_windows_utf16_without_bom_is_recognized(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "transcript.log"
            path.write_bytes(("Transcript header\n" + TURN_ONE).encode(
                "utf-16-le"))
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                result = main(["--log", str(path)])
            self.assertEqual(result, 0)
            self.assertIn("Respons selesai: 1", stdout.getvalue())

    def test_native_stdout_missing_from_transcript_has_safe_diagnostic(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "MY_SECRET_SOURCE_NAME.log"
            path.write_text(
                "*********************\n"
                "PowerShell transcript started\n"
                "PS C:\\\\Private> .\\\\Start-Capri-Full.cmd\n"
                "PS C:\\\\Private> Stop-Transcript\n",
                encoding="utf-8")
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                result = main(["--log", str(path)])
            self.assertEqual(result, 2)
            self.assertIn("Start-Transcript", stderr.getvalue())
            self.assertIn("Tidak ada data yang diubah", stderr.getvalue())
            self.assertNotIn("MY_SECRET_SOURCE_NAME", stderr.getvalue())
            self.assertNotIn("C:\\\\Private", stderr.getvalue())

    def test_decorated_profile_prefix_is_diagnosed_not_parsed(self):
        noisy = "".join("PS C:\\\\Private> " + line
                        for line in TURN_ONE.splitlines(keepends=True))
        report = self.analyze(noisy)
        self.assertEqual(report["completed_turns"], 0)
        self.assertEqual(report["recognized_profile_starts"], 0)
        self.assertGreater(report["unparsed_prefixed_profile_lines"], 0)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.log"
            path.write_text(noisy, encoding="utf-8")
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                exit_code = main(["--log", str(path)])
            self.assertEqual(exit_code, 2)
            self.assertIn("prefix prompt/ANSI", stderr.getvalue())
            self.assertNotIn("Private", stderr.getvalue())

    def test_incomplete_transcript_reports_missing_footer_without_raw_log(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "private.log"
            path.write_text(
                "[Profile] Supertonic first phrase ready: 31ms; chars=9\n"
                "PRIVATE_USER_MESSAGE_NOT_FOR_REPORT\n",
                encoding="utf-8")
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                result = main(["--log", str(path)])
            self.assertEqual(result, 2)
            self.assertIn("Supertonic stream chunks", stderr.getvalue())
            self.assertNotIn("PRIVATE_USER_MESSAGE", stderr.getvalue())


    def test_clipboard_helper_filters_fixed_numeric_patterns_locally(self):
        helper = (Path(__file__).resolve().parents[1] / "scripts" /
                  "c5_2_benchmark_from_clipboard.ps1").read_text(
                      encoding="utf-8")
        self.assertIn("Get-Clipboard -Raw", helper)
        self.assertIn("$clean -cmatch $pattern", helper)
        self.assertIn("$accepted.Add($clean)", helper)
        self.assertIn("System.Text.UTF8Encoding($false)", helper)
        self.assertIn("benchmarks\\c5-2-local", helper)
        self.assertIn("Remove-Variable raw, clean, line", helper)
        self.assertNotIn("Invoke-WebRequest", helper)
        self.assertNotIn("Invoke-RestMethod", helper)
        self.assertNotIn("Start-Transcript", helper)


if __name__ == "__main__":
    unittest.main()
