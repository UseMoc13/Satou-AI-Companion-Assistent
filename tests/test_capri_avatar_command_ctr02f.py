import unittest
from pathlib import Path

DESKTOP = Path(__file__).resolve().parents[1] / "apps/satou-desktop"


class Ctr02FRegressionTests(unittest.TestCase):
    def test_bulk_no_modal_confirmation(self):
        bulk = (DESKTOP / "AvatarForm.CapriAceBulkWindow.cs").read_text(encoding="utf-8")
        self.assertNotIn("MessageBox.Show", bulk)
        self.assertNotIn("aceBulkConfirming", bulk)
        self.assertIn("!aceEnabled || !aceWindowControlEnabled", bulk)
        self.assertIn('Program.LogDesktopLifecycle("ctr-bd-"', bulk)
        self.assertIn('aceBulkRun.Id', bulk)
        self.assertIn("if(!complete)", bulk)
        self.assertIn("if(exceptActive && !protectedWindow.HasValue)", bulk)
        self.assertIn("target.Handle==protectedTarget.Handle", bulk)

    def test_close_remains_normal_and_single_close_unchanged(self):
        surfaces = (DESKTOP / "CompanionWindowSurfaces.cs").read_text(encoding="utf-8")
        bulk = (DESKTOP / "AvatarForm.CapriAceBulkWindow.cs").read_text(encoding="utf-8")
        window = (DESKTOP / "AvatarForm.CapriAceWindow.cs").read_text(encoding="utf-8")
        self.assertIn('"close"=>PostMessage(expected.Handle,0x0010,IntPtr.Zero,IntPtr.Zero)', surfaces)
        self.assertIn('if(run.Action=="close")FinishAceBulk("berhenti; periksa dialog penyimpanan")', bulk)
        self.assertIn("MessageBoxDefaultButton.Button2", window)


if __name__ == "__main__":
    unittest.main()
