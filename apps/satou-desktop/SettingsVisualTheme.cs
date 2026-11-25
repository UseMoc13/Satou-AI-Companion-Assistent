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
                Color.FromArgb(245, 247, 252), Color.White,
                Color.FromArgb(235, 239, 249), Color.FromArgb(215, 222, 235),
                Color.FromArgb(32, 42, 64), Color.FromArgb(103, 116, 140),
                Color.FromArgb(67, 112, 221), Color.FromArgb(219, 230, 254));

    internal bool IsCapri => Title == "Capri";
}

internal static class SettingsPageRegistry
{
    private static readonly HashSet<string> CapriOnly =
        new(StringComparer.Ordinal) {
            "Capri", "Capri Pose", "Random Events", "Behavior"
        };

    internal static bool Visible(string pageName, bool capri) =>
        capri || !CapriOnly.Contains(pageName);

    internal static string Group(string pageName, bool capri) =>
        pageName switch {
            "Appearance" or "Desktop Dock" => "APPEARANCE",
            "Capri" or "Capri Pose" or "Random Events" or "Behavior"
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
            "MEMORY & PERSONA" => capri ? 5 : 3,
            "SYSTEM" => 6,
            _ => 7
        };

    internal static string Label(string pageName) => pageName switch {
        "Capri" => "Avatar",
        "Capri Pose" => "Pose & Surface",
        "Behavior" => "Motion",
        "Desktop Dock" => "Dock",
        "AI Models" => "Models",
        "Controls" => "Shortcuts",
        "Memory Suggestions" => "Memory Review",
        _ => pageName
    };
}
