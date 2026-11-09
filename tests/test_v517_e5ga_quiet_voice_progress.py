"""E5g-a: quiet visual status during voice reply — offline safety tests.

No actual Ollama, Whisper, Piper, pygame, microphone, network,
background polling, speaker, model install or private transcript storage.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import math
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.nro_progress import VoiceProgressGate, VoiceProgressError
from satou.core.nro_policy import NROPolicy
from satou.cli import handle_command


def settings(**values):
    default = {
        "nro_live_visual_enabled": False,
        "nro_latency_mode": "off",
        "nro_feedback_after_ms": 3000,
        "nro_voice_feedback": False,
        "nro_do_not_disturb": True,
        "nro_event_mode": "off",
        "nro_proactive_voice": False,
        "nro_event_cooldown_min": 20,
        "llm_streaming": True, "tts_chunked": True,
        "tts_backend": "piper", "piper_model": "dummy.onnx",
        "profile": False, "name": "Satou",
    }
    return SimpleNamespace(**{**default, **values})


def voice(**values):
    assistant = Mock()
    assistant.settings = settings(**values)
    assistant.reply_stream.return_value = iter(["Halo ", "dunia."])
    assistant.reply.return_value = ("Halo dunia.", "chat")
    return VoiceEngine(assistant)


class ProgressPolicyTests(unittest.TestCase):
    def test_default_off_even_with_simulated_wait(self):
        gate = VoiceProgressGate.from_settings(settings())
        turn = object()
        gate.begin(turn, now=1.0)
        self.assertIsNone(gate.maybe_status(
            now=20, turn=turn, processing=True, cancelled=False))
        self.assertIsNone(gate._turn)

    def test_second_explicit_flag_required_besides_nro_latency(self):
        gate = VoiceProgressGate.from_settings(
            settings(nro_latency_mode="silent"))
        self.assertFalse(gate.enabled)
        gate = VoiceProgressGate.from_settings(settings(
            nro_live_visual_enabled=True, nro_latency_mode="off"))
        self.assertFalse(gate.enabled)

    def test_3_second_gate_exact_boundary_once(self):
        gate = VoiceProgressGate.from_settings(settings(
            nro_live_visual_enabled=True, nro_latency_mode="silent"))
        turn = object()
        gate.begin(turn, now=1.0)
        self.assertIsNone(gate.maybe_status(
            now=3.999, turn=turn, processing=True, cancelled=False))
        self.assertEqual(gate.maybe_status(
            now=4.0, turn=turn, processing=True, cancelled=False),
            "[Satou] Menyusun jawaban...")
        self.assertIsNone(gate.maybe_status(
            now=50, turn=turn, processing=True, cancelled=False))
        self.assertIsNone(gate.maybe_status(
            now=50, turn=turn, processing=False, cancelled=False))

    def test_first_token_changes_to_audio_pending_without_filler(self):
        gate = VoiceProgressGate.from_settings(settings(
            nro_live_visual_enabled=True, nro_latency_mode="companion",
            nro_voice_feedback=True, nro_do_not_disturb=False))
        turn = object()
        gate.begin(turn, now=0.0)
        gate.first_token(turn)
        self.assertEqual(gate.maybe_status(
            now=3.1, turn=turn, processing=True, cancelled=False),
            "[Satou] Menyiapkan audio jawaban...")

    def test_no_progress_after_cancel_or_playback(self):
        gate = VoiceProgressGate(enabled=True)
        turn = object()
        gate.begin(turn, now=10.0)
        self.assertIsNone(gate.maybe_status(
            now=16.0, turn=turn, processing=True, cancelled=True))
        gate.finish(turn)
        self.assertIsNone(gate.maybe_status(
            now=16.0, turn=turn, processing=True, cancelled=False))

    def test_no_display_while_idle_recording_or_confirming(self):
        gate = VoiceProgressGate(enabled=True)
        turn = object()
        gate.begin(turn, now=1.0)
        for state in (False,):
            self.assertIsNone(gate.maybe_status(
                now=12.0, turn=turn, processing=state, cancelled=False))
        self.assertEqual(gate.maybe_status(
            now=12.0, turn=turn, processing=True, cancelled=False),
            "[Satou] Menyusun jawaban...")

    def test_old_turn_events_are_not_reused_after_new_turn(self):
        gate = VoiceProgressGate(enabled=True)
        old, new = object(), object()
        gate.begin(old, now=1.0)
        gate.begin(new, now=10.0)
        gate.first_token(old)
        gate.finish(old)
        self.assertIsNone(gate.maybe_status(
            now=15.0, turn=old, processing=True, cancelled=False))
        self.assertEqual(gate.maybe_status(
            now=15.0, turn=new, processing=True, cancelled=False),
            "[Satou] Menyusun jawaban...")

    def test_invalid_config_and_clock_rejected_or_suppressed(self):
        for kwargs in (
            {"enabled": "true"}, {"enabled": 1}, {"threshold_ms": True},
            {"threshold_ms": 1999}, {"threshold_ms": 8001},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(VoiceProgressError):
                VoiceProgressGate(**kwargs)
        with self.assertRaises(VoiceProgressError):
            VoiceProgressGate.from_settings(settings(
                nro_live_visual_enabled="true"))
        gate = VoiceProgressGate(enabled=True)
        turn = object()
        with self.assertRaises(VoiceProgressError):
            gate.begin(turn, now=float("nan"))
        gate.begin(turn, now=100.0)
        for now in (float("nan"), float("inf"), -1.0, 99.0):
            self.assertIsNone(gate.maybe_status(
                now=now, turn=turn, processing=True, cancelled=False))

    def test_settings_use_policy_bounded_threshold(self):
        for threshold in (2000, 8000):
            with self.subTest(threshold=threshold):
                gate = VoiceProgressGate.from_settings(settings(
                    nro_live_visual_enabled=True, nro_latency_mode="adaptive",
                    nro_feedback_after_ms=threshold))
                self.assertEqual(gate.threshold_ms, threshold)
        with self.assertRaises(ValueError):
            VoiceProgressGate.from_settings(settings(
                nro_live_visual_enabled=True, nro_latency_mode="adaptive",
                nro_feedback_after_ms=9000))

    def test_static_strings_never_copy_prompt_or_model_text(self):
        gate = VoiceProgressGate(enabled=True)
        turn = object()
        gate.begin(turn, now=0)
        gate.first_token(turn)
        phrase = gate.maybe_status(
            now=4.0, turn=turn, processing=True, cancelled=False)
        self.assertNotIn("private", phrase.lower())
        self.assertNotIn("model", phrase.lower())
        self.assertLess(len(phrase), 80)


class VoiceIntegrationTests(unittest.TestCase):
    def test_engine_default_off_unchanged(self):
        e = voice()
        self.assertFalse(e._nro_progress.enabled)
        e.phase = VoicePhase.PROCESSING
        cancel = e._cancel
        e._handle("nro_begin", (cancel, 1.0))
        with patch("satou.voice.engine.time.perf_counter", return_value=50.0), redirect_stdout(io.StringIO()) as out:
            e._nro_tick()
        self.assertEqual(out.getvalue(), "")

    def test_main_thread_event_loop_emits_at_most_once(self):
        e = voice(nro_latency_mode="silent", nro_live_visual_enabled=True)
        e.phase = VoicePhase.PROCESSING
        cancel = e._cancel
        e._handle("nro_begin", (cancel, 1.0))
        with patch("satou.voice.engine.time.perf_counter", return_value=4.0), redirect_stdout(io.StringIO()) as out:
            e._nro_tick()
            e._nro_tick()
        self.assertEqual(out.getvalue().count("Menyusun jawaban"), 1)
        self.assertEqual(e.phase, VoicePhase.PROCESSING)
        e._handle("speaking")
        with patch("satou.voice.engine.time.perf_counter", return_value=14), redirect_stdout(io.StringIO()) as out:
            e._nro_tick()
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(e.phase, VoicePhase.SPEAKING)

    def test_esc_cancels_feedback_without_speech(self):
        e = voice(nro_latency_mode="silent", nro_live_visual_enabled=True)
        e.phase = VoicePhase.PROCESSING
        cancel = e._cancel
        e._handle("nro_begin", (cancel, 1.0))
        with redirect_stdout(io.StringIO()):
            e._handle("esc")
        self.assertTrue(cancel.is_set())
        with patch("satou.voice.engine.time.perf_counter", return_value=10), redirect_stdout(io.StringIO()) as out:
            e._nro_tick()
        self.assertEqual(out.getvalue(), "")

    def test_done_stops_feedback_and_resets_phase(self):
        e = voice(nro_latency_mode="adaptive", nro_live_visual_enabled=True)
        e.phase = VoicePhase.PROCESSING
        cancel = e._cancel
        e._handle("nro_begin", (cancel, 0.0))
        with redirect_stdout(io.StringIO()):
            e._handle("done", cancel)
        self.assertEqual(e.phase, VoicePhase.IDLE)
        with patch("satou.voice.engine.time.perf_counter", return_value=10), redirect_stdout(io.StringIO()) as out:
            e._nro_tick()
        self.assertEqual(out.getvalue(), "")

    def test_ignore_stale_start_first_token_and_stale_done(self):
        e = voice(nro_latency_mode="silent", nro_live_visual_enabled=True)
        e.phase = VoicePhase.PROCESSING
        previous = threading.Event()
        current = e._cancel
        e._handle("nro_begin", (previous, 0.0))
        self.assertIsNone(e._nro_progress._turn)
        e._handle("nro_begin", (current, 1.0))
        e._handle("nro_first_token", previous)
        with patch("satou.voice.engine.time.perf_counter", return_value=5.0), redirect_stdout(io.StringIO()) as out:
            e._nro_tick()
        self.assertIn("Menyusun", out.getvalue())
        self.assertTrue(e._handle("done", previous))
        self.assertEqual(e.phase, VoicePhase.PROCESSING)
        self.assertIs(e._nro_progress._turn, current)

    def test_confirmation_phase_blocks_delayed_start(self):
        e = voice(nro_latency_mode="silent", nro_live_visual_enabled=True)
        e.phase = VoicePhase.CONFIRMING
        e._handle("nro_begin", (e._cancel, 1.0))
        self.assertIsNone(e._nro_progress._turn)
        with patch("satou.voice.engine.time.perf_counter", return_value=15.0), redirect_stdout(io.StringIO()) as out:
            e._nro_tick()
        self.assertEqual(out.getvalue(), "")

    def test_streaming_wrapper_propagates_token_and_playback_signal_once(self):
        e = voice(nro_latency_mode="silent", nro_live_visual_enabled=True)
        e._cancel = threading.Event()
        e.phase = VoicePhase.PROCESSING
        recorded = []
        def fake_play(tokens, settings, cancel, on_speaking=None):
            recorded.extend(list(tokens))
            on_speaking()
            return {"answer": "".join(recorded), "complete": True}
        with patch("satou.voice.tts.tts_backend", return_value="piper"), patch(
            "satou.voice.piper_backend.PIPER_ENGINE.load"
        ), patch(
            "satou.voice.live_stream.speak_token_stream", side_effect=fake_play
        ), redirect_stdout(io.StringIO()):
            e._process_turn(None, e._cancel, confirmed_text="Jelaskan Python")
        events = []
        while not e.events.empty():
            events.append(e.events.get_nowait())
        self.assertEqual([name for name, _ in events],
                         ["nro_begin", "nro_first_token", "speaking", "done"])
        self.assertEqual(recorded, ["Halo ", "dunia."])
        for event in events:
            with redirect_stdout(io.StringIO()):
                e._handle(*event)
        self.assertEqual(e.phase, VoicePhase.IDLE)
        self.assertIsNone(e._nro_progress._turn)
        e.assistant.reply_stream.assert_called_once()

    def test_fallback_nonstream_still_gate_and_finish(self):
        e = voice(nro_latency_mode="silent", nro_live_visual_enabled=True,
                  llm_streaming=False)
        e.phase = VoicePhase.PROCESSING
        with patch("satou.voice.tts.tts_backend", return_value="windows"), patch.object(
            e, "_speak", side_effect=lambda *_: e.events.put(("speaking", None))
        ), redirect_stdout(io.StringIO()):
            e._process_turn(None, e._cancel, confirmed_text="Buat pantun")
        actions = []
        while not e.events.empty():
            actions.append(e.events.get_nowait())
        self.assertEqual([a for a, _ in actions], ["nro_begin", "speaking", "done"])
        for action in actions:
            with redirect_stdout(io.StringIO()):
                e._handle(*action)
        self.assertEqual(e.phase, VoicePhase.IDLE)

    def test_cli_nro_status_shows_voice_progress_opt_in_without_speaking(self):
        configured = settings(
            nro_latency_mode="silent", nro_live_visual_enabled=True
        )
        ai = SimpleNamespace(
            settings=configured, _nro=NROPolicy.from_settings(configured)
        )
        with redirect_stdout(io.StringIO()) as output:
            self.assertTrue(handle_command("/nro-status", ai))
        self.assertIn("E5g-a quiet visual progress: configured ON",
                      output.getvalue())
        self.assertIn("tanpa TTS", output.getvalue())
        configured.nro_live_visual_enabled = False
        with redirect_stdout(io.StringIO()) as output:
            self.assertTrue(handle_command("/nro-status", ai))
        self.assertIn("E5g-a quiet visual progress: OFF", output.getvalue())

    def test_no_random_events_or_tts_when_gate_tick(self):
        e = voice(nro_latency_mode="companion", nro_live_visual_enabled=True,
                  nro_event_mode="playful", nro_proactive_voice=True,
                  nro_voice_feedback=True, nro_do_not_disturb=False)
        e.phase = VoicePhase.PROCESSING
        e._handle("nro_begin", (e._cancel, 0.0))
        with patch("satou.voice.tts.speak") as speech, patch.object(
            e.assistant, "reply"
        ) as reply, patch("satou.voice.engine.time.perf_counter",
                         return_value=4.0), redirect_stdout(io.StringIO()) as out:
            e._nro_tick()
        self.assertEqual(out.getvalue().count("Menyusun jawaban"), 1)
        speech.assert_not_called()
        reply.assert_not_called()


if __name__ == "__main__":
    unittest.main()
