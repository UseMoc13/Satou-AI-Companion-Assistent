import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PRESETS = (ROOT / "apps/satou-desktop/CapriCommandPresets.cs").read_text(encoding="utf-8")
PREFERENCES = (ROOT / "apps/satou-desktop/CapriCommandPresetPreferences.cs").read_text(encoding="utf-8")
SMOKE_PROJECT = (ROOT / "apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj").read_text(encoding="utf-8")
ASSETS = (ROOT / "apps/satou-desktop/CapriCommandPresetAssets.cs").read_text(encoding="utf-8")
DOCK = (ROOT / "apps/satou-desktop/CompanionDock.cs").read_text(encoding="utf-8")
MODULES = (ROOT / "apps/satou-desktop/AvatarForm.CapriDockModules.cs").read_text(encoding="utf-8")
INTEGRATION = (ROOT / "apps/satou-desktop/AvatarForm.CapriCommandPresets.cs").read_text(encoding="utf-8")
AVATAR = (ROOT / "apps/satou-desktop/AvatarForm.cs").read_text(encoding="utf-8")


class CapriCommandPresetsTests(unittest.TestCase):
    def test_preset_store_has_exactly_twelve_validated_slots(self):
        self.assertIn("internal const int SlotCount = 12;", PREFERENCES)
        self.assertIn("Slots is { Length: SlotCount }", PREFERENCES)
        self.assertIn('capri-command-presets.json', PREFERENCES)
        self.assertIn("public string IconFile { get; init; }", PREFERENCES)

    def test_smoke_project_links_preset_models_and_assets(self):
        self.assertIn("CapriCommandPresetPreferences.cs", SMOKE_PROJECT)
        self.assertIn("CapriCommandPresetAssets.cs", SMOKE_PROJECT)

    def test_menu_switches_between_six_and_twelve_visible_slots(self):
        self.assertIn("preferences.Expanded ? 12 : 6", PRESETS)
        self.assertIn('expandButton.Text = preferences.Expanded ? "6 SLOT" : "12 SLOT";', PRESETS)
        self.assertIn("ToggleExpanded()", PRESETS)
        self.assertIn("grid.AutoScroll = true", PRESETS)

    def test_settings_right_click_opens_presets_only_for_modular_capri(self):
        self.assertIn('moduleAction?.Invoke("command-presets")', DOCK)
        self.assertIn("if (Modular) moduleAction?.Invoke", DOCK)
        self.assertIn("else chat();", DOCK)
        self.assertIn("SettingsButtonScreenBounds", DOCK)

    def test_slot_click_executes_through_existing_capri_chat_route(self):
        self.assertIn("submitCommand(slot.Command)", PRESETS)
        self.assertIn("SubmitCapriQuick(text, suppressPassivePreview: true)", INTEGRATION)
        self.assertIn('case "command-presets"', MODULES)

    def test_each_slot_can_edit_name_icon_and_command(self):
        self.assertIn("nameEditor = EditorBox(32)", PRESETS)
        self.assertIn("iconEditor = EditorBox(8)", PRESETS)
        self.assertIn("MaxLength = 500", PRESETS)
        self.assertIn("OpenEditor(slotIndex)", PRESETS)

    def test_menu_uses_passive_desktop_tool_surface_and_does_not_hide_on_deactivate(self):
        self.assertIn("CapriCommandPresetMenu : CapriDockModuleForm", PRESETS)
        self.assertIn(") : base(true)", PRESETS)
        menu = PRESETS.split("internal sealed class CapriCommandPresetMenu", 1)[1].split(
            "internal sealed class CapriCommandPresetEditor", 1
        )[0]
        self.assertNotIn("Deactivate +=", menu)
        self.assertIn("Show(dock)", menu)
        self.assertIn("BringToFront()", menu)

    def test_expanded_menu_stays_above_dock_and_avoids_seated_capri(self):
        self.assertIn("CapriCommandPresetPlacement.Above", PRESETS)
        self.assertIn("work.Contains(bounds)", ASSETS)
        self.assertIn("bounds.Bottom > dock.Top - gap", ASSETS)
        self.assertIn("bounds.IntersectsWith(avoid)", ASSETS)
        self.assertIn("HoverVisualBounds()", INTEGRATION)
        self.assertIn("PlaceAboveDock(", MODULES)
        self.assertIn("CanKeepCommandPresets()", MODULES)

    def test_menu_is_repositioned_and_kept_when_avatar_is_dragged_or_hovered(self):
        self.assertIn("CanUseDockModules(false, allowAvatarDrag: true)", INTEGRATION)
        self.assertIn("capriCommandPresets is {Visible:true}", MODULES)
        self.assertIn("capriCommandPresets.PlaceAboveDock", MODULES)
        self.assertIn("capriCommandPresets is {Visible:true,IsDisposed:false}", MODULES)
        self.assertIn("ReassertCapriOverlay(capriCommandPresets)", AVATAR)

    def test_editor_uses_local_command_discovery_for_live_recommendations(self):
        self.assertIn("CapriCommandDiscovery.Search(DiscoveryQuery(), projectRoot)", PRESETS)
        self.assertIn("CapriCommandDiscovery.TrySelect(", PRESETS)
        self.assertIn("commandSuggestions", PRESETS)
        self.assertIn("pilih untuk mengisi draft, tidak langsung menjalankan", PRESETS)

    def test_builtin_and_custom_image_icons_are_supported_locally(self):
        self.assertIn("BuiltIn =", ASSETS)
        self.assertIn("OpenFileDialog", PRESETS)
        self.assertIn("CapriCommandPresetIconCatalog.Import", PRESETS)
        self.assertIn("CapriCommandPresetIconCatalog.Load", PRESETS)
        self.assertIn("capri-command-preset-icons/", ASSETS)
        self.assertIn("CleanupUnreferenced", ASSETS)
        self.assertIn("Image.FromStream(input, false, true)", ASSETS)
        self.assertNotIn("Image.FromFile", ASSETS)
        self.assertNotIn("HttpClient", ASSETS)

    def test_presets_do_not_bypass_the_existing_tool_router(self):
        self.assertIn("TrySubmitDockQuick", (ROOT / "apps/satou-desktop/ChatPanel.cs").read_text(encoding="utf-8"))
        self.assertNotIn("Process.Start", PRESETS)
        self.assertNotIn("SendToolRequest(", PRESETS)


if __name__ == "__main__":
    unittest.main()
