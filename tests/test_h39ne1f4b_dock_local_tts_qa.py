"""NE1F.4B focused no-network tests for dock context and long local speech.

No synthetic test reads screenshots, personal memory, files other than source
contracts or connects Groq/Ollama. The full model answer remains unchanged.
"""
from dataclasses import dataclass
from pathlib import Path
import re
import threading
import unittest
from unittest.mock import patch

from satou.core.capri_conversation_pacing_h39ne1f4 import (
    public_conversation_hint, public_compact_hint,
)
from satou.core.groq_personality_ab_h39 import (
    CURRENT, CHARACTER_FIRST, CONTEXT_AWARE, persona_for,
)
from satou.core.groq_chat_gateway_h39 import cloud_text_allowed
from satou.voice.local_reply_audio_pacing_h39ne1f4b import (
    smooth_local_capri_audio,
)
from satou.voice.supertonic_audio import CoalescingAccumulator
from satou.voice.engine import VoiceEngine


@dataclass(frozen=True)
class Cfg:
    character_id: str = "capri"
    tts_backend: str = "supertonic"
    capri_local_tts_smooth: bool = True
    capri_emotional_voice_mode: str = "off"
    llm_streaming: bool = True
    supertonic_live_stream: bool = True
    supertonic_min_chunk_chars: int = 0
    tts_chunk_chars: int = 145
    supertonic_speed: float = 1.05
    profile: bool = False


LONG_REPLY = ("Optimasi query PostgreSQL dimulai dari analisis query nyata. "
              "Gunakan EXPLAIN dan cek indeks yang relevan. " * 7)


class DockResponseTests(unittest.TestCase):
    def test_current_dock_hint_acknowledges_without_os_question(self):
        hint = public_conversation_hint("sedang duduk di dock")
        for marker in ("dock aplikasi desktop", "bukan dermaga",
                       "Jangan karang laut", "satu kalimat",
                       "jangan bertanya OS"):
            self.assertIn(marker, hint)
        self.assertNotIn("tanyakan dock yang mana", hint)

    def test_compact_bc_hint_is_not_platform_interrogation(self):
        hint = public_compact_hint("sedang duduk di dock")
        self.assertIn("dock aplikasi desktop", hint)
        self.assertIn("bukan dermaga", hint)
        self.assertIn("tanya OS/lokasi", hint)
        self.assertIn("posisi avatar", hint)

    def test_all_cloud_personas_remain_bounded_and_private(self):
        for mode in ("normal", "formal", "santai", "tegas",
                     "playful", "sarkastis"):
            for variant in (CURRENT, CHARACTER_FIRST, CONTEXT_AWARE):
                with self.subTest(mode=mode, variant=variant):
                    p = persona_for(variant, "capri",
                                    latest_text="sedang duduk di dock",
                                    dialogue_tone=mode)
                    self.assertLessEqual(len(p), 550)
                    self.assertNotIn("PRIVATE-LOCAL-CONTEXT", p)
                    self.assertIn("dock aplikasi desktop", p.lower())

    def test_existing_database_word_is_still_privacy_blocked(self):
        self.assertFalse(cloud_text_allowed(
            "jelaskan optimasi database PostgreSQL secara rinci"))
        self.assertTrue(cloud_text_allowed(
            "jelaskan pengertian indeks secara umum"))

    def test_boredom_is_not_auto_menu(self):
        h = public_conversation_hint("aku bosan nih")
        self.assertIn("Jangan langsung menawarkan menu pilihan", h)


class LocalAudioSettingsTests(unittest.TestCase):
    def test_long_privacy_local_answer_coalesces_only_short_chunks(self):
        cfg = Cfg()
        smooth = smooth_local_capri_audio(cfg, "qwen-local-privacy", LONG_REPLY)
        self.assertIsNot(smooth, cfg)
        self.assertEqual(smooth.supertonic_min_chunk_chars, 60)
        self.assertEqual(cfg.supertonic_min_chunk_chars, 0)
        self.assertEqual(smooth.supertonic_speed, 1.05)

    def test_prior_custom_minimum_is_not_overridden(self):
        cfg = Cfg(supertonic_min_chunk_chars=75)
        self.assertIs(
            smooth_local_capri_audio(cfg, "qwen-local-privacy", LONG_REPLY),
            cfg)

    def test_off_switch_and_non_local_routes_unchanged(self):
        for cfg, backend in (
            (Cfg(capri_local_tts_smooth=False), "qwen-local-privacy"),
            (Cfg(character_id="satou"), "qwen-local-privacy"),
            (Cfg(tts_backend="piper"), "qwen-local-privacy"),
            (Cfg(supertonic_live_stream=False), "qwen-local-privacy"),
            (Cfg(llm_streaming=False), "qwen-local-privacy"),
            (Cfg(), "groq"),
            (Cfg(), "local-avatar"),
        ):
            with self.subTest(cfg=cfg, backend=backend):
                self.assertIs(
                    smooth_local_capri_audio(cfg, backend, LONG_REPLY), cfg)

    def test_short_answer_and_bad_metadata_unaffected(self):
        cfg = Cfg()
        self.assertIs(
            smooth_local_capri_audio(cfg, "qwen-local-privacy", "Halo!"), cfg)
        self.assertIs(
            smooth_local_capri_audio(cfg, "qwen-local-privacy", None), cfg)
        self.assertIs(
            smooth_local_capri_audio(cfg, "qwen-local-privacy", LONG_REPLY[:399]),
            cfg)

    def test_preserves_valid_max_min_chunk_contract(self):
        for chunk, old in ((40, 0), (145, 0), (200, 59),
                           (280, 75)):
            with self.subTest(chunk=chunk, old=old):
                cfg = Cfg(tts_chunk_chars=chunk,
                          supertonic_min_chunk_chars=old)
                new = smooth_local_capri_audio(
                    cfg, "qwen-local-privacy", LONG_REPLY)
                self.assertLessEqual(new.supertonic_min_chunk_chars, chunk)
                self.assertGreaterEqual(new.supertonic_min_chunk_chars, old)

    def test_invalid_chunk_settings_fail_closed(self):
        for chunk, minimum in ((20, 0), (300, 0), (145, -1),
                               (145, 190), (145, "oops")):
            with self.subTest(chunk=chunk, minimum=minimum):
                cfg = Cfg(tts_chunk_chars=chunk,
                          supertonic_min_chunk_chars=minimum)
                self.assertIs(
                    smooth_local_capri_audio(
                        cfg, "qwen-local-privacy", LONG_REPLY), cfg)

    def test_coalescing_reduces_tiny_phrases_without_deleting_speech(self):
        sample = "Indeks mempercepat pencarian data. " * 12
        def chunks(minimum):
            acc = CoalescingAccumulator(
                max_chars=145, min_chars=minimum,
                tail_aware=True, fast_opening=True)
            out = []
            for token in re.findall(r"\S+\s*|\s+", sample):
                out.extend(acc.feed(token))
            out.extend(acc.finish())
            return out
        a, b = chunks(0), chunks(60)
        self.assertLess(len(b), len(a))
        self.assertEqual(re.sub(r"\s+", "", " ".join(a)),
                         re.sub(r"\s+", "", " ".join(b)))

    def test_voice_engine_passes_full_original_reply_to_supertonic(self):
        engine = VoiceEngine.__new__(VoiceEngine)
        engine.settings = Cfg()
        engine.events = type("Events", (), {"put": lambda self, v: None})()
        seen = []
        def fake_stream(tokens, settings, cancel, **kwargs):
            seen.append(("".join(tokens),
                         settings.supertonic_min_chunk_chars))
            return {"answer": "", "complete": True, "chunks": 0}
        with patch("satou.voice.supertonic_live.speak_supertonic_stream",
                   side_effect=fake_stream), patch(
                "satou.voice.voice_profiles.selected_piper_model",
                return_value=None):
            engine._speak_gui_answer(
                "chat-synthetic", LONG_REPLY, threading.Event(), None,
                user_text="jelaskan optimasi database PostgreSQL secara rinci",
                reply_backend="qwen-local-privacy")
        self.assertEqual(seen, [(LONG_REPLY, 60)])

    def test_groq_reply_keeps_normal_audio_chunk_configuration(self):
        engine = VoiceEngine.__new__(VoiceEngine)
        engine.settings = Cfg()
        engine.events = type("Events", (), {"put": lambda self, v: None})()
        seen = []
        with patch("satou.voice.supertonic_live.speak_supertonic_stream",
                   side_effect=lambda tokens, settings, cancel, **kwargs:
                        seen.append(settings.supertonic_min_chunk_chars)), patch(
                "satou.voice.voice_profiles.selected_piper_model",
                return_value=None):
            engine._speak_gui_answer(
                "chat-synthetic", LONG_REPLY, threading.Event(), None,
                user_text="aku bosan nih", reply_backend="groq")
        self.assertEqual(seen, [0])

    def test_native_ui_settings_are_bool_and_default_false(self):
        root = Path(__file__).resolve().parents[1]
        env = (root / "apps/satou-desktop/SafeEnvSettings.cs").read_text("utf-8")
        ui = (root / "apps/satou-desktop/SettingsForm.cs").read_text("utf-8")
        cfg = (root / "satou/settings.py").read_text("utf-8")
        self.assertIn('["SATOU_CAPRI_LOCAL_TTS_SMOOTH"] = "false"', env)
        self.assertIn('"SATOU_CAPRI_LOCAL_TTS_SMOOTH" or "SATOU_PROFILE"', env)
        self.assertIn('("SATOU_CAPRI_LOCAL_TTS_SMOOTH"', ui)
        self.assertIn('new[] {"false", "true"}', ui)
        self.assertIn('_flag("SATOU_CAPRI_LOCAL_TTS_SMOOTH", False)', cfg)


if __name__ == "__main__":
    unittest.main()
