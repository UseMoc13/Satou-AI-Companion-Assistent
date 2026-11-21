import tempfile
import unittest
from pathlib import Path
import numpy as np

from satou.voice.voice_layers import Layer, VoiceLayers
from satou.voice.voice_dsp import pitch_shift, mix, limit
from satou.voice.studio_profiles import StudioProfile, defaults, load_profile, save_profile


class VoiceStudioTests(unittest.TestCase):
    def test_dry_signal_unchanged(self):
        x = np.linspace(-.2, .2, 1000)
        np.testing.assert_array_equal(mix(x, 24000, VoiceLayers()), x)

    def test_exact_delays_and_gain(self):
        x = np.zeros(2400)
        x[10] = .1
        p = VoiceLayers(True, Layer(0, 25, .4), Layer(0, 50, .2), "native")
        y = mix(x, 24000, p)
        self.assertEqual(len(y), 3600)
        self.assertAlmostEqual(y[10], .1)
        self.assertAlmostEqual(y[610], .04)
        self.assertAlmostEqual(y[1210], .02)

    def test_limiter_preserves_quiet_and_caps_loud(self):
        x = np.array([.1, -.2, .3])
        np.testing.assert_array_equal(limit(x, 24000), x)
        y = limit(np.array([0., 1.8, -1.9, 0.]), 24000)
        self.assertLessEqual(np.max(np.abs(y)), .945 + 1e-10)

    def test_pitch_frequency_and_length(self):
        rate = 24000
        x = .25 * np.sin(2 * np.pi * 220 * np.arange(rate) / rate)
        for semitones in (2., -2.5):
            y = pitch_shift(x, rate, semitones)
            self.assertEqual(len(y), len(x))
            segment = y[4800:19200]
            freq = np.argmax(np.abs(np.fft.rfft(segment * np.hanning(len(segment))))) * rate / len(segment)
            self.assertLess(abs(freq - 220 * 2 ** (semitones / 12)), 5)

    def test_speed_duration(self):
        x = np.sin(np.arange(24000) / 20) * .2
        self.assertEqual(len(pitch_shift(x, 24000, 0, 1.2)), 20000)

    def test_capri_defaults(self):
        p = defaults()
        self.assertFalse(p.enabled)
        self.assertEqual((p.pitch1, p.pitch2, p.delay1, p.delay2), (2., -2.5, 25, 25))
        self.assertEqual(p.engine, "native")

    def test_soft_preset(self):
        p = defaults("soft")
        self.assertTrue(p.enabled)
        self.assertEqual(p.gain1, .15)

    def test_separate_saved_profiles(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "preset.json"
            save_profile(path, "satou", defaults("soft"))
            save_profile(path, "capri", StudioProfile(main_pitch=2))
            self.assertEqual(load_profile(path, "satou"), defaults("soft"))
            self.assertEqual(load_profile(path, "capri").main_pitch, 2)

    def test_invalid_preset(self):
        for p in (StudioProfile(speed=200), StudioProfile(main_pitch=7),
                  StudioProfile(gain1=float("nan")), StudioProfile(engine="bad")):
            with self.assertRaises(ValueError):
                p.validate()

    def test_unknown_character(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                save_profile(Path(d) / "x.json", "other", defaults())

    def test_silence(self):
        y = pitch_shift(np.zeros(4800), 24000, 2)
        self.assertTrue(np.all(y == 0))


if __name__ == "__main__":
    unittest.main()
