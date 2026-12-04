"""S8.3-J: inspect and cautiously trim edge silence, never speech PCM."""
import io
import tempfile
import threading
import unittest
import wave
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace

from satou.voice.supertonic_silence import wav_edge_metrics, trim_excess_wav_silence
from satou.voice.supertonic_live import speak_supertonic_stream


RATE = 24000
VOICE_SAMPLE = b"\x20\x4e"  # signed little-endian 20000


def wav(path, lead=350, voice=250, tail=400):
    a = bytes(round(RATE * lead / 1000) * 2)
    b = VOICE_SAMPLE * round(RATE * voice / 1000)
    c = bytes(round(RATE * tail / 1000) * 2)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(a + b + c)
    return b


def pcm(path):
    with wave.open(str(path), "rb") as audio:
        return audio.readframes(audio.getnframes())


class SilenceTests(unittest.TestCase):
    def test_detects_long_raw_edge_silence(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.wav"
            wav(path)
            self.assertEqual(wav_edge_metrics(path), {
                "duration_ms": 1000, "lead_ms": 350, "tail_ms": 400,
            })

    def test_disabled_never_rewrites_audio(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.wav"
            wav(path)
            before = path.read_bytes()
            report = trim_excess_wav_silence(path, 0)
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(report["removed_tail_ms"], 0)

    def test_opt_in_removes_only_excess_silence(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.wav"
            original_voice = wav(path)
            report = trim_excess_wav_silence(path, 80)
            self.assertEqual(report["removed_lead_ms"], 270)
            self.assertEqual(report["removed_tail_ms"], 320)
            result = pcm(path)
            self.assertIn(original_voice, result)
            self.assertEqual(result[:RATE * 80 // 1000 * 2], bytes(RATE * 80 // 1000 * 2))
            self.assertEqual(result[-RATE * 80 // 1000 * 2:], bytes(RATE * 80 // 1000 * 2))
            self.assertEqual(wav_edge_metrics(path)["duration_ms"], 410)

    def test_short_ends_and_complete_silence_not_trimmed(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.wav"
            wav(path, lead=35, tail=40)
            before = path.read_bytes()
            trim_excess_wav_silence(path, 80)
            self.assertEqual(before, path.read_bytes())
            wav(path, lead=350, voice=0, tail=500)
            before = path.read_bytes()
            trim_excess_wav_silence(path, 80)
            self.assertEqual(before, path.read_bytes())

    def test_removal_capped_at_400ms_per_side(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.wav"
            wav(path, lead=650, tail=650)
            report = trim_excess_wav_silence(path, 80)
            self.assertEqual(report["removed_lead_ms"], 400)
            self.assertEqual(report["removed_tail_ms"], 400)
            self.assertIn(VOICE_SAMPLE * (RATE // 4), pcm(path))

    def test_rejects_invalid_configuration(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.wav"
            wav(path)
            for value in (-1, 251):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    trim_excess_wav_silence(path, value)

    def test_live_pipeline_applies_trim_before_configured_padding(self):
        cfg = SimpleNamespace(
            tts_chunk_chars=145, supertonic_min_chunk_chars=0,
            supertonic_language="id", language="id", supertonic_volume_gain=1,
            supertonic_trim_edge_silence_ms=80,
            supertonic_lead_pad_ms=20, supertonic_tail_pad_ms=40,
            profile=True,
        )
        lengths = []
        def synth(text, lang, path, settings, cancel):
            wav(path)
            return True
        def play(path, cancel, callback):
            lengths.append(wav_edge_metrics(path))
            return 0.01
        captured = io.StringIO()
        with redirect_stdout(captured):
            result = speak_supertonic_stream(
                iter(["Halo Satou."]), cfg, threading.Event(), synth=synth, player=play,
            )
        self.assertTrue(result["complete"])
        self.assertEqual(result["answer"], "Halo Satou.")
        self.assertEqual(lengths[0]["duration_ms"], 470)
        self.assertIn("trimmed=270/320ms", captured.getvalue())


if __name__ == "__main__":
    unittest.main()
