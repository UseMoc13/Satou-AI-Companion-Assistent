import unittest

from satou.productivity.intent import workspace_intent


class WorkspaceIntentTests(unittest.TestCase):
    def test_open_and_create_intents(self):
        self.assertEqual(workspace_intent("Lihat tugas.")["category"], "todo")
        self.assertEqual(workspace_intent("Tolong buat catatan Belanja")["fields"],
                         {"title": "Belanja"})
        self.assertEqual(
            workspace_intent("Tambahkan pengingat Minum pada 2026-11-24 13:00")["fields"],
            {"title": "Minum", "trigger_utc": "2026-11-24 13:00"},
        )
        self.assertEqual(workspace_intent(
            "Buat agenda Rapat pada 2026-11-24 13:00 sampai 2026-11-24 14:00"
        )["category"], "calendar")

    def test_ambiguous_or_compound_inputs_never_prepare_a_change(self):
        for text in ("Buat pengingat Minum besok", "Tambah catatan Uji lalu hapus tugas",
                     "Tambah pengingat Uji pada 2026-02-30 11:00"):
            self.assertEqual(workspace_intent(text)["action"], "help")
        for text in ("Apakah kamu bisa buat agenda?", "Setujui", "Hapus catatan Belanja"):
            self.assertIsNone(workspace_intent(text))

