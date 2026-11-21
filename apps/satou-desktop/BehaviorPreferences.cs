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
    int CapriLaydownWindowY = 0)
{
    internal static BehaviorPreferences Default => new();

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
        CapriLaydownWindowX != previous.CapriLaydownWindowX ||
        CapriLaydownWindowY != previous.CapriLaydownWindowY;
    internal bool Valid =>
        ExpressionMode is ("events" or "adaptive-preview") &&
        CapriPoseFamily.IsValid(CapriDesktopPose) &&
        CapriLipSync.IsValid(CapriMouthMode) &&
        DockTransitPolicy.ValidStyle(TransitCapriStyle) &&
        DockTransitPolicy.ValidStyle(TransitOtherStyle) &&
        DockTransitPolicy.ValidScope(TransitScope) &&
        DockTransitPolicy.ValidSpeed(TransitSpeed) &&
        DockTransitPolicy.ValidIntensity(TransitIntensity) &&
        DockTransitPolicy.ValidColor(TransitPrimaryColor) &&
        DockTransitPolicy.ValidColor(TransitSecondaryColor) &&
        DockTransitPolicy.ValidLinePattern(TransitLinePattern) &&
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
            if (!File.Exists(path) || new FileInfo(path).Length > 4096 ||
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
                "WalkEnabled", "WalkSpeedPx", "WalkDistancePx",
                "WalkNativeFacing",
                "SceneRandomEvents", "SceneRandomTeleport",
                "SceneWindowPerch", "SceneIntervalSeconds",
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
                "CapriLaydownWindowY"
            };
            foreach (var property in doc.RootElement.EnumerateObject())
            {
                if (!allowed.Remove(property.Name)) return Default;
                if (property.Name == "ExpressionMode" ||
                    property.Name == "CapriDesktopPose" ||
                    property.Name == "CapriMouthMode" ||
                    property.Name is ("TransitCapriStyle" or
                        "TransitOtherStyle" or "TransitScope" or
                        "TransitSpeed" or "TransitIntensity" or
                        "TransitPrimaryColor" or "TransitSecondaryColor" or
                        "TransitLinePattern" or "WalkNativeFacing"))
                {
                    if (property.Value.ValueKind != JsonValueKind.String)
                        return Default;
                    string? selected = property.Value.GetString();
                    bool validValue = property.Name switch {
                        "ExpressionMode" => selected is "events" or "adaptive-preview",
                        "CapriDesktopPose" => CapriPoseFamily.IsValid(selected),
                        "CapriMouthMode" => CapriLipSync.IsValid(selected),
                        "TransitCapriStyle" or "TransitOtherStyle" =>
                            DockTransitPolicy.ValidStyle(selected),
                        "TransitScope" => DockTransitPolicy.ValidScope(selected),
                        "TransitSpeed" => DockTransitPolicy.ValidSpeed(selected),
                        "TransitIntensity" => DockTransitPolicy.ValidIntensity(selected),
                        "TransitPrimaryColor" or "TransitSecondaryColor" =>
                            DockTransitPolicy.ValidColor(selected),
                        "TransitLinePattern" => DockTransitPolicy.ValidLinePattern(selected),
                        "WalkNativeFacing" => selected is "right" or "left",
                        _ => false
                    };
                    if (!validValue) return Default;
                }
                else if (property.Name is ("TransitLineCount" or
                         "TransitLineWidth" or "TransitJitter" or
                         "TransitGlitchStrength" or "TransitCustomDurationMs" or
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
                         "CapriLaydownWindowY"))
                {
                    if (property.Value.ValueKind != JsonValueKind.Number ||
                        !property.Value.TryGetInt32(out _)) return Default;
                }
                else if (property.Value.ValueKind is not
                         (JsonValueKind.True or JsonValueKind.False))
                    return Default;
            }
            var parsed = JsonSerializer.Deserialize<BehaviorPreferences>(json);
            return parsed is { Valid: true } ? parsed : Default;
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
