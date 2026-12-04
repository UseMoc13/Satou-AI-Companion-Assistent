"""H39-NE1F.6: offline, synthetic Capri typed-chat spoken-preview QA."""
from __future__ import annotations

import threading
from pathlib import Path
from types import SimpleNamespace
import unittest

from satou.voice.capri_chat_speech_h39ne1f6 import plan_capri_chat_speech

ROOT = Path(__file__).resolve().parents[1]


def settings(mode="full", char="capri"):
    return SimpleNamespace(
        character_id=char, capri_chat_speech_mode=mode, profile=False,
    )


class CapriChatSpeechTests(unittest.TestCase):
    def test_legacy_default_and_full_are_untouched(self):
        answer = "EXPLAIN (ANALYZE, BUFFERS)\n" * 80
        self.assertEqual(plan_capri_chat_speech(settings(), answer), (answer, "full"))
        self.assertEqual(
            plan_capri_chat_speech(SimpleNamespace(character_id="capri"), answer),
            (answer, "full"),
        )

    def test_smart_summary_is_extractive_not_a_model_generated_claim(self):
        answer = (
            "Optimasi PostgreSQL sebaiknya dimulai dengan pengukuran query yang "
            "benar-benar lambat, bukan menambah index untuk semua kolom.\n"
            "Gunakan EXPLAIN (ANALYZE, BUFFERS) pada query terpilih dan cek statistik.\n"
            "Sesuaikan indeks dengan pola filter dan join yang terbukti.\n"
            + "Periksa juga statistik dan pola workload sebelum menaikkan memori.\n" * 12
            + "\n" + chr(96) * 3 + "sql\n"
            "SELECT KODE_RAHASIA FROM private_table;\n" + chr(96) * 3 + "\n"
        )
        self.assertGreater(len(answer), 480)
        spoken, mode = plan_capri_chat_speech(settings("smart_summary"), answer)
        self.assertEqual(mode, "smart_summary")
        self.assertIn("Ini cuplikan jawabanku.", spoken)
        self.assertIn("Optimasi PostgreSQL", spoken)
        self.assertIn("Penjelasan lengkapnya ada di chat.", spoken)
        self.assertNotIn("KODE_RAHASIA", spoken)
        self.assertLess(len(spoken), 430)
        self.assertEqual(answer.count("Periksa juga"), 12)

    def test_small_answers_stay_verbatim_in_smart_summary_mode(self):
        for text in ("Aku di sini, mau ngobrol apa?", "SQL itu bahasa query."):
            self.assertEqual(
                plan_capri_chat_speech(settings("smart_summary"), text),
                (text, "full"),
            )

    def test_chat_only_suppresses_tts_but_not_original_answer(self):
        answer = "Dokumentasi lengkap " * 60
        self.assertEqual(
            plan_capri_chat_speech(settings("chat_only"), answer),
            ("", "chat_only"),
        )
        # Actual engine integration: exits BEFORE importing any TTS backend.
        from satou.voice.engine import VoiceEngine
        worker = VoiceEngine.__new__(VoiceEngine)
        worker.settings = settings("chat_only")
        worker._speak = lambda *args, **kwargs: self.fail("Audio must be skipped")
        VoiceEngine._speak_gui_answer(
            worker, "chat-abcdef", answer, threading.Event(), object(),
            user_text="jelaskan database", reply_backend="qwen-local-privacy",
        )

    def test_no_extractable_prose_falls_back_to_legacy_full(self):
        tick = chr(96) * 3
        answer = tick + "sql\n" + "SELECT 1;\n" * 90 + tick + "\n"
        self.assertEqual(
            plan_capri_chat_speech(settings("smart_summary"), answer),
            (answer, "full"),
        )

    def test_unexpected_config_is_legacy_full_and_satou_unchanged(self):
        answer = "Sebuah jawaban " * 80
        for mode in ("invalid", "", "SMART_SUMMARY", None, True):
            self.assertEqual(
                plan_capri_chat_speech(settings(mode), answer), (answer, "full"),
            )
        for mode in ("smart_summary", "chat_only"):
            self.assertEqual(
                plan_capri_chat_speech(settings(mode, char="satou"), answer),
                (answer, "full"),
            )

    def test_source_contract_prevents_chat_overwrite_and_cloud_rewrite(self):
        engine = (ROOT / "satou/voice/engine.py").read_text(encoding="utf-8")
        gateway = (ROOT / "satou/core/groq_chat_gateway_h39.py").read_text(
            encoding="utf-8")
        self.assertIn("plan_capri_chat_speech(self.settings, answer)", engine)
        self.assertIn("feed.publish_result(request_id, answer)", engine)
        self.assertIn('"qwen-local-privacy"', gateway)
        self.assertIn("if not cloud_text_allowed(text):", gateway)
        self.assertNotIn("plan_capri_chat_speech", gateway)

    def test_local_technical_depth_respects_privacy_and_user_intent(self):
        from satou.core.capri_technical_style_h39ne1f5 import technical_delivery
        prompt = "jelaskan optimasi database PostgreSQL secara rinci"
        cfg = settings()
        _, kind, budget = technical_delivery(cfg, prompt)
        self.assertEqual((kind, budget), ("technical_detailed", 320))
        for depth, cap in (("focused", 240), ("auto", 320),
                           ("extended", 480), ("invalid", 320)):
            cfg.capri_technical_depth = depth
            hint, kind, budget = technical_delivery(cfg, prompt)
            self.assertEqual((kind, budget), ("technical_detailed", cap))
            self.assertIn("EXPLAIN (ANALYZE, BUFFERS)", hint)
        cfg.capri_technical_depth = "extended"
        self.assertEqual(
            technical_delivery(cfg, "jelaskan Python")[2], 256)
        self.assertEqual(
            technical_delivery(cfg, "aku bosan nih")[2], 160)
        cfg.capri_technical_style = "off"
        self.assertEqual(technical_delivery(cfg, prompt), ("", "off", 160))
        cfg.capri_technical_style = "adaptive"
        cfg.character_id = "satou"
        self.assertEqual(technical_delivery(cfg, prompt), ("", "off", 160))

    def test_native_settings_use_closed_enum(self):
        settings_src = (ROOT / "satou/settings.py").read_text(encoding="utf-8")
        safe_src = (ROOT / "apps/satou-desktop/SafeEnvSettings.cs").read_text(
            encoding="utf-8")
        ui_src = (ROOT / "apps/satou-desktop/SettingsForm.cs").read_text(
            encoding="utf-8")
        self.assertIn('"SATOU_CAPRI_CHAT_SPEECH_MODE", "full"', settings_src)
        self.assertIn('["SATOU_CAPRI_CHAT_SPEECH_MODE"] = "full"', safe_src)
        self.assertIn(
            '"SATOU_CAPRI_CHAT_SPEECH_MODE" => value is "full" or '
            '"smart_summary" or "chat_only"', safe_src,
        )
        self.assertIn('new[] {"full", "smart_summary", "chat_only", "guided"}', ui_src)
        self.assertIn('"SATOU_CAPRI_TECHNICAL_DEPTH", "auto"', settings_src)
        self.assertIn('["SATOU_CAPRI_TECHNICAL_DEPTH"] = "auto"', safe_src)
        self.assertIn(
            '"SATOU_CAPRI_TECHNICAL_DEPTH" => value is "auto" or '
            '"focused" or "extended"', safe_src,
        )
        self.assertIn('new[] {"auto", "focused", "extended"}', ui_src)


if __name__ == "__main__":
    unittest.main()
