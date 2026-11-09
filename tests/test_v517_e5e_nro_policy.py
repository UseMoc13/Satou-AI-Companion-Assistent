"""E5e-a pure NRO policy, default-off env and no-action CLI acceptance."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.cli import handle_command
from satou.core.nro_policy import (
    NROConfig, NROPlan, NROPolicy, NROPolicyError,
)


def enabled(*, mode="adaptive", event="balanced", spoken=False,
            proactive=False, dnd=False, cooldown=20) -> NROPolicy:
    return NROPolicy(NROConfig(
        latency_mode=mode, event_mode=event, voice_feedback=spoken,
        proactive_voice=proactive, do_not_disturb=dnd,
        event_cooldown_min=cooldown,
    ))


def event_kwargs(**extra):
    baseline = {
        "idle_ms": 120_000, "activity": "idle", "user_present": True,
        "request_pending": False, "user_speaking": False,
        "visual_available": True, "now_ms": 200_000, "roll": 0.1,
    }
    return {**baseline, **extra}


def preview_cli(nro, command):
    ai = SimpleNamespace(settings=SimpleNamespace(), _nro=nro)
    with redirect_stdout(io.StringIO()) as o:
        self_continues = handle_command(command, ai)
    assert self_continues is True
    return o.getvalue()


class ConfigTests(unittest.TestCase):
    def test_default_flags_are_off_and_dnd_on(self):
        c = NROConfig()
        self.assertEqual(c.latency_mode, "off")
        self.assertEqual(c.event_mode, "off")
        self.assertFalse(c.voice_feedback)
        self.assertFalse(c.proactive_voice)
        self.assertTrue(c.do_not_disturb)
        self.assertFalse(NROPolicy(c).enabled)

    def test_config_rejects_unknown_mode_or_unbounded_delay(self):
        cases = [
            dict(latency_mode="automatic"),
            dict(latency_mode="COMPANION"),
            dict(event_mode="random"),
            dict(event_mode="voice-only"),
            dict(feedback_after_ms=1999),
            dict(feedback_after_ms=8001),
            dict(feedback_after_ms=True),
            dict(event_cooldown_min=9),
            dict(event_cooldown_min=61),
            dict(event_cooldown_min=False),
            dict(voice_feedback="true"),
            dict(proactive_voice=1),
            dict(do_not_disturb=None),
        ]
        for kwargs in cases:
            with self.subTest(kwargs=kwargs), self.assertRaises(NROPolicyError):
                NROConfig(**kwargs)

    def test_settings_adapter_default_legacy_and_explicit_prefs(self):
        missing = NROPolicy.from_settings(SimpleNamespace())
        self.assertFalse(missing.enabled)
        prefs = NROPolicy.from_settings(SimpleNamespace(
            nro_latency_mode="silent",
            nro_feedback_after_ms=8000,
            nro_voice_feedback=False,
            nro_event_mode="ambient",
            nro_proactive_voice=False,
            nro_event_cooldown_min=10,
            nro_do_not_disturb=True,
        ))
        self.assertTrue(prefs.enabled)
        self.assertEqual(prefs.config.latency_mode, "silent")
        self.assertEqual(prefs.config.feedback_after_ms, 8000)

    def test_env_example_has_explicit_conservative_options(self):
        root = Path(__file__).resolve().parents[1]
        env = (root / ".env.example").read_text(encoding="utf-8")
        for key, value in {
            "SATOU_NRO_LATENCY_MODE": "off",
            "SATOU_NRO_FEEDBACK_AFTER_MS": "3000",
            "SATOU_NRO_VOICE_FEEDBACK": "false",
            "SATOU_NRO_EVENT_MODE": "off",
            "SATOU_NRO_PROACTIVE_VOICE": "false",
            "SATOU_NRO_EVENT_COOLDOWN_MIN": "20",
            "SATOU_NRO_DO_NOT_DISTURB": "true",
        }.items():
            self.assertEqual(env.count(key + "=" + value), 1)


class LoadingTests(unittest.TestCase):
    def test_off_produces_no_response(self):
        p = NROPolicy(NROConfig())
        self.assertEqual(p.loading_preview(
            elapsed_ms=8000, context="casual"
        ), NROPlan("none", "latency_off", "none"))

    def test_threshold_and_first_token_priority(self):
        p = enabled(mode="adaptive")
        self.assertEqual(
            p.loading_preview(elapsed_ms=2999, context="casual").kind, "none"
        )
        self.assertEqual(
            p.loading_preview(elapsed_ms=3000, context="casual").kind,
            "visual_feedback",
        )
        self.assertEqual(
            p.loading_preview(
                elapsed_ms=4000, context="casual", first_token=True,
            ).reason, "main_stream_priority",
        )

    def test_work_never_gets_spoken_filler(self):
        p = enabled(mode="companion", spoken=True)
        plan = p.loading_preview(elapsed_ms=6000, context="work")
        self.assertEqual((plan.kind, plan.channel),
                         ("visual_feedback", "visual"))

    def test_casual_spoken_ack_requires_three_gates(self):
        for mode, voice, dnd, expected in [
            ("companion", True, False, "voice_ack"),
            ("companion", False, False, "visual_feedback"),
            ("companion", True, True, "visual_feedback"),
            ("adaptive", True, False, "visual_feedback"),
            ("silent", True, False, "visual_feedback"),
        ]:
            with self.subTest(mode=mode, voice=voice, dnd=dnd):
                p = enabled(mode=mode, spoken=voice, dnd=dnd)
                self.assertEqual(p.loading_preview(
                    elapsed_ms=3000, context="casual"
                ).kind, expected)

    def test_interrupt_cancel_preempts_all_latency_feedback(self):
        p = enabled(mode="companion", spoken=True)
        for kwargs in (
            {"cancelled": True}, {"user_speaking": True},
            {"first_token": True},
        ):
            with self.subTest(kwargs=kwargs):
                self.assertEqual(p.loading_preview(
                    elapsed_ms=6000, context="casual", **kwargs
                ).kind, "none")

    def test_loading_rejects_invalid_inputs_without_side_effect(self):
        p = enabled()
        for kwargs in (
            {"elapsed_ms": -1, "context": "casual"},
            {"elapsed_ms": 600001, "context": "casual"},
            {"elapsed_ms": True, "context": "casual"},
            {"elapsed_ms": 2000, "context": "unknown"},
            {"elapsed_ms": 3000, "context": "work", "first_token": 1},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(NROPolicyError):
                p.loading_preview(**kwargs)


class EventTests(unittest.TestCase):
    def test_event_off_and_do_not_disturb_block_even_perfect_idle(self):
        self.assertEqual(
            NROPolicy(NROConfig()).event_preview(**event_kwargs()).reason,
            "event_off",
        )
        self.assertEqual(
            enabled(event="playful", dnd=True, proactive=True).event_preview(
                **event_kwargs()
            ).reason, "do_not_disturb",
        )

    def test_busy_loading_speaking_and_unknown_presence_fail_closed(self):
        p = enabled(event="playful", proactive=True)
        for update in (
            {"idle_ms": 59_999},
            {"activity": "focused"},
            {"activity": "unknown"},
            {"user_present": False},
            {"request_pending": True},
            {"user_speaking": True},
        ):
            with self.subTest(update=update):
                self.assertEqual(
                    p.event_preview(**event_kwargs(**update)).kind, "none",
                )

    def test_visual_event_no_model_or_speech_by_default(self):
        p = enabled(event="ambient", proactive=False)
        plan = p.event_preview(**event_kwargs(roll=0.10))
        self.assertEqual(plan, NROPlan(
            "visual_event", "eligible_visual", "visual"
        ))
        self.assertIsNone(p._last_event_ms)

    def test_bounded_proactive_voice_requires_separate_opt_in(self):
        for mode, spoken, roll, expected in (
            ("balanced", False, 0.215, "none"),
            ("balanced", True, 0.215, "voice_event"),
            ("ambient", True, 0.215, "visual_event"),
            ("playful", True, 0.320, "voice_event"),
            ("playful", False, 0.320, "none"),
        ):
            p = enabled(event=mode, proactive=spoken)
            with self.subTest(mode=mode, spoken=spoken, roll=roll):
                self.assertEqual(p.event_preview(
                    **event_kwargs(roll=roll, visual_available=True)
                ).kind, expected)

    def test_random_preview_does_not_mutate_or_draw_rng(self):
        p = enabled(event="playful", proactive=True)
        kwargs = event_kwargs(roll=0.01)
        with patch("random.random") as rng:
            a = p.event_preview(**kwargs)
            b = p.event_preview(**kwargs)
        rng.assert_not_called()
        self.assertEqual(a, b)
        self.assertIsNone(p._last_event_ms)

    def test_delivery_cooldown_and_reset_are_ram_only(self):
        p = enabled(event="balanced", cooldown=10)
        kwargs = event_kwargs(roll=0.01)
        plan = p.event_preview(**kwargs)
        p.record_delivered(plan, now_ms=200_000)
        self.assertEqual(
            p.event_preview(**event_kwargs(now_ms=799_999, roll=0.01)).reason,
            "cooldown",
        )
        self.assertEqual(
            p.event_preview(**event_kwargs(now_ms=200_001, roll=0.01)).reason,
            "cooldown",
        )
        self.assertEqual(
            p.event_preview(**event_kwargs(now_ms=800_000, roll=0.01)).kind,
            "visual_event",
        )
        p.reset()
        self.assertIsNone(p._last_event_ms)
        self.assertEqual(p.event_preview(**kwargs).kind, "visual_event")

    def test_clock_rollback_and_invalid_delivery_refused(self):
        p = enabled()
        with self.assertRaises(NROPolicyError):
            p.record_delivered(NROPlan("none", "none", "none"), now_ms=200)
        p.record_delivered(NROPlan("visual_event", "eligible_visual", "visual"),
                           now_ms=200_000)
        self.assertEqual(
            p.event_preview(**event_kwargs(now_ms=100_000)).reason,
            "clock_rollback"
        )
        with self.assertRaises(NROPolicyError):
            p.record_delivered(
                NROPlan("visual_event", "ok", "visual"), now_ms=1
            )

    def test_reject_non_finite_random_bad_types_and_bad_clock(self):
        p = enabled()
        for update in (
            {"roll": float("nan")},
            {"roll": -1.0},
            {"roll": 1.0},
            {"roll": True},
            {"now_ms": -1},
            {"now_ms": 10**20},
            {"user_present": "yes"},
            {"idle_ms": False},
            {"activity": "meeting"},
        ):
            with self.subTest(update=update), self.assertRaises(NROPolicyError):
                p.event_preview(**event_kwargs(**update))


class CliTests(unittest.TestCase):
    def test_status_off_and_help_without_provider(self):
        out = preview_cli(None, "/nro-status")
        self.assertIn("OFF", out)
        self.assertIn("tidak ada event/voice", out)
        self.assertIn("OFF", preview_cli(None, "/nro-preview event-idle"))

    def test_enabled_cli_status_is_content_free(self):
        p = enabled(mode="companion", event="playful", spoken=True,
                    proactive=True, dnd=False)
        result = preview_cli(p, "/nro-status")
        self.assertIn("policy ON", result)
        self.assertIn("cooldown=20min", result)
        self.assertIn("BELUM ada scheduler", result)
        self.assertNotIn("Hollow Knight", result)

    def test_preview_is_explicit_no_action_and_no_cooldown(self):
        p = enabled(mode="companion", event="balanced", spoken=True,
                    proactive=True, dnd=False)
        cases = {
            "/nro-preview loading-work": "visual_feedback",
            "/nro-preview loading-casual": "voice_ack",
            "/nro-preview loading-interrupted": "kind=none",
            "/nro-preview event-idle": "visual_event",
            "/nro-preview event-busy": "kind=none",
        }
        for command, expected in cases.items():
            self.assertIn(expected, preview_cli(p, command))
        self.assertIsNone(p._last_event_ms)
        self.assertIn("Tidak ada event", preview_cli(p, "/nro-preview event-idle"))

    def test_preview_unknown_argument_rejects_without_acting(self):
        p = enabled()
        out = preview_cli(p, "/nro-preview real-event")
        self.assertIn("Preview:", out)
        self.assertIsNone(p._last_event_ms)

    def test_reset_clears_nro_cooldown_without_resetting_settings(self):
        p = enabled(event="ambient")
        p.record_delivered(
            NROPlan("visual_event", "eligible_visual", "visual"), now_ms=1000
        )
        ai = SimpleNamespace(
            settings=SimpleNamespace(),
            _nro=p,
            _task_context=None, _model_router=None, _e5_handoff=None,
            _e5_fallback=None, _e5_latency=None,
            history=[], clear_answer_candidates=lambda: None,
        )
        with redirect_stdout(io.StringIO()):
            self.assertTrue(handle_command("/reset", ai))
        self.assertIsNone(p._last_event_ms)
        self.assertEqual(p.config.event_mode, "ambient")


if __name__ == "__main__":
    unittest.main()
