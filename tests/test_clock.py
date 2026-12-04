"""Offline tests for the read-only system clock intent."""
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock

from satou.tools.clock import local_clock_reply
from satou.core.assistant import Assistant


class ClockTests(unittest.TestCase):
    def test_time_from_supplied_clock(self):
        when = datetime(2026, 11, 6, 14, 6, tzinfo=timezone.utc)
        self.assertEqual(
            local_clock_reply("Jam berapa sekarang?", when),
            "Menurut jam komputer ini, sekarang pukul 14:06.",
        )

    def test_date_from_supplied_clock(self):
        when = datetime(2026, 11, 6, 14, 6, tzinfo=timezone.utc)
        self.assertEqual(
            local_clock_reply("Tanggal berapa hari ini?", when),
            "Menurut kalender komputer ini, hari ini Jumat, 6 November 2026.",
        )

    def test_non_clock_utterance_not_intercepted(self):
        self.assertIsNone(local_clock_reply("Apa yang terjadi jam 10?"))
        self.assertIsNone(local_clock_reply("Kenapa jam komputer salah?"))
        self.assertIsNone(local_clock_reply("Tahun berapa 10 tahun lagi?"))
        self.assertIsNone(local_clock_reply(""))

    def test_assistant_clock_does_not_call_ollama(self):
        ai = Assistant.__new__(Assistant)
        ai.settings = SimpleNamespace(enable_cloud=False, conversation_log=False)
        ai.local = Mock()
        ai.memory = Mock()
        ai.history = []
        answer, backend = ai.reply("Jam berapa sekarang?")
        self.assertIn("pukul", answer)
        self.assertEqual(backend, "system-clock")
        ai.local.chat.assert_not_called()
        ai.memory.search.assert_not_called()
        self.assertEqual(ai.history[-1]["content"], answer)


if __name__ == "__main__":
    unittest.main()
