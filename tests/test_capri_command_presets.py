import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PRESETS = (ROOT / "apps/satou-desktop/CapriCommandPresets.cs").read_text(encoding="utf-8")
PREFERENCES = (ROOT / "apps/satou-desktop/CapriCommandPresetPreferences.cs").read_text(encoding="utf-8")
SMOKE_PROJECT = (ROOT / "apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj").read_text(encoding="utf-8")
ASSETS = (ROOT / "apps/satou-desktop/CapriCommandPresetAssets.cs").read_text(encoding="utf-8")
LAYOUT_DIALOG = (ROOT / "apps/satou-desktop/CapriCommandPresetLayoutNameDialog.cs").read_text(encoding="utf-8")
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
        self.assertIn("QueueOpenEditor(slotIndex)", PRESETS)

    def test_menu_uses_activating_surface_for_native_dropdown_controls(self):
        self.assertIn("CapriCommandPresetMenu : CapriDockModuleForm", PRESETS)
        self.assertIn(") : base(false)", PRESETS)
        menu = PRESETS.split("internal sealed class CapriCommandPresetMenu", 1)[1].split(
            "internal sealed class CapriCommandPresetEditor", 1
        )[0]
        self.assertNotIn("Deactivate +=", menu)
        self.assertIn("Show(dock)", menu)
        self.assertIn("BringToFront()", menu)

    def test_menu_is_centered_on_dock_and_can_layer_over_seated_capri(self):
        self.assertIn("CapriCommandPresetPlacement.Above", PRESETS)
        self.assertIn("work.Contains(bounds)", ASSETS)
        self.assertIn("bounds.Bottom <= dock.Top - gap", ASSETS)
        self.assertIn("dock.Left + (dock.Width - width) / 2", ASSETS)
        placement = ASSETS.split("internal static class CapriCommandPresetPlacement", 1)[1].split(
            "internal sealed class CapriCommandPresetTile", 1
        )[0]
        self.assertNotIn("avoid", placement)
        self.assertIn("TopMost = dock.TopMost || avatarTopMost", PRESETS)
        self.assertIn("PlaceAboveDock(dock,TopMost)", MODULES)
        self.assertNotIn("HoverVisualBounds()", INTEGRATION)
        self.assertIn("CanKeepCommandPresets()", MODULES)

    def test_menu_reposition_does_not_reissue_same_bounds_and_editor_keeps_surface(self):
        self.assertIn("CanUseDockModules(false, allowAvatarDrag: true)", INTEGRATION)
        self.assertIn("capriCommandPresets is {Visible:true}", MODULES)
        self.assertIn("capriCommandPresets.PlaceAboveDock", MODULES)
        self.assertIn("if (Bounds != placement) Bounds = placement", PRESETS)
        self.assertIn("if (TopMost != targetTopMost) TopMost = targetTopMost", PRESETS)
        self.assertIn("renderedWidth == width", PRESETS)
        self.assertIn("renderedWidth = width", PRESETS)
        self.assertIn("ReassertCapriOverlay(capriCommandPresets)", AVATAR)
        self.assertIn("presets.Visible || presets.EditorOpen", MODULES)

    def test_editor_open_is_deferred_until_native_mouse_event_finishes(self):
        self.assertIn("private void QueueOpenEditor(int selectedSlot)", PRESETS)
        self.assertIn("BeginInvoke((Action)(() => OpenEditor(selectedSlot)))", PRESETS)
        self.assertIn("QueueOpenEditor(slotIndex)", PRESETS)

    def test_editor_is_topmost_modal_and_restores_menu_after_edit(self):
        self.assertIn("internal bool EditorOpen => editorOpen;", PRESETS)
        self.assertIn("bool restoreMenu = Visible;", PRESETS)
        self.assertIn("if (restoreMenu) Hide();", PRESETS)
        self.assertIn("TopMost = true", PRESETS)
        self.assertIn("editor.ShowDialog()", PRESETS)
        self.assertNotIn("editor.ShowDialog(this)", PRESETS)
        self.assertIn("canKeepSurface()", PRESETS)
        self.assertIn("ShowAboveDock(placementDock, lastAvatarTopMost)", PRESETS)

    def test_slot_picker_uses_committed_selection_and_remains_native(self):
        self.assertIn("slotPicker.SelectionChangeCommitted", PRESETS)
        self.assertIn("DropDownHeight = 300", PRESETS)
        self.assertIn("MaxDropDownItems = 12", PRESETS)

    def test_icon_gallery_selection_is_reversible_and_has_larger_targets(self):
        self.assertIn("Dictionary<string, Button> iconButtons", PRESETS)
        self.assertIn("Size = new Size(42, 38)", PRESETS)
        self.assertIn("UpdateIconGallerySelection()", PRESETS)
        self.assertIn("pair.Value.FlatAppearance.BorderSize = selected ? 2 : 1", PRESETS)
        self.assertIn("customIconFile = \"\"", PRESETS)
        self.assertIn("SelectBuiltInIcon(item.Glyph)", PRESETS)

    def test_editor_actions_have_explicit_handlers_and_clear_refreshes_preview(self):
        self.assertIn("save.Click += (_, _) => SaveAndClose();", PRESETS)
        self.assertIn("cancel.Click += (_, _) => { DialogResult = DialogResult.Cancel; Close(); };", PRESETS)
        self.assertIn("clear.Click += (_, _) => {", PRESETS)
        self.assertIn("RefreshCommandSuggestions();", PRESETS)
        self.assertIn("private void SaveAndClose()", PRESETS)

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

    def test_preferences_support_multiple_named_layouts_and_preserve_legacy_slots(self):
        self.assertIn("internal const int MaxLayouts = 20;", PREFERENCES)
        self.assertIn("string ActiveLayoutId = \"\"", PREFERENCES)
        self.assertIn("CapriCommandPresetLayout[]? Layouts", PREFERENCES)
        self.assertIn("internal CapriCommandPresetSlot[] ActiveSlots", PREFERENCES)
        self.assertIn("WithActiveSlots", PREFERENCES)
        self.assertIn("if (value.Layouts == null)", PREFERENCES)
        self.assertIn("legacySlots.ToArray()", PREFERENCES)
        self.assertIn("layouts.Select(layout => layout.Name)", PREFERENCES)

    def test_layout_navigation_is_centered_between_previous_and_next_buttons(self):
        self.assertIn('previousLayoutButton = NavigationButton("‹")', PRESETS)
        self.assertIn('nextLayoutButton = NavigationButton("›")', PRESETS)
        self.assertIn("layoutNameButton.Click += (_, _) => ShowLayoutMenu();", PRESETS)
        self.assertIn("UpdateLayoutNavigation()", PRESETS)
        self.assertIn("previousLayoutButton.Enabled = index > 0", PRESETS)
        self.assertIn("nextLayoutButton.Enabled = index >= 0 && index < count - 1", PRESETS)
        self.assertIn('shell.Controls.Add(navigation, 0, 3)', PRESETS)

    def test_layout_menu_disposes_snapshot_after_clearing_live_collection(self):
        menu = PRESETS.split("private void ShowLayoutMenu()", 1)[1].split(
            "private void QueueLayoutAction", 1
        )[0]
        self.assertIn("layoutMenu.Items.Cast<ToolStripItem>().ToArray()", menu)
        self.assertIn("layoutMenu.Items.Clear();", menu)
        self.assertIn("foreach (ToolStripItem item in previousItems)", menu)
        self.assertNotIn("foreach (ToolStripItem item in layoutMenu.Items)", menu)

    def test_layout_menu_can_add_rename_delete_and_select_pages(self):
        self.assertIn("Tambah layout…", PRESETS)
        self.assertIn("Ganti nama layout…", PRESETS)
        self.assertIn("Hapus layout…", PRESETS)
        self.assertIn("private void AddLayout()", PRESETS)
        self.assertIn("private void RenameLayout()", PRESETS)
        self.assertIn("private void DeleteLayout()", PRESETS)
        self.assertIn("private void QueueLayoutAction(Action action)", PRESETS)
        self.assertIn("Enabled = preferences.Layouts.Length > 1", PRESETS)
        self.assertIn("MaxLayouts", PRESETS)

    def test_layout_name_dialog_validates_and_limits_names(self):
        self.assertIn("MaxLength = 32", LAYOUT_DIALOG)
        self.assertIn("Func<string, string?> validate", LAYOUT_DIALOG)
        self.assertIn("dialog.DialogResult = DialogResult.OK", LAYOUT_DIALOG)
        self.assertIn("StartPosition = FormStartPosition.CenterScreen", LAYOUT_DIALOG)

    def test_preset_editor_and_icon_cleanup_keep_each_layout_independent(self):
        self.assertIn("slots = original.ActiveSlots.ToArray()", PRESETS)
        self.assertIn("original.WithActiveSlots(slots.ToArray())", PRESETS)
        self.assertIn("preferences.Layouts!.SelectMany(layout => layout.Slots!)", ASSETS)
        self.assertIn("CleanupUnreferenced(projectRoot, preferences)", PRESETS)


if __name__ == "__main__":
    unittest.main()
