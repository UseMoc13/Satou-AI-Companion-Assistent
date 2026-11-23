"""Offline coverage for H35-A date and time replies."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.tools.clock import local_clock_reply
from satou.tools.time_math import local_time_math_reply


class LocalDateTimeTests(unittest.TestCase):
    def test_relative_date_uses_local_day_across_new_year(self):
        when = datetime(2026, 12, 31, 0, 10, tzinfo=timezone(timedelta(hours=7)))
        self.assertIn("besok Jumat, 1 Januari 2027", local_clock_reply("Besok hari apa?", when))
        self.assertIn("kemarin Rabu, 30 Desember 2026", local_clock_reply("Tanggal berapa kemarin?", when))
        self.assertIn("lusa Sabtu, 2 Januari 2027", local_clock_reply("Lusa tanggal berapa?", when))

    def test_weekday_date_difference_and_leap_year_offset(self):
        self.assertIn("Kamis, 29 Februari 2024", local_time_math_reply("Tanggal 29/02/2024 hari apa?"))
        self.assertEqual(local_time_math_reply("Selisih hari antara 2024-02-28 dan 01/03/2024"),
                         "Selisihnya 2 hari.")
        when = datetime(2024, 2, 28, 23, 50)
        self.assertIn("Kamis, 29 Februari 2024", local_time_math_reply("Tanggal berapa satu hari lagi?", when))
        self.assertIn("tidak valid", local_time_math_reply("Hari apa 29/02/2025?"))

    def test_duration_handles_word_numbers_and_rollover(self):
        self.assertEqual(local_time_math_reply("Kalau mulai pukul 14.00 dan bekerja 5 jam, selesai kapan?"),
                         "Selesai pukul 19:00.")
        self.assertEqual(local_time_math_reply("Mulai jam 11 malam selama satu jam dan 15 menit, selesai kapan?"),
                         "Selesai pukul 00:15, 1 hari setelah mulai.")
        self.assertEqual(local_time_math_reply("Mulai jam 2 malam selama 30 menit, selesai kapan?"),
                         "Selesai pukul 02:30.")
        self.assertEqual(local_time_math_reply("2 jam tambah 35 menit"), "Hasilnya 2 jam 35 menit.")
        self.assertEqual(local_time_math_reply("30 menit dikurangi 1 jam"), "Hasilnya minus 30 menit.")

    def test_ambiguous_or_invalid_start_does_not_guess(self):
        self.assertEqual(local_time_math_reply("Kalau mulai jam 2 kerja selama 5 jam, selesai jam berapa?"),
                         "Maksudmu pukul 02:00 atau 14:00?")
        self.assertIn("belum valid", local_time_math_reply("Mulai pukul 15:63 selama 5 menit, selesai kapan?"))

    def test_indonesia_zones_and_units(self):
        self.assertEqual(local_time_math_reply("23:30 WIB ke WIT"),
                         "23:30 WIB sama dengan 01:30 WIT, hari berikutnya.")
        self.assertEqual(local_time_math_reply("00:10 WIT berapa di WIB"),
                         "00:10 WIT sama dengan 22:10 WIB, hari sebelumnya.")
        self.assertEqual(local_time_math_reply("2,5 jam berapa menit?"), "Hasilnya 150 menit.")
        self.assertEqual(local_time_math_reply("Konversi 1 menit ke jam"), "Hasilnya 1/60 jam.")
        self.assertEqual(local_time_math_reply("1000 cm ke m"), "Hasilnya 10 m.")

    def test_unverified_holiday_and_non_requests(self):
        self.assertIn("data resmi", local_time_math_reply("Libur nasional berikutnya kapan?"))
        for statement in ("Aku mulai kerja jam 2 selama 5 jam", "tanggal 29/02/2024",
                          "besok jam 1 main, jam 2 kerja", '"2 jam tambah 35 menit"'):
            self.assertIsNone(local_time_math_reply(statement))

    def test_reply_and_stream_use_existing_assistant_mode(self):
        ai = Assistant.__new__(Assistant)
        ai.settings = SimpleNamespace(assistant_enabled=True, enable_cloud=False, conversation_log=False)
        ai.local = Mock()
        ai.memory = Mock()
        ai.history = []
        question = "Mulai pukul 14.00 selama lima jam, selesai kapan?"
        self.assertEqual(ai.reply(question), ("Selesai pukul 19:00.", "local-time-math"))
        self.assertEqual("".join(ai.reply_stream(question)), "Selesai pukul 19:00.")
        ai.local.chat.assert_not_called()
        ai.local.chat_stream.assert_not_called()
        ai.settings.assistant_enabled = False
        self.assertIsNone(ai._direct_reply(question))


if __name__ == "__main__":
    unittest.main()
