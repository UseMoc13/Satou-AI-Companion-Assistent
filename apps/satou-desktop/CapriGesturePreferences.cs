using System;
using System.IO;
using System.Linq;
using System.Text.Json;

namespace Satou.Desktop;

// Capri-only local tuning. Persisting settings NEVER starts the camera,
// grants a tool permission, or authorizes Windows input.
internal sealed record CapriGesturePreferences(
    string Speed = "balanced",
    int CursorSensitivity = 100,
    string Smoothing = "balanced",
    int ScrollSensitivity = 100,
    int ScrollUnits = 240,
    int ThumbDeadzonePercent = 100,
    bool LeftHoldEnabled = false,
    bool RightHoldEnabled = false,
    bool ScrollEnabled = true,
    int ThumbDeadzoneHeightPercent = 100,
    int SessionMinutes = 10,
    bool PreviewEnabled = true,
    int CursorLandmark = 8,
    int ActionRateWindowSeconds = 10,
    int ButtonActionLimit = 12,
    int DragActionLimit = 4,
    int ScrollActionLimit = 100,
    string NeutralRearmPose = "cursor_move",
    int DragRateWindowSeconds = 30,
    int ScrollRateWindowSeconds = 60,
    bool HoldToTalkEnabled = false,
    string HoldToTalkPose = "pinky_only")
{
    // Preview controls are display-only, never camera/mic/gesture consent.
    // Init-only fields preserve the old positional JSON record shape.
    // CUI: saving preferences grants no live session.
    public bool DictationEnabled { get; init; } = false;
    public string DictationPose { get; init; } = "";
    // Property getter avoids static initialization ordering and keeps both
    // selectors on the same established 14-pose catalogue.
    internal static string[] DictationPoseChoices =>
        new[] { "" }.Concat(HoldToTalkPoseChoices).ToArray();
    internal bool DictationValid =>
        DictationPose != null && Array.IndexOf(DictationPoseChoices, DictationPose) >= 0 &&
        (!DictationEnabled || (DictationPose.Length > 0 &&
            DictationPose != NeutralRearmPose &&
            (!HoldToTalkEnabled || (HoldToTalkPose != DictationPose &&
                HoldToTalkPose != NeutralRearmPose &&
                Array.IndexOf(HoldToTalkPoseChoices, HoldToTalkPose) >= 0))));
    public string PreviewMode { get; init; } = "shown"; // shown/hidden/off
    public string PreviewSize { get; init; } = "medium";
    public string PreviewPosition { get; init; } = "top_right";
    public bool PreviewTopMost { get; init; } = false;
    // G24.4: display-only skin, NEVER an input, camera, microphone
    // consent or cloud preference. Default matches Capri Night City.
    public string PreviewTheme { get; init; } = "night_city";
    // G24.5: display-only status for a real ACTION RATE refusal. Does not
    // enable mapping, remove quotas or change the mouse input policy.
    public bool CursorFeedbackEnabled { get; init; } = true;
    // Existing label is preserved as the cooldown label, even for
    // older saved preferences. Other labels are display-only.
    public string CursorFeedbackText { get; init; } = "Cooldown";
    public string CursorFeedbackRearmText { get; init; } = "Rearm";
    public string CursorFeedbackHoldText { get; init; } = "Hold...";
    public string CursorFeedbackHandoffText { get; init; } = "Handoff";
    public string CursorFeedbackRateText { get; init; } = "Rate Limit";
    public string CursorFeedbackFontTheme { get; init; } = "night_city";
    public string CursorFeedbackPosition { get; init; } = "auto";
    // Historical with { PreviewEnabled = false } must still mean OFF.
    internal string EffectivePreviewMode =>
        !PreviewEnabled && PreviewMode == "shown" ? "off" : PreviewMode;

    internal static readonly string[] PreviewThemes = {
        "night_city", "modern_black", "night_city_dock"
    };
    internal static readonly string[] CursorFeedbackFonts = {
        "night_city", "modern_black", "terminal", "classic"
    };
    internal static readonly string[] CursorFeedbackPositions = {
        "auto", "top", "bottom", "left", "right"
    };
    internal static bool ValidCursorFeedbackText(string? text) =>
        text is { Length: >= 1 and <= 24 } &&
        text == text.Trim() &&
        Array.TrueForAll(text.ToCharArray(), c =>
            char.IsLetterOrDigit(c) || c is ' ' or '-' or '_' or '.' or '!' or '?');
    internal static readonly string[] PreviewModes = { "shown", "hidden", "off" };
    internal static readonly string[] PreviewSizes = { "tiny", "small", "medium", "large" };
    internal static readonly string[] PreviewPositions = {
        "top_left", "top_right", "bottom_left", "bottom_right"
    };
    internal static readonly int[] CursorLandmarkChoices = { 8, 6, 5, 9 };
    internal static readonly int[] ActionRateWindowChoices = { 5, 10, 15, 30 };
    internal static readonly int[] ButtonActionLimitChoices = { 6, 12, 20, 30 };
    internal static readonly int[] DragActionLimitChoices = { 2, 4, 6 };
    internal static readonly int[] ScrollActionLimitChoices = { 50, 100, 150 };
    internal static readonly int[] DragRateWindowChoices = { 10, 20, 30 };
    internal static readonly int[] ScrollRateWindowChoices = { 15, 30, 60 };
    internal static readonly string[] HoldToTalkPoseChoices = {
        "pinky_only", "ring_only", "middle_only", "thumb_only",
        "shaka", "index_only", "fist", "thumb_index", "peace",
        "ok", "horns", "ily", "thumb_index_middle", "index_middle_ring"
    };
    internal static readonly string[] NeutralRearmPoseChoices = {
        "cursor_move", "open_palm", "index_only", "thumb_only",
        "middle_only", "ring_only", "pinky_only"
    };
    internal static CapriGesturePreferences Default { get; } = new();

    internal bool Valid =>
        Speed is ("balanced" or "fast") &&
        CursorSensitivity is >= 70 and <= 150 &&
        Smoothing is ("smooth" or "balanced" or "responsive") &&
        ScrollSensitivity is >= 70 and <= 150 &&
        ScrollUnits is (120 or 240 or 360) &&
        ThumbDeadzonePercent is >= 10 and <= 200 &&
        ThumbDeadzoneHeightPercent is >= 10 and <= 200 &&
        SessionMinutes is (0 or 5 or 10 or 15 or 30 or 60) &&
        PreviewMode is ("shown" or "hidden" or "off") &&
        PreviewTheme is ("night_city" or "modern_black" or "night_city_dock") &&
        ValidCursorFeedbackText(CursorFeedbackText) &&
        ValidCursorFeedbackText(CursorFeedbackRearmText) &&
        ValidCursorFeedbackText(CursorFeedbackHoldText) &&
        ValidCursorFeedbackText(CursorFeedbackHandoffText) &&
        ValidCursorFeedbackText(CursorFeedbackRateText) &&
        CursorFeedbackFontTheme is ("night_city" or "modern_black" or "terminal" or "classic") &&
        CursorFeedbackPosition is ("auto" or "top" or "bottom" or "left" or "right") &&
        PreviewSize is ("tiny" or "small" or "medium" or "large") &&
        PreviewPosition is ("top_left" or "top_right" or
                             "bottom_left" or "bottom_right") &&
        CursorLandmark is (8 or 6 or 5 or 9) &&
        ActionRateWindowSeconds is (5 or 10 or 15 or 30) &&
        ButtonActionLimit is (6 or 12 or 20 or 30) &&
        DragActionLimit is (2 or 4 or 6) &&
        ScrollActionLimit is (50 or 100 or 150) &&
        DragRateWindowSeconds is (10 or 20 or 30) &&
        ScrollRateWindowSeconds is (15 or 30 or 60) &&
        Array.IndexOf(HoldToTalkPoseChoices, HoldToTalkPose) >= 0 && DictationValid &&
        NeutralRearmPose is ("cursor_move" or "open_palm" or
            "index_only" or "thumb_only" or "middle_only" or
            "ring_only" or "pinky_only");

    internal static string PathFor(string root) =>
        Path.Combine(root, "workspace", "avatar",
                     "capri-gesture-preferences.json");

    internal static CapriGesturePreferences Load(string? root)
    {
        if (root == null) return Default;
        try
        {
            string path = PathFor(root);
            if (!File.Exists(path) || new FileInfo(path).Length > 4096 ||
                (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                return Default;
            string content = File.ReadAllText(path);
            using var doc = JsonDocument.Parse(content,
                new JsonDocumentOptions { MaxDepth = 3 });
            if (doc.RootElement.ValueKind != JsonValueKind.Object)
                return Default;
            var seen = new System.Collections.Generic.HashSet<string>(
                StringComparer.Ordinal);
            foreach (var item in doc.RootElement.EnumerateObject())
                if (!seen.Add(item.Name)) return Default;
            var value = JsonSerializer.Deserialize<CapriGesturePreferences>(content);
            // Legacy local JSON had only horizontal sizing. A missing height
            // must preserve the old geometry, not reset saved gesture tuning.
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(ThumbDeadzoneHeightPercent), out _))
                value = value with { ThumbDeadzoneHeightPercent = 100 };
            // .NET may deserialize missing positional fields as default(T):
            // 0 => manual unlimited session and false => HIDDEN camera.
            // NEVER silently upgrade an older saved preference into either.
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(SessionMinutes), out _))
                value = value with { SessionMinutes = 10 };
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(PreviewEnabled), out _))
                value = value with { PreviewEnabled = true };
            // Historic PreviewEnabled=false means render OFF, not a
            // surprise hidden preview window. Do not rewrite on Load.
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(PreviewMode), out _))
                value = value with {
                    PreviewMode = value.PreviewEnabled ? "shown" : "off"
                };
            // G24.4: old G24.3 and earlier files have no theme. Keep
            // every existing saved size, mode, position and camera rule.
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(PreviewTheme), out _))
                value = value with { PreviewTheme = "night_city" };
            // G24.5 in-memory migration; loading never writes old preferences.
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(CursorFeedbackEnabled), out _))
                value = value with { CursorFeedbackEnabled = true };
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(CursorFeedbackText), out _))
                value = value with { CursorFeedbackText = "Cooldown" };
            // G24.5b safe, in-memory migration: previous custom
            // Cooldown text remains the chosen cooldown label.
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(CursorFeedbackRearmText), out _))
                value = value with { CursorFeedbackRearmText = "Rearm" };
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(CursorFeedbackHoldText), out _))
                value = value with { CursorFeedbackHoldText = "Hold..." };
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(CursorFeedbackHandoffText), out _))
                value = value with { CursorFeedbackHandoffText = "Handoff" };
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(CursorFeedbackRateText), out _))
                value = value with { CursorFeedbackRateText = "Rate Limit" };
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(CursorFeedbackFontTheme), out _))
                value = value with { CursorFeedbackFontTheme = "night_city" };
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(CursorFeedbackPosition), out _))
                value = value with { CursorFeedbackPosition = "auto" };
            // Older JSON lacks this field; missing positional int becomes 0.
            // Migrate in memory and preserve every other saved value.
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(CursorLandmark), out _))
                value = value with { CursorLandmark = 8 };
            // G22.2: old JSON never had the action-window field. Default
            // to responsive 10s IN MEMORY; do not rewrite on Load.
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(ActionRateWindowSeconds), out _))
                value = value with { ActionRateWindowSeconds = 10 };
            // Old local preferences lack these limits. Restore the prior
            // 12/4/100 counts in memory, never rewrite a file on Load.
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(ButtonActionLimit), out _))
                value = value with { ButtonActionLimit = 12 };
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(DragActionLimit), out _))
                value = value with { DragActionLimit = 4 };
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(ScrollActionLimit), out _))
                value = value with { ScrollActionLimit = 100 };
            // G22.3: missing legacy field keeps the existing any enabled
            // Cursor Move 150ms rearm policy. Load NEVER rewrites JSON.
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(NeutralRearmPose), out _))
                value = value with { NeutralRearmPose = "cursor_move" };
            // G22.4: missing window fields preserve the historical
            // fixed 30s Drag / 60s Scroll windows, in memory only.
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(DragRateWindowSeconds), out _))
                value = value with { DragRateWindowSeconds = 30 };
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(ScrollRateWindowSeconds), out _))
                value = value with { ScrollRateWindowSeconds = 60 };
            // Existing G22 profiles predate Hold-to-Talk. Missing string
            // fields must be restored in memory without resetting tuning.
            // The new microphone opt-in is ALWAYS OFF for legacy installs.
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(HoldToTalkPose), out _))
                value = value with { HoldToTalkPose = "pinky_only" };
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(HoldToTalkEnabled), out _))
                value = value with { HoldToTalkEnabled = false };
            return value?.Valid == true ? value : Default;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException
                                   or JsonException or ArgumentException)
        {
            return Default;
        }
    }

    internal static bool Save(string? root, CapriGesturePreferences value)
    {
        if (root == null || value == null || !value.Valid) return false;
        string? tmp = null;
        try
        {
            string directory = Path.Combine(root, "workspace", "avatar");
            string path = PathFor(root);
            foreach (string candidate in new[] {
                         root, Path.Combine(root, "workspace"),
                         directory, path })
                if ((File.Exists(candidate) || Directory.Exists(candidate)) &&
                    (File.GetAttributes(candidate) & FileAttributes.ReparsePoint) != 0)
                    return false;
            Directory.CreateDirectory(directory);
            tmp = Path.Combine(directory,
                ".capri-gesture-" + Guid.NewGuid().ToString("N") + ".tmp");
            File.WriteAllText(tmp, JsonSerializer.Serialize(value));
            File.Move(tmp, path, true);
            return true;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException
                                   or ArgumentException)
        {
            return false;
        }
        finally
        {
            if (tmp != null)
                try { File.Delete(tmp); }
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
        }
    }
}
