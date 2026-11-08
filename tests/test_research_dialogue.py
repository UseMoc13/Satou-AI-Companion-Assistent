"""v5.15 phase 2: ephemeral context and local-only claim follow-up tests."""
from __future__ import annotations

import io
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from test_research_queue import QueueFixture
from satou.cli import main
from satou.core.assistant import Assistant
from satou.research.dialogue_context import (
    ResearchDialogueSession, followup_kind, followup_reply,
)


class DialogueParserTests(unittest.TestCase):
    def test_bounded_strict_followup_allowlist(self):
        cases = {
            "Apa kekurangannya?": "gaps",
            "Apa langkah berikutnya?": "next_steps",
            "Apa yang harus diperiksa berikutnya?": "next_steps",
            "Bagaimana sumbernya?": "sources",
            "Berapa buktinya?": "sources",
            "Apakah sumbernya independen?": "sources",
            "Bagaimana statusnya?": "status",
            "Apakah sudah terverifikasi?": "status",
        }
        for sentence, expected in cases.items():
            with self.subTest(sentence=sentence):
                self.assertEqual(followup_kind(sentence), expected)

    def test_no_topic_guess_or_command_interception(self):
        for sentence in (
            "", None, 1, b"apa kekurangannya",
            "/research-report 3", "!cloud apa kekurangannya?",
            "Apa kekurangan game ini?", "Apa kekurangannya di CRM?",
            "Apa kekurangan klaim 13?", "Apa kekurangannya?" + "x" * 200,
            "Apa langkah berikutnya soal password saya?",
            "Cek klaim itu", "apa yang harus dilakukan sekarang di sistem?",
            "Berapa harga GPU sekarang?", "Apakah sudah benar menurut internet?",
        ):
            with self.subTest(sentence=str(sentence)):
                self.assertIsNone(followup_kind(sentence))

    def test_ephemeral_session_never_stores_user_text(self):
        now = [100.0]
        session = ResearchDialogueSession(clock=lambda: now[0])
        session.remember(13)
        self.assertEqual(session.lookup().claim_id, 13)
        self.assertEqual(set(vars(session)), {
            "_clock", "_ttl", "_claim_id", "_updated_at"
        })
        self.assertEqual(session._claim_id, 13)
        self.assertNotIn("source", repr(vars(session)))

    def test_session_expiry_and_clock_rollback(self):
        now = [100.0]
        session = ResearchDialogueSession(ttl_seconds=5, clock=lambda: now[0])
        session.remember(13)
        now[0] = 105.0
        self.assertEqual(session.lookup().claim_id, 13)
        now[0] = 105.1
        self.assertTrue(session.lookup().expired)
        now[0] = 99
        self.assertTrue(session.lookup().expired)

    def test_expired_session_can_be_explicitly_reset(self):
        now = [100.]
        session = ResearchDialogueSession(ttl_seconds=1, clock=lambda: now[0])
        session.remember(3)
        now[0] = 110.
        self.assertTrue(session.lookup().expired)
        session.remember(7)
        self.assertEqual(session.lookup().claim_id, 7)

    def test_limits_and_bad_ids(self):
        with self.assertRaises(ValueError):
            ResearchDialogueSession(ttl_seconds=0)
        with self.assertRaises(ValueError):
            ResearchDialogueSession(ttl_seconds=3601)
        with self.assertRaises(ValueError):
            ResearchDialogueSession(ttl_seconds=True)
        session = ResearchDialogueSession()
        for invalid in (None, 0, -1, True, 1_000_000_000, "13"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                session.remember(invalid)

    def test_missing_context_does_not_recognize_followups(self):
        session = ResearchDialogueSession()
        self.assertFalse(session.recognizes("apa kekurangannya?"))
        self.assertEqual(session.lookup().claim_id, None)
        self.assertFalse(session.lookup().expired)


class DialogueRuntimeTests(QueueFixture):
    def setUp(self):
        super().setUp()
        self.settings.name = "Satou"
        self.settings.research_advisor_enabled = True
        self.settings.research_dialogue_enabled = True
        self.settings.enable_cloud = False
        self.settings.web_search_mode = "manual"
        self.settings.web_router_mode = "smart"
        self.settings.chat_model = "qwen3.5:2b"
        self.settings.fast_model = "qwen3.5:0.8b"
        self.settings.num_ctx = 4096
        self.settings.max_tokens = 128
        self.settings.keep_alive = "30m"
        self.settings.conversation_log = False
        self.settings.profile = False
        self.settings.companion_memory = False
        self.settings.workspace = self.directory
        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = self.settings
        self.ai.local = Mock()
        self.ai.cloud = Mock()
        self.ai.memory = Mock()
        self.ai.memory.search.return_value = []
        self.ai.history = []

    def _talk(self, text):
        response, backend = self.ai.reply(text)
        self.assertEqual(backend, "research-advisor")
        return response

    def _read_snapshot(self):
        with self.knowledge._connect() as db:
            return {
                "tables": db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall(),
                "claims": db.execute(
                    "SELECT * FROM knowledge_claims ORDER BY id"
                ).fetchall(),
                "evidence": db.execute(
                    "SELECT * FROM knowledge_claim_evidence ORDER BY id"
                ).fetchall(),
                "reviews": db.execute(
                    "SELECT * FROM knowledge_evidence_reviews ORDER BY id"
                ).fetchall(),
            }

    def test_explicit_claim_then_research_gaps_without_id(self):
        self._talk("cek bukti klaim 3")
        self.assertTrue(self.ai.research_followup_ready("apa kekurangannya?"))
        response = self._talk("Apa kekurangannya?")
        self.assertIn("Audit lanjutan klaim #3: UNVERIFIED", response)
        self.assertIn("Bukti tertaut/review lokal masih terbatas", response)
        self.assertNotIn("Hollow Knight", response)

    def test_multiple_consecutive_followups_keep_same_claim_id(self):
        self._talk("cek bukti klaim 3")
        x = self._talk("Apa langkah berikutnya?")
        y = self._talk("Bagaimana sumbernya?")
        z = self._talk("Bagaimana statusnya?")
        for response in (x, y, z):
            self.assertIn("klaim #3:", response)
            self.assertIn("UNVERIFIED", response)
        self.assertIn("Saran:", x)
        self.assertIn("Independensi", y)
        self.assertIn("Flag audit:", z)

    def test_one_assistant_has_no_context_in_another_instance(self):
        self._talk("cek bukti klaim 3")
        another = Assistant.__new__(Assistant)
        another.settings = self.settings
        self.assertFalse(another.research_followup_ready(
            "apa kekurangannya?"
        ))

    def test_opt_out_dialogue_does_not_record_any_context(self):
        self.settings.research_dialogue_enabled = False
        reply = self._talk("cek bukti klaim 3")
        self.assertIn("Audit lokal klaim #3", reply)
        self.assertFalse(self.ai.research_followup_ready("apa kekurangannya?"))
        self.assertIsNone(
            getattr(self.ai, "_research_dialogue_session", None)
        )

    def test_unrelated_topic_drops_context(self):
        self._talk("cek bukti klaim 3")
        self.ai.local.chat.return_value = "Jawaban umum"
        answer, backend = self.ai.reply("Jelaskan fotosintesis")
        self.assertNotEqual(backend, "research-advisor")
        self.assertEqual(answer, "Jawaban umum")
        self.assertFalse(self.ai.research_followup_ready("apa kekurangannya?"))

    def test_switch_to_another_claim_does_not_mix_contexts(self):
        self._talk("cek bukti klaim 3")
        self._talk("cek bukti klaim 1")
        reply = self._talk("Apa kekurangannya?")
        self.assertIn("klaim #1", reply)
        self.assertNotIn("klaim #3", reply)

    def test_ambiguous_explicit_claim_drops_old_context(self):
        self._talk("cek bukti klaim 3")
        result = self._talk("cek klaim 3 dan klaim 2")
        self.assertIn("lebih dari satu Claim ID", result)
        self.assertFalse(self.ai.research_followup_ready(
            "apa kekurangannya?"
        ))

    def test_invalid_explicit_claim_drops_old_context(self):
        self._talk("cek bukti klaim 3")
        result = self._talk("cek bukti klaim 99999")
        self.assertIn("belum dapat diaudit", result)
        self.assertFalse(self.ai.research_followup_ready(
            "apa kekurangannya?"
        ))

    def test_turn_after_ttl_returns_expired_without_model_or_web(self):
        moment = [100.]
        self.ai._research_dialogue_session = ResearchDialogueSession(
            ttl_seconds=5, clock=lambda: moment[0]
        )
        self._talk("cek bukti klaim 3")
        moment[0] = 106.
        response = self._talk("Apa kekurangannya?")
        self.assertIn("kedaluwarsa", response)
        self.assertFalse(self.ai.research_followup_ready("apa kekurangannya?"))
        self.ai.local.chat.assert_not_called()

    def test_successful_followup_refreshes_ttl(self):
        moment = [100.]
        self.ai._research_dialogue_session = ResearchDialogueSession(
            ttl_seconds=5, clock=lambda: moment[0]
        )
        self._talk("cek bukti klaim 3")
        moment[0] = 104.
        self._talk("Apa kekurangannya?")
        moment[0] = 108.
        response = self._talk("Apa langkah berikutnya?")
        self.assertIn("Audit lanjutan klaim #3", response)

    def test_voice_stream_can_followup_and_never_stores_history(self):
        first = list(self.ai.reply_stream("cek bukti klaim 3"))
        second = list(self.ai.reply_stream("Apa langkah berikutnya?"))
        self.assertEqual(len(first), 1)
        self.assertEqual(len(second), 1)
        self.assertIn("Audit lanjutan klaim #3", second[0])
        self.assertEqual(self.ai.history, [])
        self.ai.memory.log.assert_not_called()
        self.ai.local.chat.assert_not_called()
        self.ai.cloud.chat.assert_not_called()

    def test_voice_stream_cancel_before_completion_does_not_change_context(self):
        cancel = threading.Event()
        generator = self.ai.reply_stream("cek bukti klaim 3", cancel=cancel)
        first = next(generator)
        self.assertIn("UNVERIFIED", first)
        cancel.set()
        self.assertEqual(list(generator), [])
        self.assertFalse(self.ai.research_followup_ready(
            "apa kekurangannya?"
        ))
        self._talk("cek bukti klaim 3")
        cancel.clear()
        generator = self.ai.reply_stream("apa kekurangannya?", cancel=cancel)
        first = next(generator)
        self.assertIn("Audit lanjutan", first)
        cancel.set()
        self.assertEqual(list(generator), [])
        self.assertEqual(self.ai.history, [])

    def test_readonly_followups_dont_create_tables_or_queue(self):
        before = self._read_snapshot()
        self._talk("cek bukti klaim 3")
        for question in (
            "apa kekurangannya?", "apa langkah berikutnya?",
            "bagaimana sumbernya?", "bagaimana statusnya?",
        ):
            self._talk(question)
        self.assertEqual(before, self._read_snapshot())
        self.assertFalse((self.directory / "research_reports").exists())
        self.ai.local.chat.assert_not_called()
        self.ai.cloud.chat.assert_not_called()
        self.ai.memory.log.assert_not_called()

    def test_private_or_non_candidate_after_start_fail_closed(self):
        self._talk("cek bukti klaim 3")
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_claims SET status='supported' WHERE id=3"
            )
        reply = self._talk("apa kekurangannya?")
        self.assertIn("Konteks audit tidak tersedia", reply)
        self.assertFalse(self.ai.research_followup_ready("apa kekurangannya?"))
        self.assertNotIn("Hollow Knight", reply)

    def test_missing_db_after_start_no_new_db_and_context_cleared(self):
        self._talk("cek bukti klaim 3")
        with tempfile.TemporaryDirectory() as folder:
            self.settings.data_dir = Path(folder)
            reply = self._talk("apa kekurangannya?")
            self.assertIn("Konteks audit tidak tersedia", reply)
            self.assertFalse((Path(folder) / "satou_knowledge.db").exists())
            self.assertFalse(self.ai.research_followup_ready(
                "apa kekurangannya?"
            ))

    def test_disable_knowledge_mid_session_fails_closed(self):
        self._talk("cek bukti klaim 3")
        self.settings.knowledge_enabled = False
        reply = self._talk("bagaimana statusnya?")
        self.assertIn("Konteks audit tidak tersedia", reply)
        self.assertFalse(self.ai.research_followup_ready(
            "apa kekurangannya?"
        ))

    def test_explicit_override_cloud_clears_and_uses_existing_routing(self):
        self._talk("cek bukti klaim 3")
        self.ai.local.chat.return_value = "Jawaban lokal"
        answer, backend = self.ai.reply("!local Jelaskan Python")
        self.assertEqual(backend, "chat")
        self.assertEqual(answer, "Jawaban lokal")
        self.assertFalse(self.ai.research_followup_ready("apa kekurangannya?"))

    def test_manually_clearing_session_never_touches_memory_db(self):
        self._talk("cek bukti klaim 3")
        before = self._read_snapshot()
        self.ai.clear_research_context()
        self.assertEqual(before, self._read_snapshot())
        self.assertFalse(self.ai.research_followup_ready("apa kekurangannya?"))

    def test_explicit_new_claim_is_not_inferred_from_old_reply(self):
        self._talk("cek bukti klaim 3")
        self._talk("apa kekurangannya?")
        self.assertEqual(self.ai._research_dialogue_session.lookup().claim_id, 3)
        self.assertEqual(self.ai.history, [])
        self.ai.memory.log.assert_not_called()

    def test_cli_followup_never_checks_smart_router_or_search(self):
        fake = Mock()
        fake.research_followup_ready.return_value = True
        fake.reply.return_value = ("Audit lanjutan klaim #3", "research-advisor")
        output = io.StringIO()
        with patch("satou.cli.Settings", return_value=self.settings), \
                patch("satou.cli.Assistant", return_value=fake), \
                patch("satou.cli.needs_web_search") as router, \
                patch("satou.cli.search_web") as web, \
                patch("builtins.input", side_effect=[
                    "Apa kekurangannya?", "/exit",
                ]), patch("sys.argv", ["satou"]), redirect_stdout(output):
            main()
        self.assertIn("[research-advisor] > Audit lanjutan", output.getvalue())
        router.assert_not_called()
        web.assert_not_called()

    def test_cli_new_topic_clears_context_before_web_router_consent(self):
        fake = Mock()
        fake.research_followup_ready.return_value = False
        calls = []
        def route_command(command, assistant):
            if command.startswith("/research "):
                # Regression: previously the web-router continued before
                # Assistant.reply() and left the old Claim ID active.
                self.assertEqual(
                    fake.clear_research_context.call_count, 1
                )
                calls.append(command)
                return True
            if command == "/exit":
                return False
            return True
        with patch("satou.cli.Settings", return_value=self.settings), \
                patch("satou.cli.Assistant", return_value=fake), \
                patch("satou.cli.needs_web_search", return_value=True), \
                patch("satou.cli.handle_command",
                      side_effect=route_command), \
                patch("builtins.input", side_effect=[
                    "Kapan harga perangkat terbaru berubah?", "/exit"
                ]), patch("sys.argv", ["satou"]), redirect_stdout(io.StringIO()):
            main()
        self.assertEqual(len(calls), 1)
        fake.reply.assert_not_called()

    def test_cli_slash_command_clears_active_context(self):
        fake = Mock()
        fake.research_followup_ready.return_value = True
        fake.reply.return_value = ("ok", "research-advisor")
        with patch("satou.cli.Settings", return_value=self.settings), \
                patch("satou.cli.Assistant", return_value=fake), \
                patch("builtins.input", side_effect=["/exit"]), \
                patch("sys.argv", ["satou"]), redirect_stdout(io.StringIO()):
            main()
        fake.clear_research_context.assert_called_once()

    def test_missing_legacy_dialogue_setting_remains_off(self):
        # Older SimpleNamespace fixtures have no new flag; the feature must
        # be opt-in even for a manually enabled Phase 1 advisor.
        del self.settings.research_dialogue_enabled
        answer = self._talk("cek bukti klaim 3")
        self.assertIn("Audit lokal klaim #3", answer)
        self.assertFalse(self.ai.research_followup_ready("apa kekurangannya?"))

    def test_readonly_helper_rejects_invalid_kind(self):
        with self.assertRaises(ValueError):
            followup_reply(3, "write_database", self.settings)
        with self.assertRaises(ValueError):
            followup_reply(0, "gaps", self.settings)


if __name__ == "__main__":
    unittest.main()
