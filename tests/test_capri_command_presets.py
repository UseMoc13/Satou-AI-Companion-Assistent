import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PRESETS = (ROOT / "apps/satou-desktop/CapriCommandPresets.cs").read_text(encoding="utf-8")
DOCK = (ROOT / "apps/satou-desktop/CompanionDock.cs").read_text(encoding="utf-8")
MODULES = (ROOT / "apps/satou-desktop/AvatarForm.CapriDockModules.cs").read_text(encoding="utf-8")
INTEGRATION = (ROOT / "apps/satou-desktop/AvatarForm.CapriCommandPresets.cs").read_text(encoding="utf-8")


class CapriCommandPresetsTests(unittest.TestCase):
    def test_preset_store_has_exactly_twelve_validated_slots(self):
        self.assertIn("internal const int SlotCount = 12;", PRESETS)
        self.assertIn("Slots is { Length: SlotCount }", PRESETS)
        self.assertIn('capri-command-presets.json', PRESETS)

    def test_menu_switches_between_six_and_twelve_visible_slots(self):
        self.assertIn("preferences.Expanded ? 12 : 6", PRESETS)
        self.assertIn('expandButton.Text = preferences.Expanded ? "6 SLOT" : "12 SLOT";', PRESETS)
        self.assertIn("ToggleExpanded()", PRESETS)

    def test_settings_right_click_opens_presets_only_for_modular_capri(self):
        self.assertIn('moduleAction?.Invoke("command-presets")', DOCK)
        self.assertIn("if (Modular) moduleAction?.Invoke", DOCK)
        self.assertIn("else chat();", DOCK)
        self.assertIn("SettingsButtonScreenBounds", DOCK)

    def test_slot_click_executes_through_existing_capri_chat_route(self):
        self.assertIn("submitCommand(slot.Command)", PRESETS)
        self.assertIn("SubmitCapriQuick(text, suppressPassivePreview: true)", INTEGRATION)
        self.assertIn("case \\"command-presets\\"", MODULES)

    def test_each_slot_can_edit_name_icon_and_command(self):
        self.assertIn("nameEditor = EditorBox(32)", PRESETS)
        self.assertIn("iconEditor = EditorBox(8)", PRESETS)
        self.assertIn("commandEditor = EditorBox(500)", PRESETS)
        self.assertIn("OpenEditor(slotIndex)", PRESETS)

    def test_presets_do_not_bypass_the_existing_tool_router(self):
        self.assertIn("TrySubmitDockQuick", (ROOT / "apps/satou-desktop/ChatPanel.cs").read_text(encoding="utf-8"))
        self.assertNotIn("Process.Start", PRESETS)
        self.assertNotIn("SendToolRequest(", PRESETS)


if __name__ == "__main__":
    unittest.main()
