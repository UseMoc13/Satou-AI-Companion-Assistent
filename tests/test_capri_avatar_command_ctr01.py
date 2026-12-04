import unittest
from pathlib import Path

from satou.voice.capri_avatar_command_ace01 import (
    recognize_window_action, resolve_avatar_intent, valid_action, valid_window_action,
)


class BulkWindowIntentTests(unittest.TestCase):
    def test_addressed_bulk_chat_and_reviewed_voice_grammar(self):
        for phrase, action in (
            ("Capri, tutup semua jendela", "close"),
            ("Capri, buka semua jendela", "restore"),
            ("Capri, buka kembali semua jendela", "restore"),
            ("Capri, kecilkan semua jendela", "minimize"),
            ("Capri, tolong perbesar semua jendela dong.", "maximize"),
            ("CAPRI minimalkan semua window", "minimize"),
        ):
            with self.subTest(phrase=phrase):
                wire = "window:" + action + ":all"
                self.assertEqual(recognize_window_action(phrase), wire)
                self.assertEqual(resolve_avatar_intent(phrase), wire)
                self.assertTrue(valid_action(wire))

    def test_unaddressed_detection_only(self):
        self.assertIsNone(recognize_window_action("tutup semua jendela"))
        self.assertIsNone(resolve_avatar_intent("tutup semua jendela"))
        self.assertEqual(resolve_avatar_intent("tutup semua jendela", detect_only=True),
                         "window:close:all")

    def test_no_ambiguous_destructive_requests(self):
        for phrase in ("Capri, jangan tutup semua jendela",
                       "Capri, tutup semua jendela?",
                       "Capri, tutup semua jendela lalu hapus file",
                       "Capri, tutup semua"):
            self.assertIsNone(resolve_avatar_intent(phrase), phrase)
        for wire in ("window:kill:all", "window:move-left:all", "window:monitor-list:all",
                     "window:close:all:extra", "window:close:ALL"):
            self.assertFalse(valid_window_action(wire), wire)

    def test_body_intent_unchanged(self):
        self.assertEqual(resolve_avatar_intent("Capri, jadi body"), "body")


class BulkIntegrationSourceTests(unittest.TestCase):
    # Structural checks complement managed grammar smoke; they do not prove
    # timing, actual window mutation or native animation on Windows.
    root = Path(__file__).resolve().parents[1] / "apps/satou-desktop"

    def source(self, path):
        return (self.root / path).read_text(encoding="utf-8")

    def test_possession_return_uses_release_and_waits(self):
        text = self.source("AvatarForm.CapriLiveFace.cs")
        self.assertNotIn('StopLiveFace("possession-body-return")', text)
        self.assertIn("possessionBodyReturnPending=true;", text)
        self.assertIn("if(possessionTarget!=IntPtr.Zero) ReleasePossession();", text)
        self.assertIn("possessionTravel==null && liveFace.Visible", text)
        self.assertIn("possessionBodyReturnPending=false;", text)

    def test_batch_integration(self):
        route = self.source("AvatarForm.CapriAvatarCommand.cs")
        window = self.source("AvatarForm.CapriAceWindow.cs")
        bulk = self.source("AvatarForm.CapriAceBulkWindow.cs")
        self.assertIn('CapriAceWindowControlPolicy.IsBulkScope(windowApp)', route)
        self.assertIn('!CapriAceWindowControlPolicy.IsBulkScope(app)', route)
        self.assertIn('if(CapriAceWindowControlPolicy.IsBulkScope(app))return StartAceBulkWindow(action,source,app=="all-except-active");', window)
        self.assertIn("TickAceBulk();", window)
        self.assertNotIn("MessageBox.Show", bulk)
        self.assertIn("!aceEnabled || !aceWindowControlEnabled", bulk)
        self.assertIn('Program.LogDesktopLifecycle("ctr-bd-"', bulk)
        self.assertIn('Program.LogDesktopLifecycle("ctr-bulk-finish-"', bulk)
        self.assertIn("if(!complete)", bulk)
        self.assertIn("if(now>=run.Deadline)", bulk)
        self.assertIn('if(run.Action=="close")FinishAceBulk', bulk)


if __name__ == "__main__":
    unittest.main()
