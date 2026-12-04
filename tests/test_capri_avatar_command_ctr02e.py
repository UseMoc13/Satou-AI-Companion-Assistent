import unittest
from pathlib import Path
from satou.voice.capri_avatar_command_ace01 import (
    recognize_window_action, resolve_avatar_intent, valid_action,
    valid_window_action,
)

ROOT = Path(__file__).resolve().parents[1] / "apps/satou-desktop"


def source(name):
    return (ROOT / name).read_text(encoding="utf-8")


class Ctr02ERegressionTests(unittest.TestCase):
    def test_exclusion_grammar_chat_and_reviewed_voice(self):
        for phrase, action in (
            ("Capri, tutup semua jendela kecuali jendela aktif", "close"),
            ("Capri, kecilkan semua jendela kecuali yang sedang dipakai", "minimize"),
            ("Capri, perbesar semua jendela kecuali jendela yang sedang saya gunakan", "maximize"),
            ("Capri, buka semua jendela kecuali jendela yang di fokuskan", "restore"),
            ("Capri, tolong minimalkan semua window kecuali jendela ini ya", "minimize"),
        ):
            wire = "window:" + action + ":all-except-active"
            with self.subTest(phrase=phrase):
                self.assertEqual(recognize_window_action(phrase, explicit_voice=True), wire)
                self.assertEqual(resolve_avatar_intent(phrase), wire)
                self.assertTrue(valid_action(wire))

    def test_exclusion_requires_address_and_known_scope(self):
        phrase = "tutup semua jendela kecuali jendela aktif"
        self.assertIsNone(resolve_avatar_intent(phrase))
        self.assertEqual(resolve_avatar_intent(phrase, detect_only=True), "window:close:all-except-active")
        for phrase in ("Capri, jangan tutup semua jendela kecuali jendela aktif",
                       "Capri, tutup semua jendela kecuali Notepad",
                       "Capri, tutup semua jendela kecuali jendela aktif lalu hapus file",
                       "Capri, tutup semua jendela kecuali jendela aktif?"):
            self.assertIsNone(resolve_avatar_intent(phrase), phrase)
        for wire in ("window:kill:all-except-active", "window:move-left:all-except-active",
                     "window:close:all-except-active:extra"):
            self.assertFalse(valid_window_action(wire), wire)

    def test_frozen_protected_window_never_dispatches(self):
        text = source("AvatarForm.CapriAceBulkWindow.cs")
        self.assertIn("readonly CapriAceWindow? ProtectedWindow", text)
        self.assertIn("w.Handle!=protectedWindow.Value.Handle", text)
        self.assertIn("target.Handle==protectedTarget.Handle", text)
        self.assertIn("if(exceptActive && !protectedWindow.HasValue)", text)
        self.assertIn("CapriAcePossessionPolicy.Same(protectedTarget,protectedNow)", text)

    def test_expected_departure_direct_transfer(self):
        bulk = source("AvatarForm.CapriAceBulkWindow.cs")
        face = source("AvatarForm.CapriLiveFace.cs")
        possession = source("AvatarForm.CapriAcePossession.cs")
        self.assertIn('run.Action is not ("minimize" or "close")', bulk)
        self.assertIn("run.StepDeadline<0", bulk)
        self.assertIn("run.DetachedSource=target;run.DetachedAnchor=possessionLastAnchor", bulk)
        self.assertIn("if(HoldAceBulkDeparture())return false;", face)
        self.assertIn("if(!detached && (!CurrentAceWindow", possession)
        self.assertIn("aceBulkRun!.DetachedSource=null;", possession)
        self.assertIn("AttachTransferredPossession(current,destination,original,sourceAnchor,route,now)", possession)

    def test_final_face_and_no_second_body_transition(self):
        bulk = source("AvatarForm.CapriAceBulkWindow.cs")
        self.assertNotIn("RequestBodyMode()", bulk)
        self.assertIn('if(run.DetachedSource.HasValue)ReleasePossessionToFace("manual");', bulk)
        self.assertIn('else if(reason=="selesai" || (reason.StartsWith("berhenti; possession"', bulk)
        self.assertIn('if(run.FaceStarted){FinishAceBulk("berhenti; mode Face terputus");return false;}', bulk)


if __name__ == "__main__":
    unittest.main()
