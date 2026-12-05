using System;
using System.Windows.Forms;

namespace Satou.Desktop;

internal sealed partial class AvatarForm
{
    private CapriCommandPresetMenu? capriCommandPresets;

    private void ToggleCapriCommandPresets()
    {
        if (dock is not { Visible: true, IsDisposed: false } ||
            !CanShowDockModules()) return;

        if (capriCommandPresets is { IsDisposed: false, Visible: true })
        {
            capriCommandPresets.Hide();
            return;
        }

        if (capriCommandPresets == null || capriCommandPresets.IsDisposed)
        {
            var preferences = CapriCommandPresetPreferences.Load(FindProjectRoot());
            capriCommandPresets = new CapriCommandPresetMenu(
                preferences,
                dockPrefs.Theme,
                ExecuteCapriCommandPreset,
                SaveCapriCommandPresetPreferences);
            capriCommandPresets.VisibleChanged += (_, _) =>
                EnsureTopmost(force: true);
        }

        capriHoverBar?.Hide();
        capriComposer?.Hide();
        capriAnswerBox?.Hide();
        capriCommandPresets.ApplyPalette(dockPrefs.Theme);
        capriCommandPresets.ShowNear(dock.SettingsButtonScreenBounds, dock);
    }

    private bool SaveCapriCommandPresetPreferences(
        CapriCommandPresetPreferences preferences) =>
        CapriCommandPresetPreferences.Save(FindProjectRoot(), preferences);

    private bool ExecuteCapriCommandPreset(string command)
    {
        if (!CanShowDockModules() ||
            chatPanel is not { IsDisposed: false, CanSwitchCharacter: true })
            return false;

        string text = command.Trim();
        if (text.Length == 0) return false;

        bool addressed = text.StartsWith("capri ", StringComparison.OrdinalIgnoreCase) ||
            text.StartsWith("capri,", StringComparison.OrdinalIgnoreCase);
        if (!addressed) text = "Capri, " + text;

        // Reuse the existing dock-quick submit path. The preset never launches
        // a process or bypasses the Python command router and its permissions.
        bool accepted = SubmitCapriQuick(text, suppressPassivePreview: true);
        if (accepted)
        {
            capriHoverBar?.Hide();
            capriComposer?.Hide();
            capriAnswerBox?.Hide();
        }
        return accepted;
    }
}
