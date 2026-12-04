import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "apps/satou-desktop"


def read(name):
    return (ROOT / name).read_text(encoding="utf-8-sig")


class CapriDockCommandPreviewTests(unittest.TestCase):
    def test_nameplate_mode_and_chat_button_open_inline_capri_input(self):
        dock = read("CompanionDock.cs")
        modules = read("AvatarForm.CapriDockModules.cs")
        self.assertIn("SetInlineChatMode(!InlineChatMode);", dock)
        self.assertIn('if(e.Button==MouseButtons.Left)moduleAction?.Invoke("chat")', dock)
        self.assertIn('else if(e.Button==MouseButtons.Right)moduleAction?.Invoke("capri-chat")', dock)
        self.assertIn('if(dock.InlineChatMode)ShowDockInput(action=="capri-chat")', modules)
        self.assertIn('if(addressed&&dockInput.TextLength==0)dockInput.Text="capri, "', dock)

    def test_inline_dock_input_uses_local_command_preview(self):
        dock = read("CompanionDock.cs")
        modules = read("AvatarForm.CapriDockModules.cs")
        self.assertIn("CapriCommandPreviewTextBox dockInput", dock)
        self.assertIn("CapriCommandDiscovery.Search(dockInput.Text,commandDiscoveryRoot)", dock)
        self.assertIn("CapriCommandSuggestionPolicy.PreviewSuffix(dockInput.Text,entry.Id)", dock)
        self.assertIn("dockInput.TextChanged+=", dock)
        self.assertIn("dockInput.SetPreview(preview)", dock)
        self.assertIn("dock?.BindDockInput(SubmitDockInline,FindProjectRoot());", modules)

    def test_tab_accepts_a_draft_but_enter_submits_it(self):
        dock = read("CompanionDock.cs")
        tab = dock.split("protected override bool ProcessCmdKey", 1)[1].split(
            "internal void UpdateStatus", 1
        )[0]
        submit = dock.split("private void SubmitDockDraft()", 1)[1].split(
            "private readonly Action<string>? moduleAction", 1
        )[0]
        self.assertIn("Keys.Tab", tab)
        self.assertIn("TryAcceptDockCommandPreview();", tab)
        self.assertIn("CapriCommandDiscovery.TrySelect", dock)
        self.assertIn("dockInput.Text=draft;", dock)
        self.assertNotIn("submitDockInput", tab)
        self.assertIn("submitDockInput(text)", submit)

    def test_preview_only_runs_while_dock_name_mode_input_is_active(self):
        dock = read("CompanionDock.cs")
        preview = dock.split("private void RefreshDockCommandPreview()", 1)[1].split(
            "private bool TryAcceptDockCommandPreview()", 1
        )[0]
        self.assertIn("!InlineChatMode", preview)
        self.assertIn("!inputOpen", preview)
        self.assertIn("!dockInput.Enabled", preview)
        self.assertIn("!dockInput.Focused", preview)
        self.assertIn("RefreshDockCommandPreview();", dock.split(
            "internal void SetInlineChatMode", 1
        )[1].split("private void UpdateChatHints", 1)[0])

    def test_full_chat_keeps_its_existing_command_popup_without_extra_toggle(self):
        chat = read("ChatPanel.cs")
        self.assertIn("private void RefreshSlashSuggestions()", chat)
        self.assertIn("CapriCommandDiscovery.Search(input.Text,projectRoot)", chat)
        self.assertNotIn("Cmd ✓", chat)
        self.assertNotIn("capriCommandSuggestionsEnabled", chat)


if __name__ == "__main__":
    unittest.main()
