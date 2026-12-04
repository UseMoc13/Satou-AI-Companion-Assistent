"""H35-E3b source contracts for cursor-following drag and minimalist workspace.

WinForms OLE drag behavior, transparent preview hit-testing, titlebar support
and multi-monitor DPI still require an actual Windows .NET build/manual test.
"""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1] / "apps" / "satou-desktop"


class WorkspacePolishContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = (ROOT / "ProductivityForm.cs").read_text(encoding="utf-8")
        cls.page = (ROOT / "ProductivityPage.cs").read_text(encoding="utf-8")
        cls.console = (ROOT / "WorkspaceTerminalPage.cs").read_text(encoding="utf-8")

    def test_cursor_following_preview_during_ole_drag(self):
        for needle in (
            "WorkspaceDragPreview", "ShowWithoutActivation",
            "QueryContinueDrag", "GiveFeedback",
            "UpdateTabDragPreview(Control.MousePosition)",
            "dragPreview.ShowAt(bounds",
            "0x08000000 | 0x00000080 | 0x00000020",
        ):
            self.assertIn(needle, self.workspace)

    def test_exact_drop_location_and_monitor_bounds(self):
        for needle in (
            "dragGrabOffset", "Screen.FromPoint(pointer).WorkingArea",
            "WorkspaceDragGeometry.DetachedBounds",
            "DetachDropBounds(token, Control.MousePosition)",
            "CreateWindow(source.Bounds, dropBounds)",
            "host.Bounds = exactDropBounds.Value",
            "Math.Clamp(pointer.X - offsetX",
            "Math.Clamp(pointer.Y - offsetY",
        ):
            self.assertIn(needle, self.workspace)
        self.assertIn("if (result == DragDropEffects.None && !dragCancelled)", self.workspace)

    def test_browser_merge_and_reorder_still_present(self):
        for needle in (
            "BeginTabDrag", "ResolveTabDrag", "EndTabDrag",
            "DragEnter", "DragOver", "DropTab",
            "MoveCategory", "TabPages.Insert",
            "workspace.CloseCategory", "PostUi(() =>",
        ):
            self.assertIn(needle, self.workspace)

    def test_dark_caption_retains_native_controls(self):
        self.assertIn("DwmSetWindowAttribute", self.workspace)
        self.assertIn("FormBorderStyle = FormBorderStyle.Sizable", self.workspace)
        self.assertIn("MaximizeBox = true", self.workspace)
        self.assertIn("MinimizeBox = true", self.workspace)
        self.assertIn('addTab.Text = "+"', self.workspace)

    def test_legacy_productivity_empty_pane_is_collapsed(self):
        for needle in (
            "emptyState", "emptyState.Visible = !hasItems",
            "detailRow.Height = showDetail ? 108 : 0",
            "pagingRow.Height = calendar || pagesAvailable ? 39 : 0",
            "details.Visible = showDetail",
            "entries.SelectedIndex = 0",
        ):
            self.assertIn(needle, self.page)
        self.assertIn('Text = "↻"', self.page)
        self.assertNotIn('Height = 100', self.page)

    def test_console_has_no_stale_processing_line(self):
        self.assertIn("connectionStatus.Text", self.console)
        self.assertIn('connectionStatus.Text = "CONSOLE  ·  Memproses..."', self.console)
        self.assertNotIn('AppendLine("Satou > [Memproses...]")', self.console)
        self.assertIn('string id = "chat-ws-"', self.console)
        self.assertNotIn("Process.Start(", self.console)


if __name__ == "__main__":
    unittest.main()
