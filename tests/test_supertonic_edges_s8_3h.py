"""S8.3-H PCM WAV edge safety tests, no real ONNX or pygame dependency."""
import tempfile
import threading
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace

from satou.voice.supertonic_audio import add_wav_edge_padding
from satou.voice.supertonic_live import speak_supertonic_stream


def create_wav(path, frames=240):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(24000)
        f.writeframes(b"\x11\x22" * frames)


class EdgePaddingTests(unittest.TestCase):
    def test_padding_preserves_every_original_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "speech.wav"
            create_wav(path, frames=240)
            add_wav_edge_padding(path, lead_ms=60, tail_ms=120)
            with wave.open(str(path), "rb") as audio:
                self.assertEqual(audio.getframerate(), 24000)
                self.assertEqual(audio.getnframes(), 240 + 1440 + 2880)
                samples = audio.readframes(audio.getnframes())
            self.assertEqual(samples[:1440 * 2], b"\x00" * (1440 * 2))
            self.assertEqual(samples[1440 * 2: (1440 + 240) * 2], b"\x11\x22" * 240)
            self.assertEqual(samples[-2880 * 2:], b"\x00" * (2880 * 2))

    def test_padding_is_real_zero_pcm_not_ascii_escaped_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "speech.wav"
            create_wav(path, frames=1)
            add_wav_edge_padding(path, lead_ms=1, tail_ms=1)
            with wave.open(str(path), "rb") as audio:
                raw = audio.readframes(audio.getnframes())
                # 24 zero-valued PCM16 samples before and after the speech sample.
                self.assertEqual(audio.getnframes(), 49)
            self.assertEqual(raw[:48], bytes(48))
            self.assertEqual(raw[-48:], bytes(48))
            self.assertEqual(raw[48:50], bytes((0x11, 0x22)))
            self.assertNotIn(bytes((0x5c, 0x78, 0x30, 0x30)), raw[:48])

    def test_zero_padding_does_not_rewrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "speech.wav"
            create_wav(path)
            before = path.read_bytes()
            add_wav_edge_padding(path)
            self.assertEqual(path.read_bytes(), before)

    def test_invalid_padding_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "speech.wav"
            create_wav(path)
            for value in (-1, 501):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    add_wav_edge_padding(path, lead_ms=value)
                with self.subTest(value=value), self.assertRaises(ValueError):
                    add_wav_edge_padding(path, tail_ms=value)

    def test_live_stream_plays_padded_file(self):
        seen = []
        settings = SimpleNamespace(
            tts_chunk_chars=145, supertonic_min_chunk_chars=0,
            supertonic_reuse_audio_device=False, supertonic_volume_gain=1.0,
            supertonic_language="id", language="id", profile=False,
            supertonic_lead_pad_ms=50, supertonic_tail_pad_ms=100,
        )
        def synth(text, lang, path, cfg, cancel):
            create_wav(path)
            return True
        def player(path, cancel, cb):
            with wave.open(str(path), "rb") as wav:
                seen.append(wav.getnframes())
            return 0.01
        result = speak_supertonic_stream(
            iter(["Halo Satou."]), settings, threading.Event(),
            synth=synth, player=player,
        )
        self.assertTrue(result["complete"])
        self.assertEqual(seen, [240 + 1200 + 2400])


if __name__ == "__main__":
    unittest.main()
