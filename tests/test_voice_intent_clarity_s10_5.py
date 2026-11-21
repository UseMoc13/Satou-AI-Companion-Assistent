"""S10.5-C: privacy-safe STT drift guard and voice acceptance regression tests."""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.tools.registry import SafeToolRegistry
from satou.tools.structured_router_s10 import StructuredRoute
from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.intent_clarity_s10 import (
    needs_screen_target_review, target_named_in_transcript,
)
from scripts.benchmark_stt_intents_s10_5 import (
    DEMO, append_pair_interactively, evaluate_pairs, main, read_manifest,
)


class ClarityGateTests(unittest.TestCase):
    def test_ambiguous_screen_but_not_chat_or_followup(self):
        self.assertTrue(needs_screen_target_review("Cari pegs error di layar"))
        self.assertFalse(needs_screen_target_review("Cari tombol Save dan klik"))
        self.assertFalse(needs_screen_target_review("Cari teks Error di layar"))
        self.assertFalse(needs_screen_target_review("Where is the Settings menu?"))
        self.assertFalse(needs_screen_target_review("Satou, di mana tombol Save?"))
        self.assertFalse(needs_screen_target_review("Cek status komputer"))
        self.assertFalse(needs_screen_target_review("Halo Satou"))
        self.assertFalse(needs_screen_target_review(
            "Cari yang tadi di jendela ini", allow_followup=True
        ))

    def test_realistic_pack_error_requires_human_review(self):
        self.assertTrue(needs_screen_target_review("Cari pack error di layar."))
        self.assertTrue(needs_screen_target_review("Cari pegs error di layar"))
        self.assertFalse(needs_screen_target_review("Cari text error di layar."))

    def test_effective_guard_status_is_visible_and_checks_prerequisites(self):
        from satou.voice.intent_clarity_s10 import voice_clarity_status
        opts = SimpleNamespace(
            voice_intent_clarity_guard_enabled=False,
            structured_tool_router_enabled=True,
            voice_structured_router_enabled=True,
            voice_confirmation=True,
        )
        self.assertIn("NONAKTIF", voice_clarity_status(opts))
        opts.voice_intent_clarity_guard_enabled = True
        self.assertIn("AKTIF", voice_clarity_status(opts))
        opts.voice_confirmation = False
        result = voice_clarity_status(opts)
        self.assertIn("BELUM AKTIF", result)
        self.assertIn("SATOU_VOICE_CONFIRMATION", result)

    def test_model_target_must_appear_as_whole_label(self):
        self.assertTrue(target_named_in_transcript(
            "Where is the Settings menu?", "Settings"
        ))
        self.assertTrue(target_named_in_transcript(
            "Cari teks Permission denied di layar", "Permission denied"
        ))
        self.assertFalse(target_named_in_transcript(
            "Cari teks Save di layar", "Safe"
        ))
        self.assertFalse(target_named_in_transcript(
            "Cari tombol Save di layar", "ave"
        ))
        self.assertFalse(target_named_in_transcript(
            "Cari tombol Save di layar", "Save and click"
        ))
        self.assertFalse(target_named_in_transcript("Cari teks Error", ""))


class LiveVoiceGuardTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.settings = SimpleNamespace(
            workspace=Path(folder.name), name="Satou", profile=False,
            voice_structured_router_enabled=True,
            structured_tool_router_enabled=True,
            voice_intent_clarity_guard_enabled=True,
            contextual_screen_followups_enabled=False,
            voice_confirmation=True, voice_review_all=False,
            voice_confirm_logprob=-0.85,
            stt_phrase_correction=False, stt_contextual_correction=False,
            voice_tool_execute=False, voice_tool_preview=False,
            screen_intent_model="qwen3.5:2b", num_ctx=4096, keep_alive="30m",
            llm_streaming=False, tts_backend="windows", piper_model="",
        )
        self.ai = SimpleNamespace(
            settings=self.settings, local=Mock(), memory=Mock(),
            reply=Mock(return_value=("chat", "chat")),
        )
        self.engine = VoiceEngine(self.ai)
        self.engine.phase = VoicePhase.PROCESSING

    def events(self, kind):
        return [item for name, item in list(self.engine.events.queue) if name == kind]

    def utter(self, text):
        with patch.object(self.engine, "_transcribe", return_value=text), \
             patch.object(SafeToolRegistry, "execute") as execute, \
             redirect_stdout(io.StringIO()):
            self.engine._process_turn(b"audio", self.engine._cancel)
        execute.assert_not_called()

    def confirm(self, text):
        with redirect_stdout(io.StringIO()):
            self.engine._process_turn(None, self.engine._cancel, text)

    def test_noisy_target_requires_f7_not_model_or_tool(self):
        with patch("satou.tools.structured_router_s10.propose_structured_route") as planner, \
             patch.object(SafeToolRegistry, "execute") as execute:
            self.utter("Cari pegs error di layar")
            self.assertEqual(
                self.events("confirm_required"), ["Cari pegs error di layar"]
            )
            self.confirm("Cari pegs error di layar")
        planner.assert_not_called()
        execute.assert_not_called()
        self.ai.reply.assert_not_called()
        self.assertEqual(self.events("voice_structured_approval"), [])

    def test_live_windows_pack_error_does_not_issue_model_proposal(self):
        text = "Cari pack error di layar."
        with patch("satou.tools.structured_router_s10.propose_structured_route") as planner, \
             patch.object(SafeToolRegistry, "execute") as execute:
            self.utter(text)
            self.assertEqual(self.events("confirm_required"), [text])
            self.confirm(text)
        planner.assert_not_called()
        execute.assert_not_called()
        self.ai.reply.assert_not_called()
        self.assertEqual(self.events("voice_structured_approval"), [])

    def test_observed_text_error_still_enters_separate_screen_approval(self):
        text = "Cari text error di layar."
        self.utter(text)
        self.assertEqual(self.events("confirm_required"), [text])
        with patch.object(SafeToolRegistry, "execute") as execute:
            self.confirm(text)
        routes = self.events("voice_structured_approval")
        self.assertEqual(len(routes), 1)
        self.assertEqual(routes[0][1].arguments, {"query": "error"})
        execute.assert_not_called()

    def test_f7_manual_repair_allows_f8_plan_but_no_execution(self):
        self.utter("Cari pegs error di layar")
        self.engine.phase = VoicePhase.CONFIRMING
        self.engine._pending_transcript = "Cari pegs error di layar"
        with patch("satou.voice.transcript_editor.edit_pending_transcript",
                   return_value="Cari teks Error di layar"), \
             redirect_stdout(io.StringIO()):
            self.engine._handle("f7")
        self.assertEqual(self.engine._pending_transcript, "Cari teks Error di layar")
        with patch.object(SafeToolRegistry, "execute") as execute:
            self.confirm(self.engine._pending_transcript)
        self.assertEqual(
            self.events("voice_structured_approval")[-1][1].arguments,
            {"query": "Error"},
        )
        execute.assert_not_called()

    def test_proposal_not_named_in_confirmed_words_fails_closed(self):
        bad = StructuredRoute(
            "screen_find", {"query": "Delete"}, "guess", inferred=True
        )
        with patch("satou.tools.structured_router_s10.propose_structured_route",
                   return_value=bad) as plan, \
             patch("builtins.input") as typed, \
             patch.object(SafeToolRegistry, "execute") as execute:
            self.confirm("Where is the Save button?")
        plan.assert_called_once()
        typed.assert_not_called()
        execute.assert_not_called()
        self.assertEqual(self.events("voice_structured_approval"), [])

    def test_forged_cross_category_model_plan_cannot_be_approved(self):
        wrong_tool = StructuredRoute(
            "system_status", {}, "forged screen intent", inferred=False
        )
        with patch("satou.tools.structured_router_s10.propose_structured_route",
                   return_value=wrong_tool), \
             patch("builtins.input") as typed, \
             patch.object(SafeToolRegistry, "execute") as execute:
            self.confirm("Cari teks Error di layar")
        typed.assert_not_called()
        execute.assert_not_called()
        self.assertEqual(self.events("voice_structured_approval"), [])

    def test_normal_explicit_target_still_requires_separate_consent(self):
        self.utter("Cari teks Error di layar")
        self.assertEqual(self.events("confirm_required"), ["Cari teks Error di layar"])
        with patch.object(SafeToolRegistry, "execute") as execute:
            self.confirm("Cari teks Error di layar")
        self.assertEqual(len(self.events("voice_structured_approval")), 1)
        execute.assert_not_called()
        with patch("builtins.input", return_value="tidak"), \
             patch("satou.cli.handle_command") as scan, \
             redirect_stdout(io.StringIO()):
            self.engine._handle(
                "voice_structured_approval",
                self.events("voice_structured_approval")[0],
            )
        scan.assert_not_called()

    def test_optout_preserves_preexisting_model_proposal(self):
        self.settings.voice_intent_clarity_guard_enabled = False
        route = StructuredRoute("screen_find", {"query": "error"}, "model")
        with patch("satou.tools.structured_router_s10.propose_structured_route",
                   return_value=route):
            self.confirm("Cari pegs error di layar")
        self.assertEqual(len(self.events("voice_structured_approval")), 1)


class SttPairBenchmarkTests(unittest.TestCase):
    def test_synthetic_demo_is_explicit_and_contains_drift(self):
        rows = read_manifest(DEMO)
        self.assertEqual(len(rows), 8)
        result = evaluate_pairs(rows)
        self.assertEqual(result["samples"], 8)
        self.assertGreater(result["wer"], 0)
        self.assertGreater(result["cer"], 0)
        self.assertGreaterEqual(result["gate_changes"], 1)
        self.assertGreaterEqual(result["named_target_drift"], 2)
        self.assertGreaterEqual(result["target_review_flagged"], 1)
        self.assertGreaterEqual(result["target_drift_caught_by_review"], 1)
        self.assertLessEqual(
            result["target_drift_caught_by_review"], result["named_target_drift"]
        )

    def test_drift_metric_ignores_case_but_not_different_labels(self):
        from scripts.benchmark_stt_intents_s10_5 import same_named_target
        self.assertTrue(same_named_target("Error", "error"))
        self.assertTrue(same_named_target("  Permission  denied", "permission denied"))
        self.assertFalse(same_named_target("Save", "Safe"))
        self.assertFalse(same_named_target("Error", None))
        rows = [
            {"id": "case-only", "language": "id",
             "reference": "Cari teks Error di layar",
             "hypothesis": "Cari text error di layar"},
            {"id": "real-change", "language": "id",
             "reference": "Cari teks Save di layar",
             "hypothesis": "Cari teks Safe di layar"},
        ]
        report = evaluate_pairs(rows)
        self.assertEqual(report["named_target_drift"], 1)
        self.assertEqual([issue["id"] for issue in report["issues"]], ["real-change"])

    def test_zero_error_pair(self):
        rows = [{
            "id": "clean-1", "language": "id",
            "reference": "Cek status komputer",
            "hypothesis": "Cek status komputer",
        }]
        result = evaluate_pairs(rows)
        self.assertEqual(result["wer"], 0)
        self.assertEqual(result["cer"], 0)
        self.assertEqual(result["gate_changes"], 0)

    def test_benchmark_stdout_does_not_expose_private_transcripts(self):
        rows = [{
            "id": "private-1", "language": "id",
            "reference": "Cari teks KODEPRIBADI di layar",
            "hypothesis": "Cari teks KODESALAH di layar",
        }]
        result = evaluate_pairs(rows)
        output = json.dumps(result)
        self.assertNotIn("KODEPRIBADI", output)
        self.assertNotIn("KODESALAH", output)
        self.assertEqual(result["named_target_drift"], 1)

    def test_cli_is_offline_and_uses_no_tool(self):
        with patch("satou.providers.ollama.Ollama._post") as model, \
             patch.object(SafeToolRegistry, "execute") as tool, \
             redirect_stdout(io.StringIO()) as out:
            code = main(["--demo"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())["data_kind"], "SYNTHETIC_DEMO")
        model.assert_not_called()
        tool.assert_not_called()

    def test_empty_manifest_has_actionable_cli_error_not_traceback(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "pairs.json"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--init-template", str(path)]), 0)
            err = io.StringIO()
            with redirect_stderr(err), self.assertRaises(SystemExit) as raised:
                main(["--manifest", str(path)])
            self.assertEqual(raised.exception.code, 2)
            self.assertIn("--append-pair", err.getvalue())
            self.assertNotIn("Traceback", err.getvalue())

    def test_interactive_pair_append_is_local_and_atomic(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "pairs.json"
            with redirect_stdout(io.StringIO()):
                main(["--init-template", str(path)])
            with patch("builtins.input",
                       side_effect=["mic-01", "id", "Cari teks Error di layar",
                                    "Cari pack error di layar"]) as read, \
                 patch("satou.providers.ollama.Ollama._post") as model, \
                 patch.object(SafeToolRegistry, "execute") as execute, \
                 redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(["--append-pair", str(path)]), 0)
            self.assertEqual(read.call_count, 4)
            rows = read_manifest(path)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["hypothesis"], "Cari pack error di layar")
            self.assertNotIn("Cari pack error", output.getvalue())
            model.assert_not_called()
            execute.assert_not_called()
            self.assertEqual(evaluate_pairs(rows)["samples"], 1)
            before = path.read_bytes()
            error = io.StringIO()
            with patch("builtins.input", side_effect=[
                    "mic-01", "en", "Find text Save on screen",
                    "Find text Safe on screen"]), \
                 redirect_stderr(error), \
                 self.assertRaises(SystemExit) as raised:
                main(["--append-pair", str(path)])
            self.assertEqual(raised.exception.code, 2)
            self.assertEqual(path.read_bytes(), before)
            self.assertNotIn("Save", error.getvalue())
            self.assertEqual(list(Path(folder).glob(".satou-stt-pair-*.json")), [])

    def test_interactive_pair_allows_blank_whisper_hypothesis(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "pairs.json"
            with redirect_stdout(io.StringIO()):
                main(["--init-template", str(path)])
            with patch("builtins.input", side_effect=[
                    "mic-02", "id", "Cek status komputer", "",
            ]), redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--append-pair", str(path)]), 0)
            self.assertEqual(read_manifest(path)[0]["hypothesis"], "")

    def test_reject_duplicates_and_template_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "pairs.json"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--init-template", str(path)]), 0)
            root = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(root["samples"], [])
            stderr = io.StringIO()
            with redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
                main(["--init-template", str(path)])
            self.assertEqual(raised.exception.code, 2)
            self.assertIn("--append-pair", stderr.getvalue())
            with self.assertRaises(ValueError):
                read_manifest(path)
            root["samples"] = [
                {"id": "s1", "language": "id",
                 "reference": "Cek status komputer", "hypothesis": "Cek status komputer"},
            ] * 2
            path.write_text(json.dumps(root), encoding="utf-8")
            with self.assertRaises(ValueError):
                read_manifest(path)


if __name__ == "__main__":
    unittest.main()
