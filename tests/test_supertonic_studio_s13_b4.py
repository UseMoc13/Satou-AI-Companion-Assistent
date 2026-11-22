import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch
import wave

import numpy as np

from satou.core.characters import character_profile
from satou.voice.voice_layers import Layer, VoiceLayers, layer_filter
from satou.voice.voice_dsp import mix
from satou.voice.voice_tone import tone, tone_wav
from satou.voice.studio_profiles import StudioProfile, defaults, load_profile, save_profile
from satou.voice.runtime_style import styled_player, render_style


class SupertonicStudioTests(unittest.TestCase):
    def test_both_characters_supertonic(self):
        self.assertTrue(all(character_profile(name).voice_backend == "supertonic"
                            for name in ("satou", "capri")))

    def test_old_presets_neutral_extra_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "preset.json"
            path.write_text(json.dumps({"schema": 1, "characters": {
                "capri": {"enabled": True, "pitch1": 2, "gain1": .3, "robot": 10}}}))
            p = load_profile(path, "capri")
            self.assertEqual((p.gain3, p.gain4, p.warmth_db, p.brightness_db, p.output_db), (0,)*5)
            self.assertTrue(p.enabled)
            self.assertEqual(p.robot, 10)
            self.assertEqual(p.gain1, .3)

    def test_save_extended_presets_independent(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "preset.json"
            save_profile(path, "satou", defaults("natural"))
            save_profile(path, "capri", defaults("four_layers"))
            self.assertEqual(load_profile(path, "satou"), defaults("natural"))
            self.assertEqual(load_profile(path, "capri"), defaults("four_layers"))

    def test_validate_bounds(self):
        for p in (StudioProfile(gain3=1.1), StudioProfile(pitch4=13),
                  StudioProfile(delay4=251), StudioProfile(brightness_db=7),
                  StudioProfile(output_db=float("nan"))):
            with self.assertRaises(ValueError):
                p.validate()
        with self.assertRaises(ValueError):
            VoiceLayers(extra=(Layer(0,0,0),)*3).validate()

    def test_four_layer_impulses(self):
        rate = 24000
        x = np.zeros(2400)
        x[10] = .2
        layers = VoiceLayers(True, Layer(0,10,.1), Layer(0,20,.2), "native",
                             (Layer(0,30,.3), Layer(0,40,.4)))
        y = mix(x, rate, layers)
        self.assertEqual(len(y), 3360)
        for offset, expected in ((0,.2),(240,.02),(480,.04),(720,.06),(960,.08)):
            self.assertAlmostEqual(y[10+offset], expected)

    def test_zero_extra_gain_no_processing(self):
        x = np.sin(np.arange(2400) / 20) * .1
        a = VoiceLayers(True, Layer(0,10,.1), Layer(0,20,.2), "native")
        b = VoiceLayers(True, a.first, a.second, "native", (Layer(12,250,0), Layer(-12,250,0)))
        np.testing.assert_array_equal(mix(x,24000,a), mix(x,24000,b))

    def test_ffmpeg_graph_uses_only_active_layers(self):
        p = StudioProfile(enabled=True, engine="builtin", gain3=.1, gain4=.1)
        self.assertIn("asplit=5", layer_filter(p.layers(),24000))
        self.assertIn("amix=inputs=5", layer_filter(p.layers(),24000))
        self.assertIn("asplit=3", layer_filter(StudioProfile(enabled=True,engine="builtin").layers(),24000))

    def test_neutral_tone_identity_and_boost_limited(self):
        x = np.array([-.9, .99, .1])
        np.testing.assert_array_equal(tone(x,24000), x)
        self.assertLessEqual(np.max(np.abs(tone(x,24000,output_db=6))), .945+1e-9)

    def test_tone_frequency_preference(self):
        rate = 24000
        t = np.arange(rate) / rate
        for freq, params in ((200, {"warmth_db": 6}), (5000, {"brightness_db": 6})):
            x = .1 * np.sin(2*np.pi*freq*t)
            y = tone(x,rate,**params)
            self.assertEqual(len(y),len(x))
            self.assertGreater(np.sqrt(np.mean(y[100:-100]**2)), 1.5*np.sqrt(np.mean(x[100:-100]**2)))

    def test_tone_only_preset_is_live(self):
        player = Mock(return_value=1.)
        with patch("satou.voice.runtime_style.render_style",return_value=Path("tone.wav")) as render:
            play=styled_player(None,"supertonic",player,preset=StudioProfile(warmth_db=2))
            play(Path("dry.wav"),threading.Event())
        render.assert_called_once()
        self.assertEqual(player.call_args.args[0],Path("tone.wav"))

    def test_render_wav_duration_and_peak(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root/"input.wav"
            x = np.rint(.2*np.sin(2*np.pi*220*np.arange(2400)/24000)*32767).astype("<i2")
            with wave.open(str(source),"wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(24000)
                f.writeframes(x.tobytes())
            result = render_style(source, root, StudioProfile(warmth_db=2, output_db=3))
            self.assertNotEqual(result,source)
            with wave.open(str(result),"rb") as f:
                self.assertEqual(f.getnframes(),2400)
                self.assertEqual(f.getframerate(),24000)
                self.assertLessEqual(np.max(np.abs(np.frombuffer(f.readframes(2400),dtype="<i2").astype(float)))/32768,.946)


if __name__ == "__main__":
    unittest.main()
