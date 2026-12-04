import unittest
from pathlib import Path

DESKTOP = Path(__file__).resolve().parents[1] / "apps/satou-desktop"


def source(name):
    return (DESKTOP / name).read_text(encoding="utf-8")


class Ctr02GRegressionTests(unittest.TestCase):
    def test_restore_recovery_requires_actual_state_identity_and_focus(self):
        bulk = source("AvatarForm.CapriAceBulkWindow.cs")
        self.assertIn('run.Action=="restore" && CompanionWindowSurfaces.TryAceWindow', bulk)
        self.assertIn("CapriAcePossessionPolicy.Same(target,restored)", bulk)
        self.assertIn("CapriAcePossessionPolicy.BulkRestoreVisualRecovery", bulk)
        self.assertIn("CompanionWindowSurfaces.AceWindowFocused(restored)", bulk)
        self.assertIn("run.VisualSkipped++", bulk)
        self.assertIn("animasi tidak terverifikasi:", bulk)

    def test_batch_diagnostics_and_no_intermediate_feedback(self):
        possession = source("AvatarForm.CapriAcePossession.cs")
        bulk = source("AvatarForm.CapriAceBulkWindow.cs")
        self.assertIn("run.SelectionFailure=reason;", possession)
        self.assertIn("ctr-bulk-possession-failure-", possession)
        self.assertIn("else if(!AceBulkActive)", possession)
        self.assertIn("ctr-bulk-possession-settled", possession)
        self.assertIn("run.SelectionDeadline=now+30000", bulk)

    def test_already_feedback_does_not_repeat_sentence(self):
        window = source("AvatarForm.CapriAceWindow.cs")
        self.assertNotIn('target.App+" sudah dalam keadaan yang kamu minta."', window)
        self.assertIn('return Finish("ALREADY · "+initial,"Target: "+target.App', window)


if __name__ == "__main__":
    unittest.main()
