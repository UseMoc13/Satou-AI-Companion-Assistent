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
            "Capri Gesture Mapping", "Capri PC Control",
            "Random Events", "Behavior", "Avatar Interaction"
        };

    internal static bool Visible(string pageName, bool capri) =>
        capri || !CapriOnly.Contains(pageName);

    internal static string Group(string pageName, bool capri) =>
        pageName switch {
            "Appearance" or "Desktop Dock" => "APPEARANCE",
            "Teleport FX" => capri ? "CAPRI AVATAR" : "EFFECTS",
            "Capri" or "Capri Pose" or "Capri Gesture" or
            "Capri Gesture Mapping" or
            "Random Events" or "Behavior" or "Avatar Interaction"
                => "CAPRI AVATAR",
            "Capri PC Control" => "ASSISTANT TOOLS",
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
            "ASSISTANT TOOLS" => 2,
            "VOICE" => capri ? 3 : 4,
            "MODELS & RUNTIME" => capri ? 4 : 1,
            "CHAT" => capri ? 5 : 2,
            "EFFECTS" => 3,
            "MEMORY & PERSONA" => capri ? 6 : 3,
            "SYSTEM" => 7,
            _ => 7
        };

    internal static string Label(string pageName) => pageName switch {
        "Capri" => "Avatar",
        "Capri Pose" => "Pose & Surface",
        "Capri Gesture" => "Gesture Control",
        "Capri Gesture Mapping" => "Gesture Mapping",
        "Capri PC Control" => "PC Control",
        "Behavior" => "Motion",
        "Desktop Dock" => "Dock",
        "AI Models" => "Models",
        "Controls" => "Shortcuts",
        "Memory Suggestions" => "Memory Review",
        _ => pageName
    };
}


/// <summary>
/// Pure bounds calculation for the separate Gesture Mapping popover.
/// Unlike a ComboBox child dropdown, its ToolStripDropDown is a native
/// top-level popup and must fit the current monitor's work area.
/// This class is presentation-only; no camera or OS actions.
/// </summary>
internal static class CapriMappingPopupPlacement
{
    internal static Rectangle Place(
        Rectangle anchorScreen, Rectangle workArea,
        int desiredWidth, int desiredHeight)
    {
        if (workArea.Width <= 0 || workArea.Height <= 0 ||
            desiredWidth <= 0 || desiredHeight <= 0)
            return Rectangle.Empty;
        int width = Math.Min(workArea.Width, Math.Max(160, desiredWidth));
        int height = Math.Min(workArea.Height, Math.Max(32, desiredHeight));
        int below = Math.Max(0, workArea.Bottom - anchorScreen.Bottom);
        int above = Math.Max(0, anchorScreen.Top - workArea.Top);
        bool flipAbove = below < height && above > below;
        int available = flipAbove ? above : below;
        int shownHeight = Math.Max(1, Math.Min(height, available));
        int x = Math.Clamp(anchorScreen.Left, workArea.Left,
            workArea.Right - width);
        int proposedY = flipAbove
            ? anchorScreen.Top - shownHeight
            : anchorScreen.Bottom;
        int y = Math.Clamp(proposedY, workArea.Top,
            workArea.Bottom - shownHeight);
        return new Rectangle(x, y, width, shownHeight);
    }
}

// One popup gets one close request. MarkClosed is called by WinForms'
// actual Closed event, including outside click / ESC / owner cleanup.
// Pure state contract: never force disposal during WmMouseUp/Closed.
internal sealed class CapriMappingPopupCloseGate
{
    private int stage; // 0=open, 1=queued, 2=closed

    internal bool IsClosed => stage == 2;

    internal bool TryQueueClose()
    {
        if (stage != 0) return false;
        stage = 1;
        return true;
    }

    internal void MarkClosed() => stage = 2;
}


// G20: one pending popup OPEN event per picker. A WinForms button's
// WM_MOUSEUP must finish before showing a ToolStripDropDown, or the
// native modal menu filter can dismiss it as an outside click.
internal sealed class CapriMappingPopupOpenGate
{
    private bool queued;
    internal bool IsQueued => queued;
    internal bool TryQueueOpen()
    {
        if (queued) return false;
        queued = true;
        return true;
    }

    internal void Completed() => queued = false;
}


// G21.1: no native menu-manager events or external windows required to
// decide whether a click should close the Night City mapping popup.
// The activation click on the picker itself stays INSIDE by design.
internal static class CapriMappingPopupDismissPolicy
{
    internal static bool ShouldDismiss(
        System.Drawing.Rectangle pickerScreen,
        System.Drawing.Rectangle popupScreen,
        System.Drawing.Point clickScreen)
    {
        return !pickerScreen.Contains(clickScreen) &&
               !popupScreen.Contains(clickScreen);
    }
}


// G21.1.1: independently testable Settings dropdown focus state.
// Compiled by both Capri's WinForms desktop and the headless desktop-smoke
// project; it does not instantiate SettingsForm, open windows or move input.
// Only actual UI events may mark a native list or mapping popup as open.
internal sealed class CapriSettingsDropdownFocusGate
{
    private readonly HashSet<object> nativeOpen = new();
    private bool mappingOpen;

    internal bool HasOpenDropdown => nativeOpen.Count > 0 || mappingOpen;
    internal int NativeOpenCount => nativeOpen.Count;

    internal void NativeOpened(object? selector)
    {
        if (selector != null) nativeOpen.Add(selector);
    }

    internal void NativeClosed(object? selector)
    {
        if (selector != null) nativeOpen.Remove(selector);
    }

    internal void SetMappingVisible(bool visible) => mappingOpen = visible;
}


// G21.1.2: one native Gesture Mapping popup per SettingsForm at a time.
// A new picker waits for the *actual Closed event* of the old popup
// before opening. When the user navigates or closes Settings, any
// deferred opening is cancelled so an old popup cannot resurrect over
// a different page. No HWND, camera, input or persisted settings here.
internal sealed class CapriMappingPopupSessionGate
{
    private object? active;
    private Action? requestClose;
    private Action? pendingOpen;

    internal bool HasActive => active != null;
    internal bool HasPendingOpen => pendingOpen != null;

    internal bool TryBegin(object candidate, Action close, Action retryAfterClosed)
    {
        if (candidate == null || close == null || retryAfterClosed == null)
            return false;
        if (active == null) {
            active = candidate;
            requestClose = close;
            return true;
        }
        if (ReferenceEquals(active, candidate))
            return false;
        // Do NOT open over the old window: Close() is deferred by the
        // existing WinForms re-entrant disposal protection.
        pendingOpen = retryAfterClosed;
        requestClose?.Invoke();
        return false;
    }

    internal void Closed(object candidate)
    {
        // A late Closed from an older popup cannot clear a newer owner.
        if (!ReferenceEquals(active, candidate)) return;
        active = null;
        requestClose = null;
        var next = pendingOpen;
        pendingOpen = null;
        next?.Invoke();
    }

    internal void CloseAll()
    {
        // Page switch/Settings hide must not revive a queued picker.
        pendingOpen = null;
        requestClose?.Invoke();
    }
}


// G21.1.2: ToolStripDropDown.AutoClose=false pre-cancels non-CloseCalled
// close reasons in WinForms, including AppClicked/ItemClicked/Keyboard.
// Every local explicit close (ESC, click outside, item pick, navigation,
// owner hide) MUST use CloseCalled; the UI can log the original reason,
// but it cannot pass that reason to ToolStripDropDown.Close().
internal static class CapriMappingPopupClosePolicy
{
    internal static System.Windows.Forms.ToolStripDropDownCloseReason ExplicitReason(
        System.Windows.Forms.ToolStripDropDownCloseReason requested)
        => System.Windows.Forms.ToolStripDropDownCloseReason.CloseCalled;
}
