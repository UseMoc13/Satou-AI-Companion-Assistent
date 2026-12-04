"""S6e offline voice timing audit: numerical-only output and safe parsing."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from io import StringIO

from scripts.analyze_voice_profile import analyze_lines, summarize, format_report, main


class VoiceProfileAuditTests(unittest.TestCase):
    SAMPLE = """[Profile] STT: 3.23s
Kamu (mic) > PRIVATE EMAIL AND ADDRESS DO NOT EXPOSE
[Profile] Piper synth cumulative: 0.34s
[Profile] Piper playback cumulative: 6.56s
Kamu (confirmed) > PRIVATE EMAIL AND ADDRESS DO NOT EXPOSE
[Profile] Ollama first token: 2.03s
[Profile] Ollama-to-Piper first audio: 2.37s
[Profile] Ollama streaming complete: 2.86s, output=13 tokens
[Profile] Live TTS chunk 1: synth=0.12s, playback=1.27s
[Profile] Live TTS chunk 2: synth=0.14s, playback=2.29s
[Profile] Live TTS elapsed: 5.99s
Satou [stream] > PRIVATE ANSWER DO NOT EXPOSE
[Profile] Live response + TTS: 5.99s
"""

    def test_extracts_known_timings_and_counts(self):
        result = analyze_lines(self.SAMPLE.splitlines())
        self.assertEqual(result["metrics"]["stt"], [3.23])
        self.assertEqual(result["metrics"]["confirmation_playback"], [6.56])
        self.assertEqual(result["metrics"]["live_chunk_playback"], [1.27, 2.29])
        self.assertEqual(result["metrics"]["output_tokens"], [13.0])
        self.assertEqual(result["counts"]["utterances"], 1)
        self.assertEqual(result["counts"]["confirmed"], 1)

    def test_report_never_repeats_text_or_identifying_content(self):
        report = format_report(analyze_lines(self.SAMPLE.splitlines()))
        self.assertNotIn("PRIVATE", report)
        self.assertNotIn("ADDRESS", report)
        self.assertNotIn("EMAIL", report)
        self.assertNotIn("DO NOT EXPOSE", report)
        self.assertIn("stt: n=1", report)
        self.assertIn("first_audio: n=1", report)

    def test_percentile_and_median_are_rounded(self):
        self.assertEqual(summarize([1, 2, 3, 4, 5])["median"], 3)
        self.assertEqual(summarize([1, 2, 3, 4, 5])["p90"], 5)
        with self.assertRaises(ValueError):
            summarize([])

    def test_ignores_unrecognized_and_invalid_fields(self):
        report = analyze_lines([
            "[Profile] STT: 4.10s",
            "[Profile] STT: negative value",
            "[Profile] STT: 99999s",
            "Bearer SECRET_HERE",
            "[Profile] Live response + TTS: 7.00s",
        ])
        self.assertEqual(report["metrics"]["stt"], [4.1])
        self.assertEqual(report["metrics"]["live_response"], [7.0])
        self.assertNotIn("SECRET_HERE", format_report(report))

    def test_warning_counts_only_not_warning_text(self):
        report = format_report(analyze_lines([
            "Tcl_AsyncDelete: PRIVATE",
            "RequestsDependencyWarning: PRIVATE",
            "provider done_reason=length PRIVATE",
        ]))
        self.assertIn("WARNING tk_thread_error: 1", report)
        self.assertIn("WARNING requests_dependency_warning: 1", report)
        self.assertIn("WARNING llm_stream_length_error: 1", report)
        self.assertNotIn("PRIVATE", report)

    def test_cli_reads_file_but_never_writes_log(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "voice.log"
            source.write_text(self.SAMPLE, encoding="utf-8")
            out = StringIO()
            with patch("sys.stdout", out):
                main(["--input", str(source)])
            self.assertIn("stt: n=1", out.getvalue())
            self.assertNotIn("PRIVATE", out.getvalue())
            self.assertEqual([p.name for p in Path(folder).iterdir()], ["voice.log"])


if __name__ == "__main__":
    unittest.main()
