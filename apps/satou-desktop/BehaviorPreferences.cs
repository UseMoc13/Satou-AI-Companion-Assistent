using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Text.Json;

namespace Satou.Desktop;

// Local visual preferences only. Never stores user speech, prompts, identity,
// private memory, tool grants or inferred emotional characteristics.
internal sealed record BehaviorPreferences(
    bool EnableReactions = true,
    bool EnableClickReactions = true,
    bool EnableBlink = true,
    string ExpressionMode = "events",
    bool OnSummoned = true,
    bool OnChatOpened = true,
    bool OnModelSwitched = true,
    bool OnRecording = true,
    bool OnProcessing = true,
    bool OnConfirming = true,
    bool OnSpeaking = true,
    string CapriDesktopPose = "modern",
    string CapriMouthMode = "chunk",
    bool AnimateDockExit = true,
    string TransitCapriStyle = "electric",
    string TransitOtherStyle = "fade",
    string TransitScope = "all",
    string TransitSpeed = "normal",
    string TransitIntensity = "medium",
    string TransitPrimaryColor = "auto",
    string TransitSecondaryColor = "auto",
    string TransitLinePattern = "jagged",
    int TransitLineCount = 3,
    int TransitLineWidth = 2,
    int TransitJitter = 50,
    int TransitGlitchStrength = 45,
    bool TransitShowBurst = true,
    int TransitCustomDurationMs = 0,
    bool WalkEnabled = false,
    int WalkSpeedPx = 220,
    int WalkDistancePx = 180,
    string WalkNativeFacing = "right",
    bool SceneRandomEvents = false,
    bool SceneRandomTeleport = false,
    bool SceneWindowPerch = false,
    int SceneIntervalSeconds = 120,
    bool SceneIdleGlitchEnabled = true,
    int SceneIdleGlitchSeconds = 12,
    bool SceneRandomMovement = false,
    int SceneMoveIntervalSeconds = 65,
    int SceneMoveMinDistance = 60,
    int SceneMoveMaxDistance = 240,
    int SceneMoveMinSpeed = 120,
    int SceneMoveMaxSpeed = 320,
    int SceneMoveMinIntervalSeconds = 15,
    int SceneSleepSeconds = 90,
    int ScenePerchSeconds = 90,
    int SceneLaydownSeconds = 75,
    bool SceneRandomTurn = false,
    int SceneTurnIntervalSeconds = 60,
    int CapriPerchScale = 100,
    int CapriLaydownScale = 100,
    int CapriSleepScale = 100,
    int CapriPerchTaskbarX = 0,
    int CapriPerchTaskbarY = 0,
    int CapriLaydownTaskbarX = 0,
    int CapriLaydownTaskbarY = 0,
    int CapriPerchWindowX = 0,
    int CapriPerchWindowY = 0,
    int CapriLaydownWindowX = 0,
    int CapriLaydownWindowY = 0,
    int CapriPerchWindowInset = 100,
    int CapriLaydownWindowInset = 160,
    int CapriPerchWindowFacing = 1,
    int CapriLaydownWindowFacing = 1,
    int SceneWeightGlitch = 18,
    int SceneWeightDance = 14,
    int SceneWeightSleep = 14,
    int SceneWeightPerch = 16,
    int SceneWeightLaydown = 16,
    int SceneWeightTeleport = 22,
    int SceneWeightIdle = 0,
    int SceneLandingIdle = 35,
    int SceneLandingPerch = 25,
    int SceneLandingLaydown = 20,
    int SceneLandingSleep = 15,
    int SceneLandingDance = 2,
    int SceneLandingGlitch = 3,
    int SceneGlitchChance = 100,
    int SceneMoveChance = 100,
    int SceneTurnChance = 100,
    bool CapriDropRestEnabled = true,
    int CapriDropRestDelay = 2,
    int CapriDropRestMode = 0,
    string CapriShadowColor = CapriShadowStyle.DefaultColor,
    int CapriShadowOpacity = CapriShadowStyle.DefaultOpacity,
    int CapriShadowLayers = CapriShadowStyle.DefaultLayers,
    int CapriFloatingReleaseChance = 12,
    int CapriFloatingRepeatDrops = 3,
    int CapriFloatingRepeatRadius = 90,
    int CapriShadowOffsetX = CapriShadowStyle.DefaultOffsetX,
    int CapriShadowOffsetY = CapriShadowStyle.DefaultOffsetY,
    CapriShadowLayerSettings[]? CapriShadowProfiles = null,
    int CapriPerchIconX = 0,
    int CapriPerchIconY = 0,
    int CapriPerchFolderX = 0,
    int CapriPerchFolderY = 0,
    int CapriPerchWindowEdgeMode = 0,
    int CapriPerchFacingMode = 0,
    // 0 = automatically face toward monitor center; 1 = left; 2 = right.
    int CapriPerchTaskbarFacingMode = 0,
    int CapriPerchDockFacingMode = 0,
    bool CapriMicroGlitchEnabled = true,
    int CapriMicroGlitchSeconds = 24,
    int CapriMicroGlitchChance = 45,
    int CapriIdleGlitchChance = 75,
    int CapriFloatingGlitchChance = 60,
    int CapriPerchGlitchChance = 45,
    int CapriPerchBlinkGlitchChance = 35,
    int CapriLaydownGlitchChance = 45,
    int CapriLaydownBlinkGlitchChance = 35,
    int TransitRibbonThickness = 7,
    int TransitRibbonThicknessVariance = 45,
    int TransitRibbonCurve = 65,
    int TransitRibbonJump = 35,
    int TransitRibbonJitter = 28,
    int TransitRibbonTwist = 55,
    int TransitRibbonCount = 6,
    int TransitRibbonFleckDensity = 60,
    string TransitRibbonPreset = "balanced",
    string CapriRecallLandingMode = "normal",
    bool SceneTeleportToWindows = true,
    bool SceneTeleportToTaskbar = true,
    bool SceneTeleportAllMonitors = true,
    int SceneLandingFloating = 25)
{
    internal static BehaviorPreferences Default => new();

    // Presets are values, not an extra renderer mode. Editing any control
    // changes the label to custom while preserving all other preferences.
    internal BehaviorPreferences WithRibbonPreset(string preset) => preset switch {
        "soft" => this with {
            TransitRibbonPreset = "soft", TransitRibbonThickness = 5,
            TransitRibbonThicknessVariance = 20, TransitRibbonCurve = 45,
            TransitRibbonJump = 10, TransitRibbonJitter = 15,
            TransitRibbonTwist = 35, TransitRibbonCount = 5,
            TransitRibbonFleckDensity = 35
        },
        "balanced" => this with {
            TransitRibbonPreset = "balanced", TransitRibbonThickness = 7,
            TransitRibbonThicknessVariance = 45, TransitRibbonCurve = 65,
            TransitRibbonJump = 35, TransitRibbonJitter = 28,
            TransitRibbonTwist = 55, TransitRibbonCount = 6,
            TransitRibbonFleckDensity = 60
        },
        "wild" => this with {
            TransitRibbonPreset = "wild", TransitRibbonThickness = 9,
            TransitRibbonThicknessVariance = 70, TransitRibbonCurve = 82,
            TransitRibbonJump = 60, TransitRibbonJitter = 48,
            TransitRibbonTwist = 72, TransitRibbonCount = 8,
            TransitRibbonFleckDensity = 80
        },
        _ => this
    };

    internal int PosePercent(string pose) => pose switch {
        "perch" => CapriPerchScale,
        "laydown" => CapriLaydownScale,
        "sleep" => CapriSleepScale,
        _ => 100
    };

    internal int PoseHeight(string pose, int globalHeight) =>
        Math.Max(1, (int)Math.Round(globalHeight * PosePercent(pose) / 100.0));

    internal Point SurfaceOffset(string pose, bool taskbar) =>
        (pose == "laydown", taskbar) switch {
            (true, true) => new(CapriLaydownTaskbarX, CapriLaydownTaskbarY),
            (true, false) => new(CapriLaydownWindowX, CapriLaydownWindowY),
            (false, true) => new(CapriPerchTaskbarX, CapriPerchTaskbarY),
            _ => new(CapriPerchWindowX, CapriPerchWindowY)
        };

    internal bool CalibrationDiffers(BehaviorPreferences previous) =>
        CapriPerchScale != previous.CapriPerchScale ||
        CapriLaydownScale != previous.CapriLaydownScale ||
        CapriSleepScale != previous.CapriSleepScale ||
        CapriPerchTaskbarX != previous.CapriPerchTaskbarX ||
        CapriPerchTaskbarY != previous.CapriPerchTaskbarY ||
        CapriLaydownTaskbarX != previous.CapriLaydownTaskbarX ||
        CapriLaydownTaskbarY != previous.CapriLaydownTaskbarY ||
        CapriPerchWindowX != previous.CapriPerchWindowX ||
        CapriPerchWindowY != previous.CapriPerchWindowY ||
        CapriPerchIconX != previous.CapriPerchIconX ||
        CapriPerchIconY != previous.CapriPerchIconY ||
        CapriPerchFolderX != previous.CapriPerchFolderX ||
        CapriPerchFolderY != previous.CapriPerchFolderY ||
        CapriPerchWindowEdgeMode != previous.CapriPerchWindowEdgeMode ||
        CapriLaydownWindowX != previous.CapriLaydownWindowX ||
        CapriLaydownWindowY != previous.CapriLaydownWindowY ||
        CapriPerchWindowInset != previous.CapriPerchWindowInset ||
        CapriLaydownWindowInset != previous.CapriLaydownWindowInset ||
        CapriPerchWindowFacing != previous.CapriPerchWindowFacing ||
        CapriLaydownWindowFacing != previous.CapriLaydownWindowFacing;
    internal int WindowInset(string pose) => pose == "laydown" ? CapriLaydownWindowInset : CapriPerchWindowInset;
    internal int WindowFacing(string pose) => pose == "laydown" ? CapriLaydownWindowFacing : CapriPerchWindowFacing;

    internal bool Valid =>
        CapriPerchIconX is >= -200 and <= 200 &&
        CapriPerchIconY is >= -200 and <= 200 &&
        CapriPerchFolderX is >= -200 and <= 200 &&
        CapriPerchFolderY is >= -200 and <= 200 &&
        CapriPerchWindowEdgeMode is >= 0 and <= 2 &&
        CapriPerchFacingMode is >= 0 and <= 2 &&
        CapriPerchTaskbarFacingMode is >= 0 and <= 2 &&
        CapriPerchDockFacingMode is >= 0 and <= 2 &&
        CapriFloatingReleaseChance is >= 0 and <= 100 &&
        CapriFloatingRepeatDrops is >= 0 and <= 10 &&
        CapriFloatingRepeatRadius is >= 20 and <= 250 &&
        CapriMicroGlitchSeconds is >= 6 and <= 120 &&
        CapriMicroGlitchChance is >= 0 and <= 100 &&
        CapriMicroGlitchPolicy.Valid(CapriIdleGlitchChance) &&
        CapriMicroGlitchPolicy.Valid(CapriFloatingGlitchChance) &&
        CapriMicroGlitchPolicy.Valid(CapriPerchGlitchChance) &&
        CapriMicroGlitchPolicy.Valid(CapriPerchBlinkGlitchChance) &&
        CapriMicroGlitchPolicy.Valid(CapriLaydownGlitchChance) &&
        CapriMicroGlitchPolicy.Valid(CapriLaydownBlinkGlitchChance) &&
        CapriPerchWindowInset is >= 0 and <= 400 &&
        CapriLaydownWindowInset is >= 0 and <= 400 &&
        CapriPerchWindowFacing is >= 0 and <= 5 &&
        CapriLaydownWindowFacing is >= 0 and <= 5 &&
        SceneWeightGlitch is >= 0 and <= 100 &&
        SceneWeightDance is >= 0 and <= 100 &&
        SceneWeightSleep is >= 0 and <= 100 &&
        SceneWeightPerch is >= 0 and <= 100 &&
        SceneWeightLaydown is >= 0 and <= 100 &&
        SceneWeightTeleport is >= 0 and <= 100 &&
        SceneWeightIdle is >= 0 and <= 100 &&
        SceneLandingFloating is >= 0 and <= 100 &&
        SceneLandingIdle is >= 0 and <= 100 &&
        SceneLandingPerch is >= 0 and <= 100 &&
        SceneLandingLaydown is >= 0 and <= 100 &&
        SceneLandingSleep is >= 0 and <= 100 &&
        SceneLandingDance is >= 0 and <= 100 &&
        SceneLandingGlitch is >= 0 and <= 100 &&
        SceneGlitchChance is >= 0 and <= 100 &&
        SceneMoveChance is >= 0 and <= 100 &&
        SceneTurnChance is >= 0 and <= 100 &&
        CapriDropRestDelay is >= 1 and <= 10 &&
        CapriDropRestMode is >= 0 and <= 2 &&
        CapriShadowStyle.Valid(CapriShadowColor,
            CapriShadowOpacity, CapriShadowLayers,
            CapriShadowOffsetX, CapriShadowOffsetY) &&
        CapriShadowStyle.ValidProfiles(CapriShadowProfiles) &&
        ExpressionMode is ("events" or "adaptive-preview") &&
        CapriPoseFamily.IsValid(CapriDesktopPose) &&
        CapriLipSync.IsValid(CapriMouthMode) &&
        CapriRecallLandingPolicy.ValidMode(CapriRecallLandingMode) &&
        DockTransitPolicy.ValidStyle(TransitCapriStyle) &&
        DockTransitPolicy.ValidStyle(TransitOtherStyle) &&
        DockTransitPolicy.ValidScope(TransitScope) &&
        DockTransitPolicy.ValidSpeed(TransitSpeed) &&
        DockTransitPolicy.ValidIntensity(TransitIntensity) &&
        DockTransitPolicy.ValidColor(TransitPrimaryColor) &&
        DockTransitPolicy.ValidColor(TransitSecondaryColor) &&
        DockTransitPolicy.ValidLinePattern(TransitLinePattern) &&
        TransitRibbonThickness is >= 2 and <= 16 &&
        TransitRibbonThicknessVariance is >= 0 and <= 100 &&
        TransitRibbonCurve is >= 0 and <= 100 &&
        TransitRibbonJump is >= 0 and <= 100 &&
        TransitRibbonJitter is >= 0 and <= 100 &&
        TransitRibbonTwist is >= 0 and <= 100 &&
        TransitRibbonCount is >= 4 and <= 12 &&
        TransitRibbonFleckDensity is >= 0 and <= 100 &&
        TransitRibbonPreset is "soft" or "balanced" or "wild" or "custom" &&
        TransitLineCount is >= 1 and <= 6 &&
        TransitLineWidth is >= 1 and <= 6 &&
        TransitJitter is >= 0 and <= 100 &&
        TransitGlitchStrength is >= 0 and <= 100 &&
        (TransitCustomDurationMs == 0 ||
         TransitCustomDurationMs is >= 100 and <= 1800) &&
        WalkSpeedPx is >= AvatarWalkController.MinSpeed and <= AvatarWalkController.MaxSpeed &&
        WalkDistancePx is >= AvatarWalkController.MinDistance and <= AvatarWalkController.MaxDistance &&
        WalkNativeFacing is "right" or "left" &&
        SceneIntervalSeconds is >= 30 and <= 360 &&
        SceneIdleGlitchSeconds is >= 5 and <= 180 &&
        SceneMoveIntervalSeconds is >= 15 and <= 360 &&
        SceneMoveMinIntervalSeconds is >= 15 and <= 360 &&
        SceneMoveMinIntervalSeconds <= SceneMoveIntervalSeconds &&
        SceneSleepSeconds is >= 5 and <= 600 &&
        ScenePerchSeconds is >= 5 and <= 600 &&
        SceneLaydownSeconds is >= 5 and <= 600 &&
        SceneTurnIntervalSeconds is >= 10 and <= 360 &&
        CapriPerchScale is >= 50 and <= 150 &&
        CapriLaydownScale is >= 50 and <= 150 &&
        CapriSleepScale is >= 50 and <= 150 &&
        CapriPerchTaskbarX is >= -200 and <= 200 &&
        CapriPerchTaskbarY is >= -200 and <= 200 &&
        CapriLaydownTaskbarX is >= -200 and <= 200 &&
        CapriLaydownTaskbarY is >= -200 and <= 200 &&
        CapriPerchWindowX is >= -200 and <= 200 &&
        CapriPerchWindowY is >= -200 and <= 200 &&
        CapriLaydownWindowX is >= -200 and <= 200 &&
        CapriLaydownWindowY is >= -200 and <= 200 &&
        SceneMoveMinDistance is >= AvatarWalkController.MinDistance and <= AvatarWalkController.MaxDistance &&
        SceneMoveMaxDistance is >= AvatarWalkController.MinDistance and <= AvatarWalkController.MaxDistance &&
        SceneMoveMinDistance <= SceneMoveMaxDistance &&
        SceneMoveMinSpeed is >= AvatarWalkController.MinSpeed and <= AvatarWalkController.MaxSpeed &&
        SceneMoveMaxSpeed is >= AvatarWalkController.MinSpeed and <= AvatarWalkController.MaxSpeed &&
        SceneMoveMinSpeed <= SceneMoveMaxSpeed;

    internal static string PathFor(string root) =>
        Path.Combine(root, "workspace", "avatar", "behavior-preferences.json");

    internal static BehaviorPreferences Load(string? root)
    {
        if (string.IsNullOrWhiteSpace(root)) return Default;
        try
        {
            var path = PathFor(root);
            if (!File.Exists(path) || new FileInfo(path).Length > 8192 ||
                (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                return Default;
            var json = File.ReadAllText(path);
            using var doc = JsonDocument.Parse(json,
                new JsonDocumentOptions { MaxDepth = 4 });
            if (doc.RootElement.ValueKind != JsonValueKind.Object) return Default;
            var allowed = new HashSet<string>(StringComparer.Ordinal)
            {
                "EnableReactions", "EnableClickReactions", "EnableBlink",
                "ExpressionMode", "OnSummoned", "OnChatOpened",
                "OnModelSwitched", "OnRecording", "OnProcessing",
                "OnConfirming", "OnSpeaking", "CapriDesktopPose",
                "CapriMouthMode", "AnimateDockExit",
                "TransitCapriStyle", "TransitOtherStyle", "TransitScope",
                "TransitSpeed", "TransitIntensity",
                "TransitPrimaryColor", "TransitSecondaryColor",
                "TransitLinePattern", "TransitLineCount", "TransitLineWidth",
                "TransitJitter", "TransitGlitchStrength",
                "TransitShowBurst", "TransitCustomDurationMs",
                "TransitRibbonThickness", "TransitRibbonThicknessVariance",
                "TransitRibbonCurve", "TransitRibbonJump", "TransitRibbonJitter",
                "TransitRibbonTwist", "TransitRibbonCount",
                "TransitRibbonFleckDensity", "TransitRibbonPreset",
                "CapriRecallLandingMode",
                "WalkEnabled", "WalkSpeedPx", "WalkDistancePx",
                "WalkNativeFacing",
                "SceneRandomEvents", "SceneRandomTeleport",
                "SceneWindowPerch", "SceneIntervalSeconds",
                "SceneTeleportToWindows", "SceneTeleportToTaskbar",
                "SceneTeleportAllMonitors", "SceneLandingFloating",
                "SceneIdleGlitchEnabled", "SceneIdleGlitchSeconds",
                "SceneRandomMovement", "SceneMoveIntervalSeconds",
                "SceneMoveMinDistance", "SceneMoveMaxDistance",
                "SceneMoveMinSpeed", "SceneMoveMaxSpeed",
                "SceneMoveMinIntervalSeconds", "SceneSleepSeconds",
                "ScenePerchSeconds", "SceneLaydownSeconds",
                "SceneRandomTurn", "SceneTurnIntervalSeconds",
                "CapriPerchScale",
                "CapriLaydownScale",
                "CapriSleepScale",
                "CapriPerchTaskbarX",
                "CapriPerchTaskbarY",
                "CapriLaydownTaskbarX",
                "CapriLaydownTaskbarY",
                "CapriPerchWindowX",
                "CapriPerchWindowY",
                "CapriLaydownWindowX",
                "CapriLaydownWindowY",
                "CapriPerchWindowInset",
                "CapriLaydownWindowInset",
                "CapriPerchWindowFacing",
                "CapriLaydownWindowFacing",
                "SceneWeightGlitch",
                "SceneWeightDance",
                "SceneWeightSleep",
                "SceneWeightPerch",
                "SceneWeightLaydown",
                "SceneWeightTeleport",
                "SceneWeightIdle",
                "SceneLandingIdle",
                "SceneLandingPerch",
                "SceneLandingLaydown",
                "SceneLandingSleep",
                "SceneLandingDance",
                "SceneLandingGlitch",
                "SceneGlitchChance",
                "SceneMoveChance",
                "SceneTurnChance", "CapriDropRestEnabled",
                "CapriDropRestDelay", "CapriDropRestMode",
                "CapriShadowColor", "CapriShadowOpacity", "CapriShadowLayers",
                "CapriShadowOffsetX", "CapriShadowOffsetY",
                "CapriShadowProfiles",
                "CapriFloatingReleaseChance", "CapriFloatingRepeatDrops",
                "CapriFloatingRepeatRadius", "CapriPerchIconX", "CapriPerchIconY",
                "CapriPerchFolderX", "CapriPerchFolderY",
                "CapriPerchWindowEdgeMode", "CapriPerchFacingMode",
                "CapriPerchTaskbarFacingMode", "CapriPerchDockFacingMode",
                "CapriMicroGlitchEnabled", "CapriMicroGlitchSeconds",
                "CapriMicroGlitchChance",
                "CapriIdleGlitchChance", "CapriFloatingGlitchChance",
                "CapriPerchGlitchChance", "CapriPerchBlinkGlitchChance",
                "CapriLaydownGlitchChance", "CapriLaydownBlinkGlitchChance"
            };
            foreach (var property in doc.RootElement.EnumerateObject())
            {
                if (!allowed.Remove(property.Name)) return Default;
                if (property.Name == "ExpressionMode" ||
                    property.Name == "CapriDesktopPose" ||
                    property.Name == "CapriMouthMode" ||
                    property.Name == "CapriShadowColor" ||
                    property.Name is ("TransitCapriStyle" or
                        "TransitOtherStyle" or "TransitScope" or
                        "TransitSpeed" or "TransitIntensity" or
                        "TransitPrimaryColor" or "TransitSecondaryColor" or
                        "TransitLinePattern" or "TransitRibbonPreset" or
                        "CapriRecallLandingMode" or
                        "WalkNativeFacing"))
                {
                    if (property.Value.ValueKind != JsonValueKind.String)
                        return Default;
                    string? selected = property.Value.GetString();
                    bool validValue = property.Name switch {
                        "ExpressionMode" => selected is "events" or "adaptive-preview",
                        "CapriDesktopPose" => CapriPoseFamily.IsValid(selected),
                        "CapriMouthMode" => CapriLipSync.IsValid(selected),
                        "CapriShadowColor" => CapriShadowStyle.ValidColor(selected),
                        "TransitCapriStyle" or "TransitOtherStyle" =>
                            DockTransitPolicy.ValidStyle(selected) ||
                            selected == "capri-rift", // legacy migration only
                        "TransitScope" => DockTransitPolicy.ValidScope(selected),
                        "TransitSpeed" => DockTransitPolicy.ValidSpeed(selected),
                        "TransitIntensity" => DockTransitPolicy.ValidIntensity(selected),
                        "TransitPrimaryColor" or "TransitSecondaryColor" =>
                            DockTransitPolicy.ValidColor(selected),
                        "TransitLinePattern" => DockTransitPolicy.ValidLinePattern(selected),
                        "TransitRibbonPreset" => selected is "soft" or "balanced" or "wild" or "custom",
                        "CapriRecallLandingMode" => CapriRecallLandingPolicy.ValidMode(selected),
                        "WalkNativeFacing" => selected is "right" or "left",
                        _ => false
                    };
                    if (!validValue) return Default;
                }
                else if (property.Name == "CapriShadowProfiles")
                {
                    // New V6 array. Nested values are deserialized into
                    // strictly validated per-layer records below.
                    if (property.Value.ValueKind != JsonValueKind.Null &&
                        property.Value.ValueKind != JsonValueKind.Array)
                        return Default;
                }
                else if (property.Name is ("TransitLineCount" or
                         "TransitLineWidth" or "TransitJitter" or
                         "TransitGlitchStrength" or "TransitCustomDurationMs" or
                         "TransitRibbonThickness" or "TransitRibbonThicknessVariance" or
                         "TransitRibbonCurve" or "TransitRibbonJump" or
                         "TransitRibbonJitter" or "TransitRibbonTwist" or
                         "TransitRibbonCount" or "TransitRibbonFleckDensity" or
                         "WalkSpeedPx" or "WalkDistancePx" or
                         "SceneIntervalSeconds" or "SceneIdleGlitchSeconds" or
                         "SceneMoveIntervalSeconds" or "SceneMoveMinDistance" or
                         "SceneMoveMaxDistance" or "SceneMoveMinSpeed" or
                         "SceneMoveMaxSpeed" or "SceneMoveMinIntervalSeconds" or
                         "SceneSleepSeconds" or "ScenePerchSeconds" or
                         "SceneLaydownSeconds" or "SceneTurnIntervalSeconds" or
                         "CapriPerchScale" or
                         "CapriLaydownScale" or
                         "CapriSleepScale" or
                         "CapriPerchTaskbarX" or
                         "CapriPerchTaskbarY" or
                         "CapriLaydownTaskbarX" or
                         "CapriLaydownTaskbarY" or
                         "CapriPerchWindowX" or
                         "CapriPerchWindowY" or
                         "CapriLaydownWindowX" or
                         "CapriLaydownWindowY" or
                         "CapriPerchWindowInset" or
                         "CapriLaydownWindowInset" or
                         "CapriPerchWindowFacing" or
                         "CapriLaydownWindowFacing" or
                         "SceneWeightGlitch" or
                         "SceneWeightDance" or
                         "SceneWeightSleep" or
                         "SceneWeightPerch" or
                         "SceneWeightLaydown" or
                         "SceneWeightTeleport" or
                         "SceneWeightIdle" or
                         "SceneLandingFloating" or "SceneLandingIdle" or
                         "SceneLandingPerch" or
                         "SceneLandingLaydown" or
                         "SceneLandingSleep" or
                         "SceneLandingDance" or
                         "SceneLandingGlitch" or
                         "SceneGlitchChance" or
                         "SceneMoveChance" or
                         "SceneTurnChance" or "CapriDropRestDelay" or "CapriDropRestMode" or
                         "CapriShadowOpacity" or "CapriShadowLayers" or
                         "CapriShadowOffsetX" or "CapriShadowOffsetY" or
                         "CapriFloatingReleaseChance" or
                         "CapriFloatingRepeatDrops" or
                         "CapriFloatingRepeatRadius" or
                         "CapriPerchIconX" or "CapriPerchIconY" or
                         "CapriPerchFolderX" or "CapriPerchFolderY" or
                         "CapriPerchWindowEdgeMode" or "CapriPerchFacingMode" or
                         "CapriPerchTaskbarFacingMode" or "CapriPerchDockFacingMode" or
                         "CapriMicroGlitchSeconds" or "CapriMicroGlitchChance" or
                         "CapriIdleGlitchChance" or "CapriFloatingGlitchChance" or
                         "CapriPerchGlitchChance" or "CapriPerchBlinkGlitchChance" or
                         "CapriLaydownGlitchChance" or "CapriLaydownBlinkGlitchChance"))
                {
                    if (property.Value.ValueKind != JsonValueKind.Number ||
                        !property.Value.TryGetInt32(out _)) return Default;
                }
                else if (property.Value.ValueKind is not
                         (JsonValueKind.True or JsonValueKind.False))
                    return Default;
            }
            var parsed = JsonSerializer.Deserialize<BehaviorPreferences>(json);
            if (parsed == null) return Default;
            if (!doc.RootElement.TryGetProperty("SceneTeleportToWindows", out _))
                parsed = parsed with { SceneTeleportToWindows = Default.SceneTeleportToWindows };
            if (!doc.RootElement.TryGetProperty("SceneTeleportToTaskbar", out _))
                parsed = parsed with { SceneTeleportToTaskbar = Default.SceneTeleportToTaskbar };
            if (!doc.RootElement.TryGetProperty("SceneTeleportAllMonitors", out _))
                parsed = parsed with { SceneTeleportAllMonitors = Default.SceneTeleportAllMonitors };
            if (!doc.RootElement.TryGetProperty("SceneLandingFloating", out _))
                parsed = parsed with { SceneLandingFloating = Default.SceneLandingFloating };
            if (!doc.RootElement.TryGetProperty("CapriRecallLandingMode", out _))
                parsed = parsed with { CapriRecallLandingMode = Default.CapriRecallLandingMode };
            // Migrate V7.9.2 settings without resetting other user preferences.
            if (!doc.RootElement.TryGetProperty("TransitRibbonThickness", out _))
                parsed = parsed with { TransitRibbonThickness = Default.TransitRibbonThickness };
            if (!doc.RootElement.TryGetProperty("TransitRibbonThicknessVariance", out _))
                parsed = parsed with { TransitRibbonThicknessVariance = Default.TransitRibbonThicknessVariance };
            if (!doc.RootElement.TryGetProperty("TransitRibbonCurve", out _))
                parsed = parsed with { TransitRibbonCurve = Default.TransitRibbonCurve };
            if (!doc.RootElement.TryGetProperty("TransitRibbonJump", out _))
                parsed = parsed with { TransitRibbonJump = Default.TransitRibbonJump };
            if (!doc.RootElement.TryGetProperty("TransitRibbonJitter", out _))
                parsed = parsed with { TransitRibbonJitter = Default.TransitRibbonJitter };
            if (!doc.RootElement.TryGetProperty("TransitRibbonTwist", out _))
                parsed = parsed with { TransitRibbonTwist = Default.TransitRibbonTwist };
            if (!doc.RootElement.TryGetProperty("TransitRibbonCount", out _))
                parsed = parsed with { TransitRibbonCount = Default.TransitRibbonCount };
            if (!doc.RootElement.TryGetProperty("TransitRibbonFleckDensity", out _))
                parsed = parsed with { TransitRibbonFleckDensity = Default.TransitRibbonFleckDensity };
            if (!doc.RootElement.TryGetProperty("TransitRibbonPreset", out _))
                parsed = parsed with { TransitRibbonPreset = Default.TransitRibbonPreset };
            // Migrate the removed Rift choice without discarding other saved
            // avatar and motion preferences. It is no longer a valid style.
            if (parsed.TransitCapriStyle == "capri-rift")
                parsed = parsed with { TransitCapriStyle = "capri-ribbons" };
            if (parsed.TransitOtherStyle == "capri-rift")
                parsed = parsed with { TransitOtherStyle = "capri-ribbons" };
            // .NET may supply zero for constructor arguments missing in old
            // saved JSON. Upgrade only absent fields, preserving explicit 0.
            if (!doc.RootElement.TryGetProperty("CapriShadowOffsetX", out _))
                parsed = parsed with {
                    CapriShadowOffsetX = CapriShadowStyle.DefaultOffsetX
                };
            if (!doc.RootElement.TryGetProperty("CapriShadowOffsetY", out _))
                parsed = parsed with {
                    CapriShadowOffsetY = CapriShadowStyle.DefaultOffsetY
                };
            // V7 adds a micro-glitch scheduler independent of legacy
            // SceneRandomEvents. Missing fields on a V6 JSON file must not
            // invalidate other saved avatar/voice appearance preferences.
            if (!doc.RootElement.TryGetProperty("CapriMicroGlitchEnabled", out _))
                parsed = parsed with {
                    CapriMicroGlitchEnabled = Default.CapriMicroGlitchEnabled
                };
            if (!doc.RootElement.TryGetProperty("CapriMicroGlitchSeconds", out _))
                parsed = parsed with {
                    CapriMicroGlitchSeconds = Default.CapriMicroGlitchSeconds
                };
            if (!doc.RootElement.TryGetProperty("CapriMicroGlitchChance", out _))
                parsed = parsed with {
                    CapriMicroGlitchChance = Default.CapriMicroGlitchChance
                };
            // Missing v7.1 per-effect sliders must not reset existing V7
            // shadow, perch anchors or voice appearance preferences.
            if (!doc.RootElement.TryGetProperty("CapriIdleGlitchChance", out _))
                parsed = parsed with { CapriIdleGlitchChance = Default.CapriIdleGlitchChance };
            if (!doc.RootElement.TryGetProperty("CapriFloatingGlitchChance", out _))
                parsed = parsed with { CapriFloatingGlitchChance = Default.CapriFloatingGlitchChance };
            if (!doc.RootElement.TryGetProperty("CapriPerchGlitchChance", out _))
                parsed = parsed with { CapriPerchGlitchChance = Default.CapriPerchGlitchChance };
            if (!doc.RootElement.TryGetProperty("CapriPerchBlinkGlitchChance", out _))
                parsed = parsed with { CapriPerchBlinkGlitchChance = Default.CapriPerchBlinkGlitchChance };
            if (!doc.RootElement.TryGetProperty("CapriLaydownGlitchChance", out _))
                parsed = parsed with { CapriLaydownGlitchChance = Default.CapriLaydownGlitchChance };
            if (!doc.RootElement.TryGetProperty("CapriLaydownBlinkGlitchChance", out _))
                parsed = parsed with { CapriLaydownBlinkGlitchChance = Default.CapriLaydownBlinkGlitchChance };
            return parsed.Valid ? parsed : Default;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
                                   or JsonException or InvalidDataException)
        {
            return Default;
        }
    }

    internal static bool Save(string? root, BehaviorPreferences value)
    {
        if (string.IsNullOrWhiteSpace(root) || !value.Valid) return false;
        string? temporary = null;
        try
        {
            var path = PathFor(root);
            var workspace = Path.Combine(root, "workspace");
            var folder = Path.GetDirectoryName(path)!;
            foreach (var candidate in new[] { workspace, folder, path })
                if ((File.Exists(candidate) || Directory.Exists(candidate)) &&
                    (File.GetAttributes(candidate) & FileAttributes.ReparsePoint) != 0)
                    return false;
            Directory.CreateDirectory(folder);
            temporary = Path.Combine(folder, ".behavior-" +
                Guid.NewGuid().ToString("N") + ".tmp");
            File.WriteAllText(temporary, JsonSerializer.Serialize(value));
            File.Move(temporary, path, overwrite: true);
            return true;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            return false;
        }
        finally
        {
            if (temporary != null)
            {
                try { File.Delete(temporary); }
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
            }
        }
    }
}
