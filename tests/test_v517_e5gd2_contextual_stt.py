"""Offline E5g-d2 STT context gates: no audio hardware, LLM or internet."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import sys
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.voice.contextual_stt import (
    MAX_PROMPT_CHARS,
    SessionSTTHints,
    append_topic_hints,
    selective_review_reason,
    topic_from_verified_text,
    valid_context_topic,
)
from satou.voice.engine import VoiceEngine, VoicePhase


def engine_settings(*, hints=False, topic="auto", selective=False,
                    review_all=False, confirmation=True):
    return SimpleNamespace(
        name="Satou",
        language="id",
        stt_model="base", stt_device="cpu", stt_compute="int8",
        stt_beam=5, stt_normalize=False,
        stt_prompt="Satou, Ollama, Python, Windows.",
        stt_min_logprob=-1.2,
        stt_phrase_correction=False,
        stt_context_hints_enabled=hints,
        stt_context_topic=topic,
        stt_selective_review_enabled=selective,
        voice_confirmation=confirmation,
        voice_spoken_confirmation=False,
        voice_typed_correction_enabled=True,
        voice_review_all=review_all,
        voice_confirm_logprob=-0.85,
        tts_backend="windows",
        piper_model="", llm_streaming=False,
        profile=False,
    )


def voice(**kwargs):
    s = engine_settings(**kwargs)
    assistant = SimpleNamespace(
        settings=s,
        reply=Mock(return_value=("Jawaban Satou.", "chat")),
    )
    e = VoiceEngine(assistant)
    e.phase = VoicePhase.PROCESSING
    return e, assistant


class PromptSelectionTests(unittest.TestCase):
    def test_optout_keeps_exact_whisper_initial_prompt(self):
        hints = SessionSTTHints(enabled=False, topic="programming")
        self.assertEqual(hints.prompt_for_next_utterance("Custom. Java."),
                         "Custom. Java.")

    def test_none_and_auto_unverified_no_extra_hints(self):
        for topic in ("none", "auto"):
            with self.subTest(topic=topic):
                hints = SessionSTTHints(enabled=True, topic=topic)
                self.assertEqual(hints.prompt_for_next_utterance("Halo."),
                                 "Halo.")

    def test_programming_optin_adds_canonical_terms(self):
        hints = SessionSTTHints(enabled=True, topic="programming")
        prompt = hints.prompt_for_next_utterance("Satou, Python.")
        self.assertIn("Java", prompt)
        self.assertIn("JavaScript", prompt)
        self.assertIn("PostgreSQL", prompt)
        self.assertNotIn("Hollow Knight", prompt)
        self.assertLessEqual(len(prompt), MAX_PROMPT_CHARS)

    def test_games_optin_adds_known_title_not_programming(self):
        prompt = SessionSTTHints(enabled=True, topic="games").prompt_for_next_utterance(
            "Satou."
        )
        self.assertIn("Hollow Knight", prompt)
        self.assertIn("Silksong", prompt)
        self.assertNotIn("JavaScript", prompt)

    def test_no_java_duplicate_and_no_java_javascript_substring_confusion(self):
        prompt = append_topic_hints("Satou, JavaScript.", "programming")
        self.assertIn("Satou, JavaScript.", prompt)
        self.assertIn("Java, ", prompt)
        self.assertEqual(prompt.count("JavaScript"), 1)

    def test_very_long_manual_prompt_is_unmodified(self):
        raw = "User configured " + ("x" * 300)
        self.assertEqual(append_topic_hints(raw, "games"), raw)

    def test_empty_or_nontext_prompt_has_no_hint_injection(self):
        self.assertEqual(append_topic_hints("", "games"), "")
        self.assertEqual(append_topic_hints(None, "games"), "")

    def test_prompt_never_exceeds_budget_for_near_limit_base(self):
        original = "X" * (MAX_PROMPT_CHARS - 5)
        self.assertEqual(append_topic_hints(original, "games"), original)

    def test_invalid_domain_config_fails_closed(self):
        for x in ("coding", "PROGRAMMING", "", None, [], 5):
            with self.subTest(x=x), self.assertRaises(ValueError):
                valid_context_topic(x)

    def test_unknown_and_mixed_verified_topic_never_assumed(self):
        self.assertIsNone(topic_from_verified_text("Halo!"))
        self.assertIsNone(topic_from_verified_text("Saya bicara Java dan Hollow Knight"))
        self.assertIsNone(topic_from_verified_text("ZELE"))
        self.assertIsNone(topic_from_verified_text("Apakah kamu tahu game ZELE?"))
        self.assertIsNone(topic_from_verified_text("Saya suka game baru."))
        self.assertIsNone(topic_from_verified_text("x" * 501))

    def test_verified_specific_topic_detection(self):
        self.assertEqual(topic_from_verified_text(
            "Apa perbedaan Python dengan Java?"), "programming")
        self.assertEqual(topic_from_verified_text(
            "Apakah kamu tahu Hollow Knight?"), "games")

    def test_auto_only_responds_to_explicit_verified_turn(self):
        hints = SessionSTTHints(enabled=True, topic="auto")
        hints.note_confirmed("Java dan JavaScript")
        self.assertIn("JavaScript", hints.prompt_for_next_utterance("Satou."))
        self.assertIn("JavaScript", hints.prompt_for_next_utterance("Satou."))
        self.assertEqual(hints.prompt_for_next_utterance("Satou."), "Satou.")

    def test_unrelated_confirmation_does_not_extend_context_indefinitely(self):
        hints = SessionSTTHints(enabled=True, topic="auto")
        hints.note_confirmed("Game Hollow Knight")
        hints.note_confirmed("Halo")
        self.assertIn("Hollow Knight", hints.prompt_for_next_utterance("Satou."))
        self.assertEqual(hints.prompt_for_next_utterance("Satou."), "Satou.")

    def test_optout_does_not_record_confirmed_topic(self):
        hints = SessionSTTHints(enabled=False, topic="auto")
        hints.note_confirmed("Java dan JavaScript")
        self.assertIsNone(hints._confirmed_topic)


class ConservativeReviewTests(unittest.TestCase):
    def test_observed_comparison_unknown_term_is_held(self):
        self.assertEqual(selective_review_reason(
            "Apa perbedaan Python dengan jawabah?"
        ), "ambiguous_comparison_term")

    def test_observed_jafa_script_comparison_is_held(self):
        self.assertEqual(selective_review_reason(
            "Apa perbedaan Jafa Script dan Java?"
        ), "ambiguous_comparison_term")

    def test_java_scrape_comparison_is_held_not_rewritten(self):
        original = "Apa beda Java Scrape dengan Python?"
        self.assertEqual(selective_review_reason(original), "ambiguous_java_term")
        self.assertIn("Java Scrape", original)

    def test_observed_game_misheard_verb_is_held(self):
        self.assertEqual(selective_review_reason(
            "Apakah memutahu game Hollow Knight?"
        ), "ambiguous_game_question")
        self.assertEqual(selective_review_reason(
            "Apakah motau game Hollow Night?"
        ), "ambiguous_game_question")

    def test_correct_utterances_never_trigger_review(self):
        texts = [
            "Halo!", "Apa perbedaan Java dengan JavaScript?",
            "Apakah kamu tahu game Hollow Knight?",
            "Berikan saya rekomendasi game seperti Hollow Knight.",
            "Apakah kamu tahu ZELE?", "Saya bermain game Hollow Knight.",
            "Apa itu pemrograman Python?", "Java Scrape adalah nama aplikasi saya.",
        ]
        for txt in texts:
            with self.subTest(txt=txt):
                self.assertIsNone(selective_review_reason(txt))

    def test_unexpected_large_and_nonstring_transcripts_never_gated(self):
        for txt in ("X" * 501, None, False, ["jafa"]):
            self.assertIsNone(selective_review_reason(txt))


class VoiceIntegrationTests(unittest.TestCase):
    def _run_utterance(self, e, text, *, score=-0.5):
        e._transcribe = Mock(return_value=text)
        e._last_stt_score = score
        with patch.object(e, "_speak"), redirect_stdout(io.StringIO()):
            e._process_turn(b"fake_audio", e._cancel)
        events = []
        while not e.events.empty():
            events.append(e.events.get_nowait())
        return events

    def test_default_flags_do_not_change_legacy_fast_path(self):
        e, ai = voice()
        events = self._run_utterance(e, "Apa perbedaan Python dengan jawabah?")
        ai.reply.assert_called_once_with("Apa perbedaan Python dengan jawabah?")
        self.assertEqual([x[0] for x in events], ["done"])

    def test_selective_review_holds_risky_transcript_no_llm(self):
        e, ai = voice(selective=True)
        events = self._run_utterance(e, "Apa perbedaan Python dengan jawabah?")
        self.assertEqual(events[0], ("confirm_required",
                                     "Apa perbedaan Python dengan jawabah?"))
        ai.reply.assert_not_called()

    def test_selective_review_allows_plain_utterance(self):
        e, ai = voice(selective=True)
        events = self._run_utterance(e, "Apa perbedaan Java dengan JavaScript?")
        ai.reply.assert_called_once_with("Apa perbedaan Java dengan JavaScript?")
        self.assertEqual([x[0] for x in events], ["done"])

    def test_voice_confirmation_off_blocks_selective_review(self):
        e, ai = voice(selective=True, confirmation=False)
        self._run_utterance(e, "Apa perbedaan Python dengan jawabah?")
        ai.reply.assert_called_once()

    def test_F8_confirmation_is_a_trusted_ephemeral_topic_signal(self):
        e, ai = voice(hints=True)
        with patch.object(e, "_process_turn"), redirect_stdout(io.StringIO()):
            e._handle("confirm_required", "Apa perbedaan Java dengan JavaScript?")
            e._handle("f8")
            e._worker.join(timeout=2)
        self.assertIn("JavaScript", e._stt_hints.prompt_for_next_utterance(
            e.settings.stt_prompt))
        ai.reply.assert_not_called()

    def test_F7_typed_confirmation_is_trusted_but_not_persisted(self):
        e, ai = voice(hints=True)
        with patch.object(e, "_process_turn"), redirect_stdout(io.StringIO()):
            e._handle("confirm_required", "Holo nait")
            e._handle("f7")
            e._handle("typed_correction", "Apakah kamu tahu game Hollow Knight?")
            e._worker.join(timeout=2)
        self.assertIn("Hollow Knight", e._stt_hints.prompt_for_next_utterance(
            "Satou."))
        self.assertFalse(hasattr(e._stt_hints, "_confirmed_text"))
        self.assertFalse(hasattr(e._stt_hints, "_alias_store"))
        ai.reply.assert_not_called()

    def test_ESC_on_pending_confirm_never_creates_topic(self):
        e, ai = voice(hints=True)
        with redirect_stdout(io.StringIO()):
            e._handle("confirm_required", "Hollow Knight")
            e._handle("esc")
        self.assertEqual(e._stt_hints.prompt_for_next_utterance("Satou."),
                         "Satou.")
        ai.reply.assert_not_called()

    def test_auto_transcript_never_teaches_topic_without_F8_F7(self):
        e, ai = voice(hints=True)
        self._run_utterance(e, "Apa perbedaan Java dan JavaScript?")
        self.assertEqual(e._stt_hints.prompt_for_next_utterance("Satou."),
                         "Satou.")
        ai.reply.assert_called_once()

    def test_transcribe_one_pass_with_original_prompt_when_optout(self):
        e, _ = voice()
        captured = []
        class FakeModel:
            def transcribe(self, path, **kwargs):
                captured.append(kwargs)
                return [SimpleNamespace(text="Halo", avg_logprob=-0.5)], None
        e._model = FakeModel()
        # Library import is simulated but actual PCM -> WAV stays local/temp.
        with patch.dict(sys.modules, {"faster_whisper": SimpleNamespace(WhisperModel=Mock())}):
            with redirect_stdout(io.StringIO()):
                result = e._transcribe(b"\xe8\x03" * 8000)
        self.assertEqual(result, "Halo")
        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0]["initial_prompt"], e.settings.stt_prompt)
        self.assertEqual(captured[0]["beam_size"], 5)

    def test_transcribe_one_pass_with_verified_context_and_same_decode(self):
        e, _ = voice(hints=True)
        e._stt_hints.note_confirmed("Saya ingin membandingkan Java dan JavaScript")
        captured = []
        class FakeModel:
            def transcribe(self, path, **kwargs):
                captured.append(kwargs)
                return [SimpleNamespace(text="JavaScript", avg_logprob=-0.5)], None
        e._model = FakeModel()
        with patch.dict(sys.modules, {"faster_whisper": SimpleNamespace(WhisperModel=Mock())}):
            with redirect_stdout(io.StringIO()):
                result = e._transcribe(b"\xe8\x03" * 8000)
        self.assertEqual(result, "JavaScript")
        self.assertEqual(len(captured), 1)
        self.assertIn("JavaScript", captured[0]["initial_prompt"])
        self.assertEqual(captured[0]["language"], "id")
        self.assertEqual(captured[0]["beam_size"], 5)


if __name__ == "__main__":
    unittest.main()
