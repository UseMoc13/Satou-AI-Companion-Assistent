"""H39-NE1F13: Markdown Chat vs spoken narration, synthetic only."""
from __future__ import annotations
import queue
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, mock

from satou.voice.markdown_speech_h39ne1f13 import markdown_to_speech
from satou.voice.text_cleaner import speech_text
from satou.voice.engine import VoiceEngine

ROOT = Path(__file__).resolve().parents[1]
TABLE = (
    "## Python\n\n"
    "| **Kategori** | **Detil** |\n"
    "|----------------|-----------|\n"
    "| **Nama** | Python |\n"
    "| **Penulis** | Guido van Rossum |\n"
    "| **Penggunaan Utama** | <ul><li>Web (Django)</li>"
    "<li>Data Science (NumPy)</li><li>Desktop GUI</li></ul> |\n"
    "Lihat kode contoh:\n"
    "\x60\x60\x60python\n"
    "a = {'kunci': 'nilai'}\n"
    "print(a | b)\n"
    "\x60\x60\x60\n"
)


class FakeFeed:
    def __init__(self):
        self.partials = []
    def publish_voice_text(self, kind, ident, text):
        self.partials.append((kind, ident, text))


def settings():
    return SimpleNamespace(
        character_id="capri", capri_chat_speech_mode="guided",
        llm_streaming=True, supertonic_live_stream=True,
        tts_backend="supertonic", profile=False,
        capri_emotional_voice_mode="off",
    )


class MarkdownSpeechTests(TestCase):
    def test_requested_table_is_original_for_visual_but_narrated_for_audio(self):
        value = markdown_to_speech(TABLE)
        self.assertIn("Berikut isi tabelnya.", value)
        self.assertIn("Nama. Python.", value)
        self.assertIn("Penulis. Guido van Rossum.", value)
        self.assertIn("Web (Django)", value)
        self.assertIn("Data Science (NumPy)", value)
        self.assertIn("Contoh kode tersedia di chat.", value)
        for markup in ("|", "<li>", "</ul>", "\x60\x60\x60", "**", "|---|", "print(a"):
            self.assertNotIn(markup, value)
        self.assertEqual(markdown_to_speech(value), value)
        self.assertIn("| **Penulis** | Guido van Rossum |", TABLE)

    def test_fences_and_inline_codes_do_not_become_tables(self):
        source = (
            "Berikut contoh:\n"
            "\x60\x60\x60md\n"
            "| Bukan | Tabel |\n"
            "|----|-----|\n"
            "| a | b |\n"
            "\x60\x60\x60\n"
            "Ini operasi bitwise: \x60a | b\x60.\n"
            "## Ringkasan\n"
            "- **Konsep**: dasar Python.\n"
        )
        value = markdown_to_speech(source)
        self.assertEqual(value.count("Contoh kode tersedia di chat."), 1)
        self.assertNotIn("Bukan", value)
        self.assertIn("Ringkasan", value)
        self.assertIn("Konsep", value)
        self.assertNotIn("\x60", value)

    def test_regression_cleaner_and_html_entities(self):
        self.assertEqual(
            speech_text("**Halo** [Satou](https://example.com) 😊"),
            "Halo Satou",
        )
        self.assertEqual(speech_text("Halo! 😊 Mau ngobrol soal Python?"),
                         "Halo! Mau ngobrol soal Python?")
        value = speech_text(
            "### Informasi\n- Kamera &amp; audio<br>opsional.\n"
            "- [Lihat halaman](https://example.com/info)\n"
        )
        self.assertIn("Kamera & audio", value)
        self.assertIn("opsional.", value)
        self.assertIn("Lihat halaman", value)
        self.assertNotIn("https://", value)
        self.assertNotIn("<br>", value)

    def test_bounded_and_unrelated_chat_unchanged(self):
        self.assertEqual(markdown_to_speech(""), "")
        self.assertEqual(markdown_to_speech("  "), "")
        huge = "x" * 25000
        self.assertEqual(markdown_to_speech(huge), huge)
        self.assertEqual(markdown_to_speech("aku bosan nih"), "aku bosan nih")
        self.assertEqual(markdown_to_speech("2 + 2 = 4"), "2 + 2 = 4")

    def test_plain_stream_keeps_original_pacing_whitespace(self):
        from satou.voice.markdown_speech_h39ne1f13 import needs_markdown_narration
        self.assertFalse(needs_markdown_narration("halo, lagi apa?  "))
        self.assertFalse(needs_markdown_narration("Optimasi SQL dimulai dari pengukuran. "))
        self.assertTrue(needs_markdown_narration(TABLE))
        self.assertTrue(needs_markdown_narration("## Python\n- Pustaka"))
        self.assertTrue(needs_markdown_narration("**Halo**"))

    def test_guided_full_streams_narrative_not_raw_table(self):
        import satou.voice.supertonic_live as live
        import satou.voice.tts as tts
        import satou.voice.voice_profiles as profiles
        worker = VoiceEngine.__new__(VoiceEngine)
        worker.settings = settings()
        worker.settings.llm_streaming = False
        worker._visual_feed = FakeFeed()
        worker.events = queue.Queue()
        captured = []
        def fake_stream(tokens, audio_settings, cancel, on_speaking=None,
                        on_chunk=None, **kwargs):
            self.assertTrue(kwargs["completed_reply"])
            value = "".join(tokens)
            captured.append(value)
            if on_chunk is not None:
                on_chunk("Nama. Python.")
            return {"answer": value, "complete": True}
        with (
            mock.patch.object(live, "speak_supertonic_stream", side_effect=fake_stream),
            mock.patch.object(tts, "tts_backend", return_value="supertonic"),
            mock.patch.object(profiles, "selected_piper_model", return_value="mock"),
        ):
            worker._speak_gui_answer(
                "chat-full-cached", TABLE, threading.Event(),
                worker._visual_feed, force_full=True,
            )
        self.assertEqual(len(captured), 1)
        self.assertNotIn("|", captured[0])
        self.assertIn("Nama. Python.", captured[0])
        self.assertNotIn("\x60\x60\x60", captured[0])
        self.assertEqual(worker._visual_feed.partials[0][0], "voice.partial")

    def test_chat_renderer_and_privacy_contracts(self):
        chat = (ROOT / "apps/satou-desktop/ChatPanel.cs").read_text(encoding="utf-8")
        renderer = (ROOT / "apps/satou-desktop/ChatMarkdownRenderer.cs").read_text(encoding="utf-8")
        self.assertIn("ChatMarkdownRenderer.Append(conversation", chat)
        self.assertIn("AddMarkdownAnswer(answer", chat)
        self.assertIn("AddMarkdownAnswer(displayed", chat)
        self.assertIn("ChatMarkdownRenderer.HasRichMarkup(answer)", chat)
        self.assertIn("box.SelectedRtf = BuildTableRtf(table, width, color)", renderer)
        self.assertIn("EscapeRtf(CleanCell(rows[ri][col]))", renderer)
        self.assertNotIn("WebView2", renderer)
        self.assertNotIn("Process.Start", renderer)
        gateway = (ROOT / "satou/core/groq_chat_gateway_h39.py").read_text(encoding="utf-8")
        self.assertIn("if not cloud_text_allowed(text):", gateway)
        self.assertIn('"qwen-local-privacy"', gateway)
        engine = (ROOT / "satou/voice/engine.py").read_text(encoding="utf-8")
        self.assertIn("resolved.spoken", engine)
        self.assertIn("markdown_to_speech(answer)", engine)
        self.assertIn("requires_prose = (technical_prose_required", engine)
