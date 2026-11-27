using System;
using System.Collections.Generic;
using System.Drawing;

namespace Satou.Desktop;

// Theme and page capability stay independent of runtime/tool permissions.
// The palette affects presentation only, never persisted model settings.
internal sealed record SettingsVisualTheme(
    string Title, string Subtitle, Color Background, Color Surface,
    Color Sidebar, Color Border, Color Foreground, Color Muted, Color Accent,
    Color Selection)
{
    internal static SettingsVisualTheme ForPack(string? packId) =>
        packId != null && packId.StartsWith("capri-", StringComparison.Ordinal)
            ? new("Capri", "NIGHT CITY // AVATAR CONTROL",
                Color.FromArgb(22, 11, 27), Color.FromArgb(43, 18, 44),
                Color.FromArgb(29, 12, 33), Color.FromArgb(117, 43, 83),
                Color.FromArgb(255, 231, 246), Color.FromArgb(181, 150, 181),
                Color.FromArgb(255, 66, 151), Color.FromArgb(70, 26, 62))
            : new("Satou", "DESKTOP ASSISTANT // SETTINGS",
                Color.FromArgb(19, 23, 31), Color.FromArgb(29, 35, 47),
                Color.FromArgb(22, 27, 37), Color.FromArgb(49, 59, 77),
                Color.FromArgb(232, 238, 248), Color.FromArgb(150, 163, 183),
                Color.FromArgb(118, 159, 239), Color.FromArgb(38, 51, 73));

    internal bool IsCapri => Title == "Capri";
}

internal static class SettingsPageRegistry
{
    private static readonly HashSet<string> CapriOnly =
        new(StringComparer.Ordinal) {
            "Capri", "Capri Pose", "Capri Gesture",
            "Capri Gesture Mapping",
            "Random Events", "Behavior"
        };

    internal static bool Visible(string pageName, bool capri) =>
        capri || !CapriOnly.Contains(pageName);

    internal static string Group(string pageName, bool capri) =>
        pageName switch {
            "Appearance" or "Desktop Dock" => "APPEARANCE",
            "Teleport FX" => capri ? "CAPRI AVATAR" : "EFFECTS",
            "Capri" or "Capri Pose" or "Capri Gesture" or
            "Capri Gesture Mapping" or
            "Random Events" or "Behavior"
                => "CAPRI AVATAR",
            "Voice" or "Voice Studio" => "VOICE",
            "AI Models" or "Modes" or "Runtime" => "MODELS & RUNTIME",
            "Controls" => "SYSTEM",
            "Chat" => "CHAT",
            _ => "MEMORY & PERSONA"
        };

    internal static int Order(string pageName, bool capri) =>
        Group(pageName, capri) switch {
            "APPEARANCE" => 0,
            "CAPRI AVATAR" => 1,
            "VOICE" => capri ? 2 : 4,
            "MODELS & RUNTIME" => capri ? 3 : 1,
            "CHAT" => capri ? 4 : 2,
            "EFFECTS" => 3,
            "MEMORY & PERSONA" => capri ? 5 : 3,
            "SYSTEM" => 6,
            _ => 7
        };

    internal static string Label(string pageName) => pageName switch {
        "Capri" => "Avatar",
        "Capri Pose" => "Pose & Surface",
        "Capri Gesture" => "Gesture Control",
        "Capri Gesture Mapping" => "Gesture Mapping",
        "Behavior" => "Motion",
        "Desktop Dock" => "Dock",
        "AI Models" => "Models",
        "Controls" => "Shortcuts",
        "Memory Suggestions" => "Memory Review",
        _ => pageName
    };
}
