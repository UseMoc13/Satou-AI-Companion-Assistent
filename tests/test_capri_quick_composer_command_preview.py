import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
QUICK = (ROOT / "apps/satou-desktop/CapriQuickComposer.cs").read_text(encoding="utf-8")


class CapriQuickComposerCommandPreviewTests(unittest.TestCase):
    def test_dock_chat_quick_input_renders_visible_recommendation_list(self):
        self.assertIn('private readonly ListBox commandSuggestions;', QUICK)
        self.assertIn('AccessibleName = "Rekomendasi perintah Capri"', QUICK)
        self.assertIn('commandSuggestions.Visible=show;', QUICK)
        self.assertIn('commandSuggestions.Items.Add(entry)', QUICK)
        self.assertIn('ClientSize=new Size(290,46+listHeight);', QUICK)

    def test_recommendations_are_local_and_only_fill_the_draft(self):
        self.assertIn('CapriCommandDiscovery.Search(editor.Text,projectRoot)', QUICK)
        self.assertIn('CapriCommandDiscovery.TrySelect(editor.Text,entry,projectRoot,out string draft)', QUICK)
        self.assertIn('acceptedPreview=draft;', QUICK)
        self.assertIn('editor.Text=draft;', QUICK)
        self.assertIn('private void Submit()', QUICK)

    def test_keyboard_and_mouse_selection_do_not_execute_commands(self):
        self.assertIn('commandSuggestions.MouseClick', QUICK)
        self.assertIn('AcceptSelectedSuggestion();', QUICK)
        self.assertIn('keyData==Keys.Tab', QUICK)
        self.assertIn('else if (e.KeyCode == Keys.Enter)', QUICK)
        self.assertIn('Submit();', QUICK)


if __name__ == "__main__":
    unittest.main()
