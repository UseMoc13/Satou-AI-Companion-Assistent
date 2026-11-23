"""S8.3-I offline tests: spoken code symbols and streamed audio gap metrics."""
import io
import threading
import unittest
import wave
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace

from satou.voice.supertonic_live import speak_supertonic_stream
from satou.voice.supertonic_speech_normalizer import speakable_code_symbols


def fake_wav(path):
    with wave.open(str(path), "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(24000)
        writer.writeframes(bytes(200))


def cfg(**kwargs):
    options = dict(
        tts_chunk_chars=145,
        supertonic_min_chunk_chars=0,
        supertonic_speak_code_symbols=False,
        supertonic_language="id", language="id",
        supertonic_volume_gain=1.0,
        profile=False,
        supertonic_lead_pad_ms=0,
        supertonic_tail_pad_ms=0,
    )
    options.update(kwargs)
    return SimpleNamespace(**options)


class CodeSpeechTests(unittest.TestCase):
    def test_natural_braces_and_brackets(self):
        self.assertEqual(
            speakable_code_symbols("JavaScript memakai {} dan [] untuk contoh."),
            "JavaScript memakai kurung kurawal buka dan tutup "
            "dan kurung siku buka dan tutup untuk contoh.",
        )

    def test_spaced_braces_and_bilingual_prose_preserved(self):
        self.assertEqual(
            speakable_code_symbols("Gunakan { } untuk block, then continue."),
            "Gunakan kurung kurawal buka dan tutup untuk block, then continue.",
        )

    def test_english_symbol_narration(self):
        self.assertEqual(
            speakable_code_symbols("Use {} and [] here.", "en"),
            "Use opening and closing curly braces and opening and closing square brackets here.",
        )

    def test_non_pair_code_untouched(self):
        expression = "const value = {a: 1}; myList[0]; print('Hello')"
        self.assertEqual(speakable_code_symbols(expression), expression)

    def test_normalization_only_on_synth_not_user_visible_reply(self):
        phrases = []
        def synth(text, lang, path, settings, cancel):
            phrases.append(text)
            fake_wav(path)
            return True
        raw = "JavaScript memakai {} untuk contoh."
        result = speak_supertonic_stream(
            iter([raw]), cfg(supertonic_speak_code_symbols=True),
            threading.Event(), synth=synth, player=lambda *args: 0.01,
        )
        self.assertTrue(result["complete"])
        self.assertEqual(result["answer"], raw)
        self.assertEqual(phrases, ["JavaScript memakai kurung kurawal buka dan tutup untuk contoh."])

    def test_opt_out_preserves_original_synthesis(self):
        phrases = []
        def synth(text, lang, path, settings, cancel):
            phrases.append(text)
            fake_wav(path)
            return True
        speak_supertonic_stream(
            iter(["Tulis {}." ]), cfg(supertonic_speak_code_symbols=False),
            threading.Event(), synth=synth, player=lambda *args: 0,
        )
        self.assertEqual(phrases, ["Tulis {}."])

    def test_metrics_report_inter_chunk_wait_not_pcm_silence(self):
        def synth(text, lang, path, settings, cancel):
            fake_wav(path)
            return True
        output = io.StringIO()
        with redirect_stdout(output):
            result = speak_supertonic_stream(
                iter(["Halo Satou. ", "Aku bisa membantu hari ini."]),
                cfg(profile=True), threading.Event(), synth=synth,
                player=lambda *args: 0.01,
            )
        self.assertEqual(result["chunks"], 2)
        self.assertIn("Supertonic inter-chunk queue wait:", output.getvalue())
        self.assertIn("excludes WAV edge padding", output.getvalue())

    def test_cancel_still_stops_after_first_chunk(self):
        cancel = threading.Event()
        heard = []
        def synth(text, lang, path, settings, event):
            fake_wav(path)
            return True
        def player(path, event, callback):
            heard.append(Path(path).name)
            cancel.set()
            return 0
        result = speak_supertonic_stream(
            iter(["Halo Satou. ", "Aku bisa membantu."]),
            cfg(supertonic_speak_code_symbols=True),
            cancel, synth=synth, player=player,
        )
        self.assertEqual(len(heard), 1)
        self.assertFalse(result["complete"])


if __name__ == "__main__":
    unittest.main()
