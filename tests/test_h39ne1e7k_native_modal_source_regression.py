"""Source-level regression for Capri native confirmation visibility.

These checks do NOT replace an interactive WinForms test. They protect
against a known owner-observed failure where every Python-approved
memory review was immediately canceled without showing the modal.
"""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "apps" / "satou-desktop" / "SettingsForm.CapriMemory.cs"


class CapriMemoryNativeModalSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content = SOURCE.read_text(encoding="utf-8")

    def test_challenge_review_checks_selected_page_not_scroll_inner_panel(self):
        self.assertIn('!page.Visible || getPack() != "capri-desktop"', self.content)
        self.assertNotIn("!panel.Visible", self.content)
        self.assertIn('"caprimem_review_hidden"', self.content)

    def test_popup_is_topmost_over_avatar_and_dock(self):
        self.assertIn("ShowInTaskbar = false, TopMost = true", self.content)
        self.assertIn("dialog.ShowDialog(this)", self.content)
        self.assertIn("dialog.BringToFront()", self.content)
        self.assertIn("dialog.Activate()", self.content)

    def test_approval_requires_explicit_visible_button_click(self):
        self.assertIn("bool actuallyShown = false;", self.content)
        self.assertIn("actuallyShown = true;", self.content)
        self.assertIn("bool explicitlyConfirmedByButton = false;", self.content)
        self.assertIn(
            "approved.Click += (_, _) => explicitlyConfirmedByButton = true;",
            self.content,
        )
        self.assertIn(
            "return actuallyShown && explicitlyConfirmedByButton &&",
            self.content,
        )
        self.assertIn("result == DialogResult.OK;", self.content)
        self.assertIn("if (explicitlyConfirmed)", self.content)
        self.assertIn('Send("cancel"', self.content)

    def test_user_no_longer_types_random_challenge(self):
        self.assertIn("AskCapriMemoryConfirmation(details);", self.content)
        self.assertIn('Text = "Konfirmasi"', self.content)
        self.assertIn('Text = "Batal"', self.content)
        self.assertIn("dialog.CancelButton = cancel;", self.content)
        self.assertIn("cancel.Focus();", self.content)
        self.assertNotIn("dialog.AcceptButton =", self.content)
        self.assertNotIn("typed.Text", self.content)
        self.assertNotIn("Ketik persis tantangan lokal", self.content)
        self.assertNotIn('Text = "Ketik', self.content)

    def test_server_nonce_still_used_only_after_user_click(self):
        self.assertIn('["token"] = token, ["challenge"] = challenge', self.content)
        self.assertIn("if (explicitlyConfirmed)", self.content)
        self.assertIn('"caprimem_review_modal_confirmed"', self.content)

    def test_no_extracted_or_cloud_memory_direct_approval(self):
        self.assertNotIn("groq_chat(", self.content)
        self.assertNotIn("cloud_send(", self.content)
        self.assertNotIn("SqliteConnection(", self.content)
        self.assertIn('["token"] = token, ["challenge"] = challenge', self.content)

    def test_user_diagnostics_are_constant_redacted_events(self):
        for marker in (
            "caprimem_review_modal_open",
            "caprimem_review_modal_shown",
            "caprimem_review_modal_cancelled",
            "caprimem_review_modal_confirmed",
        ):
            self.assertIn('"' + marker + '"', self.content)
        self.assertNotIn('LogDesktopLifecycle(details)', self.content)
        self.assertNotIn('LogDesktopLifecycle(challenge)', self.content)


if __name__ == "__main__":
    unittest.main()
