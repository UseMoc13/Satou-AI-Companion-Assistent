using System;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private CapriCommandPresetMenu? capriCommandPresets;
    private string? capriCommandPresetsTheme;

    private bool CanKeepCommandPresets() =>
        CanUseDockModules(false, allowAvatarDrag: true);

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
            string? root = FindProjectRoot();
            var preferences = CapriCommandPresetPreferences.Load(root);
            capriCommandPresets = new CapriCommandPresetMenu(
                preferences,
                dockPrefs.Theme,
                root,
                ExecuteCapriCommandPreset,
                SaveCapriCommandPresetPreferences);
            capriCommandPresetsTheme = dockPrefs.Theme;
            capriCommandPresets.VisibleChanged += (_, _) => {
                if (capriCommandPresets is { Visible: true })
                    EnsureTopmost(force: true);
            };
        }

        capriHoverBar?.Hide();
        capriComposer?.Hide();
        capriAnswerBox?.Hide();
        dockMusic?.HideTemporarily();
        capriCommandPresets.ApplyPalette(dockPrefs.Theme);
        if (!capriCommandPresets.ShowAboveDock(
            dock,
            dock.SettingsButtonScreenBounds,
            HoverVisualBounds()))
            ShowSurfaceHint("Menu preset membutuhkan ruang di atas dock pada area kerja monitor.");
    }

    private bool SaveCapriCommandPresetPreferences(
        CapriCommandPresetPreferences preferences)
    {
        string? root = FindProjectRoot();
        bool saved = CapriCommandPresetPreferences.Save(root, preferences);
        if (saved)
            CapriCommandPresetIconCatalog.CleanupUnreferenced(root, preferences);
        return saved;
    }

    private bool ExecuteCapriCommandPreset(string command)
    {
        if (!CanKeepCommandPresets() ||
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
