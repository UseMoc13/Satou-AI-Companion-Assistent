"""H35-E3 UI contracts for browser-like, multi-tool Satou workspace.

These complement .NET build and live Windows drag/drop acceptance. A Python
source check alone does NOT prove WinForms mouse behavior.
"""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import io
import unittest

from satou.desktop_bridge.voice_feed import VisualVoiceFeed


APP = Path(__file__).resolve().parents[1] / "apps" / "satou-desktop"


class BrowserToolWorkspaceContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shell = (APP / "ProductivityForm.cs").read_text(encoding="utf-8")
        cls.terminal = (APP / "WorkspaceTerminalPage.cs").read_text(encoding="utf-8")
        cls.avatar = (APP / "AvatarForm.cs").read_text(encoding="utf-8")
        cls.program = (APP / "Program.cs").read_text(encoding="utf-8")

    def test_single_shared_workspace_and_five_initial_tools(self):
        self.assertIn("ProductivityWorkspace", self.shell)
        self.assertIn("WorkspaceTerminalPage", self.shell)
        for feature in ("terminal", "calendar", "notes", "todo", "reminders"):
            self.assertIn('"' + feature + '"', self.shell)
        self.assertIn('OpenProductivityPanel("terminal")', self.avatar)
        self.assertIn("new ProductivityWorkspace(", self.avatar)

    def test_browser_chrome_no_permanent_merge_or_detach_buttons(self):
        self.assertIn('addTab.Text = "+"', self.shell)
        self.assertNotIn('detach.Text = "Pisahkan"', self.shell)
        self.assertNotIn('merge.Text = "Gabung', self.shell)
        self.assertIn("Keys.Control | Keys.T", self.shell)
        self.assertIn("Keys.Control | Keys.W", self.shell)
        self.assertIn("ShowTabMenu", self.shell)

    def test_drag_between_windows_and_detach(self):
        for token in (
            "DoDragDrop", "DragEnter", "DragOver", "DragDrop",
            "MoveCategory", "DetachCategory", "TryExtractPage", "AttachPage"
        ):
            self.assertIn(token, self.shell)
        self.assertIn("workspace.BeginTabDrag", self.shell)

    def test_regression_no_synchronous_dispose_during_menu_closed(self):
        self.assertNotIn("menu.Closed += (_, _) => menu.Dispose()", self.shell)
        self.assertIn("menu.Closed += (_, _) => {", self.shell)
        self.assertIn("PostUi(() => {", self.shell)
        self.assertIn("menus.Remove(menu)", self.shell)
        self.assertIn("protected override void Dispose(bool disposing)", self.shell)
        self.assertIn("PostUi(() => workspace.CloseCategory", self.shell)

    def test_model_console_routes_through_existing_chat_ipc(self):
        self.assertIn("WorkspaceTerminalPage", self.terminal)
        self.assertIn("RichTextBox", self.terminal)
        self.assertIn('string id = "chat-ws-"', self.terminal)
        self.assertIn("submit(id, question)", self.terminal)
        self.assertIn("ApplyReply", self.terminal)
        self.assertIn("responseWatchdog.Start()", self.terminal)
        self.assertIn("SendTypedChat", self.avatar)
        self.assertIn("ApplyChatResult", self.avatar)
        self.assertNotIn("Process.Start(", self.terminal)
        self.assertNotIn("System.Diagnostics.Process", self.terminal)
        self.assertNotIn("SqliteConnection", self.terminal)

    def test_existing_productivity_ipc_not_bypassed(self):
        self.assertIn("SendProductivityRequest", self.avatar)
        self.assertIn("productivity.request", self.avatar)
        self.assertIn("productivity.result", self.avatar)
        self.assertIn("page is ProductivityPage", self.shell)

    def test_python_voice_survives_child_exit_and_reports_diagnostic(self):
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(
            stdout=io.BytesIO(b""), poll=lambda: 3,
        )
        with patch("builtins.print") as output:
            feed._read_gui_loop()
        output.assert_called_once()
        diagnostic = output.call_args.args[0]
        self.assertIn("Proses Avatar GUI berakhir", diagnostic)
        self.assertIn("exit code 3", diagnostic)
        self.assertIn("Voice terminal tetap berjalan", diagnostic)
        self.assertIn("desktop-errors.log", diagnostic)

    def test_unhandled_ui_exception_logged_locally(self):
        self.assertIn("Application.ThreadException", self.program)
        self.assertIn("AppDomain.CurrentDomain.UnhandledException", self.program)
        self.assertIn("desktop-errors.log", self.program)
        self.assertIn("Application.Run(new AvatarForm())", self.program)


if __name__ == "__main__":
    unittest.main()
