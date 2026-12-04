"""H35-E2: dockable Productivity WinForms source contracts.

Windows .NET build and actual drag/drop/monitor behavior need owner acceptance.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "apps" / "satou-desktop"


class DockableProductivityContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = (ROOT / "ProductivityPage.cs").read_text(encoding="utf-8")
        cls.shell = (ROOT / "ProductivityForm.cs").read_text(encoding="utf-8")
        cls.avatar = (ROOT / "AvatarForm.cs").read_text(encoding="utf-8")

    def test_readonly_page_reuses_ipc(self):
        self.assertIn("ProductivityPage", self.page)
        self.assertIn("UserControl", self.page)
        self.assertIn("ReadOnly = true", self.page)
        self.assertNotIn("SqliteConnection", self.page)
        self.assertNotIn("Microsoft.Data.Sqlite", self.page)

    def test_workspace_manages_individual_windows(self):
        self.assertIn("ProductivityWorkspace", self.shell)
        self.assertIn("ProductivityForm", self.shell)
        self.assertIn("CreateWindow", self.shell)
        self.assertIn("OtherWindows", self.shell)

    def test_browser_style_tab_grouping(self):
        self.assertIn("TabControl", self.shell)
        self.assertIn("TabPages", self.shell)
        self.assertTrue(
            ("Move" in self.shell or "Attach" in self.shell or
             "Dock" in self.shell),
            "A Productivity tab must be moveable between windows",
        )

    def test_explicit_detaching(self):
        self.assertTrue(
            any(keyword in self.shell.lower() for keyword in
                ("detach", "separate", "new window", "jendela baru")),
            "The UI must offer a way to detach a tab",
        )

    def test_plan_menu_still_supports_four_features(self):
        for category in ("calendar", "notes", "todo", "reminders"):
            self.assertIn(
                'OpenProductivityPanel("' + category + '")', self.avatar)
        self.assertIn("CanOpenProductivity", self.avatar)

    def test_reply_routed_via_workspace_not_sql(self):
        self.assertIn('packetType == "productivity.result"', self.avatar)
        self.assertIn("productivity.request", self.avatar)
        self.assertNotIn("SqliteConnection", self.shell)
        self.assertNotIn("Microsoft.Data.Sqlite", self.shell)

    def test_safe_close_and_reparent_logic(self):
        self.assertIn("FormClosing", self.shell)
        self.assertTrue("Controls.Add" in self.shell or "TabPages.Add" in self.shell)
        self.assertTrue("Dispose" in self.shell or "Close()" in self.shell)


if __name__ == "__main__":
    unittest.main()
