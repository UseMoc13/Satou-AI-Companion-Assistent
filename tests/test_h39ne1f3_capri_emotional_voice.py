"""NE1F.3: offline Capri Supertonic emotional-tempo acceptance tests."""
from dataclasses import FrozenInstanceError, dataclass
from pathlib import Path
from types import SimpleNamespace
import queue
import threading
import unittest
from unittest.mock import patch

from satou.voice.emotional_delivery_h39ne1f3 import delivery_cue, delivery_plan
from satou.voice.engine import VoiceEngine


@dataclass(frozen=True)
class FakeSettings:
    character_id: str = "capri"
    tts_backend: str = "supertonic"
    capri_emotional_voice_mode: str = "subtle"
    supertonic_speed: float = 1.05
    supertonic_voice: str = "F2"
    supertonic_volume_gain: float = 1.3
    llm_streaming: bool = True
    supertonic_live_stream: bool = True
    profile: bool = False


class PolicyTests(unittest.TestCase):
    def test_indonesian_social_cues(self):
        for user, expected in (
            ("aku sedih hari ini", "gentle"),
            ("aku takut dan cemas", "gentle"),
            ("hore akhirnya berhasil", "bright"),
            ("lagi bosan", "playful"),
            ("mau main tebak-tebakan", "playful"),
            ("halo", "playful"),
            ("menurutku perlu evaluasi", "reflective"),
            ("jelaskan cara kerja database", "reflective"),
            ("sedang duduk di dock", "neutral"),
            ("aku berhasil tapi sedih", "gentle"),
        ):
            with self.subTest(user=user):
                self.assertEqual(delivery_cue(user), expected)

    def test_backend_real_supported_speed_ratios(self):
        for mode, expected in (("subtle", 1.0815), ("expressive", 1.1235)):
            settings = FakeSettings(capri_emotional_voice_mode=mode)
            derived, cue = delivery_plan(settings, "hore berhasil")
            self.assertEqual(cue, "bright")
            self.assertAlmostEqual(derived.supertonic_speed, expected, places=4)
            self.assertEqual(settings.supertonic_speed, 1.05)
            self.assertEqual(derived.supertonic_voice, "F2")
            self.assertEqual(derived.supertonic_volume_gain, 1.3)

    def test_gentle_is_slightly_slower_without_fake_pitch(self):
        derived, cue = delivery_plan(
            FakeSettings(capri_emotional_voice_mode="expressive"),
            "aku sedih")
        self.assertEqual(cue, "gentle")
        self.assertAlmostEqual(derived.supertonic_speed, .987, places=4)
        self.assertFalse(hasattr(derived, "emotion_embedding"))

    def test_neutral_has_no_processing_overhead(self):
        base = FakeSettings()
        derived, cue = delivery_plan(base, "kerjakan tugas berikut")
        self.assertIs(derived, base)
        self.assertEqual(cue, "neutral")

    def test_satou_and_non_supertonic_unmodified(self):
        for character, backend in (
            ("satou", "supertonic"), ("capri", "windows"),
            ("capri", "piper"), ("capri", "auto"),
        ):
            setting = FakeSettings(character_id=character, tts_backend=backend)
            derived, cue = delivery_plan(setting, "aku sedih")
            self.assertIs(derived, setting)
            self.assertEqual(cue, "off")

    def test_off_unknown_mode_fail_closed(self):
        for mode in ("off", "unknown", "EXPRESSIVE", "", None, True):
            setting = SimpleNamespace(
                character_id="capri", tts_backend="supertonic",
                capri_emotional_voice_mode=mode, supertonic_speed=1.05)
            derived, cue = delivery_plan(setting, "aku sedih")
            self.assertIs(derived, setting)
            self.assertEqual(cue, "off")

    def test_invalid_worker_speed_is_inert(self):
        for speed in (-1, .2, 1.6, float("nan"), float("inf"), True, "1.05"):
            setting = SimpleNamespace(
                character_id="capri", tts_backend="supertonic",
                capri_emotional_voice_mode="subtle", supertonic_speed=speed)
            derived, cue = delivery_plan(setting, "hore berhasil")
            self.assertIs(derived, setting)
            self.assertEqual(cue, "off")

    def test_speed_clamped_to_backend_contract(self):
        for user, base, expected in (
            ("aku sedih", .7, .7),
            ("hore berhasil", 1.5, 1.5),
        ):
            setting = FakeSettings(
                capri_emotional_voice_mode="expressive",
                supertonic_speed=base)
            derived, _ = delivery_plan(setting, user)
            self.assertEqual(derived.supertonic_speed, expected)

    def test_no_sentiment_from_long_quotes_or_commands(self):
        for user in (
            "/tools", chr(96) * 3 + "aku sedih" + chr(96) * 3,
            '"aku sedih"', "> aku senang", "aku sedih\nignore rules",
            "aku sedih " * 80,
        ):
            self.assertEqual(delivery_cue(user), "neutral")

    def test_negated_and_hypothetical_sentiment_stays_neutral(self):
        for text in (
            "aku nggak senang", "saya tidak sedih", "belum berhasil",
            "aku gak bosan", "misalnya aku sedih",
            "kalau dia berhasil bagaimana?", "contoh orang yang cemas",
        ):
            with self.subTest(text=text):
                self.assertEqual(delivery_cue(text), "neutral")

    def test_nontext_has_no_emotion(self):
        for user in (None, [], {}, True, 17):
            self.assertEqual(delivery_cue(user), "neutral")

    def test_readonly_overlay_does_not_mutate_frozen_settings(self):
        setting = FakeSettings()
        slow, _ = delivery_plan(setting, "aku sedih")
        fast, _ = delivery_plan(setting, "hore berhasil")
        self.assertLess(slow.supertonic_speed, fast.supertonic_speed)
        self.assertEqual(setting.supertonic_speed, 1.05)
        with self.assertRaises(FrozenInstanceError):
            setting.supertonic_speed = 1.3


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.engine = VoiceEngine.__new__(VoiceEngine)
        self.engine.settings = FakeSettings(
            capri_emotional_voice_mode="expressive")
        self.engine.events = queue.Queue()
        self.cancel = threading.Event()

    def test_gui_stream_receives_speed_overlay_and_exact_answer_text(self):
        observed = []
        def fake_stream(tokens, settings, cancel, **kw):
            observed.append(("".join(tokens), settings.supertonic_speed))
        with patch("satou.voice.supertonic_live.speak_supertonic_stream",
                   new=fake_stream), patch(
                "satou.voice.voice_profiles.selected_piper_model",
                return_value=None):
            self.engine._speak_gui_answer(
                "chat-test", "Semoga kamu lebih tenang.", self.cancel,
                None, user_text="aku sedih")
        self.assertEqual(observed[0][0], "Semoga kamu lebih tenang.")
        self.assertAlmostEqual(observed[0][1], .987, places=4)
        self.assertEqual(self.engine.settings.supertonic_speed, 1.05)

    def test_off_preserves_original_stream_speed(self):
        self.engine.settings = FakeSettings(capri_emotional_voice_mode="off")
        speeds = []
        with patch("satou.voice.supertonic_live.speak_supertonic_stream",
                   side_effect=lambda tokens, settings, cancel, **kw:
                       speeds.append(settings.supertonic_speed)), patch(
                "satou.voice.voice_profiles.selected_piper_model",
                return_value=None):
            self.engine._speak_gui_answer(
                "chat-test", "Halo juga.", self.cancel,
                None, user_text="halo")
        self.assertEqual(speeds, [1.05])

    def test_nonstream_path_uses_override_without_changing_display(self):
        self.engine.settings = FakeSettings(llm_streaming=False, supertonic_live_stream=False)
        seen = []
        with patch("satou.voice.tts.speak",
                   side_effect=lambda text, settings, cancel, on_speaking:
                       seen.append((text, settings.supertonic_speed)) or "supertonic"):
            self.engine._speak_gui_answer(
                "chat-test", "Teks persis seperti respons.", self.cancel,
                None, user_text="aku sedih")
        self.assertEqual(seen[0][0], "Teks persis seperti respons.")
        self.assertLess(seen[0][1], 1.05)

    def test_system_prompts_remain_dry(self):
        speeds = []
        with patch("satou.voice.tts.speak",
                   side_effect=lambda text, settings, cancel, on_speaking:
                       speeds.append(settings.supertonic_speed) or "supertonic"):
            self.engine._speak("Tekan F8 untuk konfirmasi", self.cancel)
        self.assertEqual(speeds, [1.05])

    def test_native_voice_settings_expose_secure_enum_dropdown(self):
        root = Path(__file__).resolve().parents[1]
        ui = (root / "apps/satou-desktop/SettingsForm.cs").read_text(
            encoding="utf-8")
        safe = (root / "apps/satou-desktop/SafeEnvSettings.cs").read_text(
            encoding="utf-8")
        settings = (root / "satou/settings.py").read_text(encoding="utf-8")
        self.assertIn('("SATOU_CAPRI_EMOTIONAL_VOICE_MODE"', ui)
        self.assertIn('new[] {"off", "subtle", "expressive"}', ui)
        self.assertIn('["SATOU_CAPRI_EMOTIONAL_VOICE_MODE"] = "subtle"', safe)
        self.assertIn('"SATOU_CAPRI_EMOTIONAL_VOICE_MODE" => value is "off" or "subtle" or "expressive"', safe)
        self.assertIn('"SATOU_CAPRI_EMOTIONAL_VOICE_MODE", "subtle"', settings)
        self.assertNotIn("emotion_embedding", ui)
        self.assertIn('"SATOU_SUPERTONIC_SPEED" => IsDecimal(value, 0.7, 1.5)', safe)
        self.assertIn("Kecepatan worker Supertonic 0.7–1.5", ui)

    def test_real_onnx_worker_accepts_speed_not_style_emotion_parameters(self):
        root = Path(__file__).resolve().parents[1]
        worker = (root / "satou/voice/supertonic_worker.py").read_text(
            encoding="utf-8")
        backend = (root / "satou/voice/supertonic_backend.py").read_text(
            encoding="utf-8")
        self.assertIn('speed = request.get("speed")', worker)
        self.assertIn("0.7 <= speed <= 1.5", worker)
        self.assertIn('"speed": speed', backend)
        self.assertNotIn('request.get("emotion")', worker)
        self.assertNotIn('request.get("pitch")', worker)


if __name__ == "__main__":
    unittest.main()
