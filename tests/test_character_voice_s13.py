import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import wave

from satou.core.characters import character_profile
from satou.voice.voice_layers import Layer, VoiceLayers, layer_filter, apply_layers, wav_info
from satou.voice.kokoro_audition_worker import ROW_BYTES, REQUIRED, validate_pack


def sample(path):
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(24000)
        wav.writeframes(b"\x00\x00" * 2400)


class CharacterVoiceTests(unittest.TestCase):
    def test_distinct_character_profiles(self):
        satou, capri = character_profile("satou"), character_profile("capri")
        self.assertNotEqual(satou.personality, capri.personality)
        self.assertEqual(satou.voice_backend, "supertonic")
        self.assertEqual(satou.avatar_pack, "default")
        self.assertEqual(capri.avatar_pack, "capri-desktop")
        self.assertEqual(capri.speaker_id, 53)
        self.assertEqual(capri.voice_backend, "supertonic")
        self.assertEqual(capri.sample_language, "id")

    def test_unknown_character(self):
        with self.assertRaises(ValueError):
            character_profile("other")

    def test_off_bypasses_external_process(self):
        with patch("satou.voice.voice_layers.subprocess.run") as run:
            self.assertEqual(apply_layers("input.wav", "output.wav", VoiceLayers()), Path("input.wav"))
            run.assert_not_called()

    def test_layer_bounds(self):
        for layer in (Layer(13, 0, 1), Layer(2, -1, .4), Layer(0, 0, -1),
                      Layer(float("nan"), 1, .4), Layer(0, 251, .4)):
            with self.assertRaises(ValueError):
                layer.validate()

    def test_builtin_filter_mix(self):
        f = layer_filter(VoiceLayers(True), 24000)
        self.assertIn("asplit=3", f)
        self.assertIn("adelay=18", f)
        self.assertIn("adelay=35", f)
        self.assertIn("atempo=", f)
        self.assertIn("normalize=0", f)
        self.assertTrue(f.endswith("[out]"))

    def test_rubberband_preserve_formant(self):
        f = layer_filter(VoiceLayers(True, pitch_engine="rubberband"), 24000)
        self.assertIn("rubberband=tempo=1:pitch=", f)
        self.assertIn("formant=preserved", f)
        self.assertNotIn("asetrate", f)

    def test_wav_validation(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "input.wav"
            sample(p)
            self.assertEqual(wav_info(p), (24000, 2400))

    def test_never_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "input.wav"
            sample(p)
            with self.assertRaises(ValueError):
                apply_layers(p, p, VoiceLayers(True))

    def test_missing_pack(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            validate_pack(d, 53)

    def test_empty_speaker_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for name in REQUIRED:
                p = root / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"1")
            with (root / "voices.bin").open("wb") as f:
                f.truncate(54 * ROW_BYTES)
            with self.assertRaises(ValueError):
                validate_pack(root, 53)
            with (root / "voices.bin").open("r+b") as f:
                f.seek(53 * ROW_BYTES)
                f.write(b"1")
            self.assertEqual(validate_pack(root, 53), root.resolve())


if __name__ == "__main__":
    unittest.main()
