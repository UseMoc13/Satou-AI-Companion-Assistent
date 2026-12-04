import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CHAT = (ROOT / "apps/satou-desktop/ChatPanel.cs").read_text(encoding="utf-8")
POLICY = (ROOT / "apps/satou-desktop/CapriCommandSuggestionPolicy.cs").read_text(encoding="utf-8")


class CapriCommandSuggestionToggleTests(unittest.TestCase):
    def test_chat_header_exposes_default_on_toggle(self):
        self.assertIn('private bool capriCommandSuggestionsEnabled = true;', CHAT)
        self.assertIn('MakeButton("Cmd ✓", "Rekomendasi perintah Capri aktif"', CHAT)
        self.assertIn('ToggleCapriCommandSuggestions()', CHAT)

    def test_toggle_only_controls_discovery_presentation(self):
        self.assertIn('if (capriCommandSuggestionsEnabled) RefreshSlashSuggestions();', CHAT)
        self.assertIn('else CloseSlashSuggestions();', CHAT)
        self.assertIn('!capriCommandSuggestionsEnabled || !CanSwitchCharacter', CHAT)
        # The user-submission path remains separate from the suggestion toggle.
        self.assertIn('SendCurrent();', CHAT)
        self.assertIn('ApplyCommandSuggestion(suggested)', CHAT)

    def test_natural_capri_prefix_remains_local_draft_discovery(self):
        self.assertIn('value.StartsWith("capri,",StringComparison.Ordinal)', POLICY)
        discovery = (ROOT / "apps/satou-desktop/CapriCommandPreviewTextBox.cs").read_text(encoding="utf-8")
        self.assertIn('CapriCommandDiscovery.Search(input.Text,projectRoot).ToArray()', CHAT)
        self.assertIn('CapriCommandSuggestionPolicy.Search(text,SettingsForm.ReadLaunchDiscovery(root),Apps(text))', discovery)
        self.assertIn('CapriCommandSuggestionPolicy.TrySelectDraft(text,entry,out draft', discovery)
        self.assertIn('draft=entry.Id;', POLICY)
        self.assertIn('entry.Kind!="command"', POLICY)


if __name__ == "__main__":
    unittest.main()
