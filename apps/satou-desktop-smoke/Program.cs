using System;
using System.Drawing;
using System.IO;
using Satou.Desktop;

// Dependency-free local S11-C1 preference regression checks.
// This does not start a GUI, any microphone, Ollama, or desktop tool.
var checks = 0;
void Verify(bool valid, string label)
{
    if (!valid) throw new InvalidOperationException("FAIL: " + label);
    checks++;
    Console.WriteLine("OK: " + label);
}

var root = Path.Combine(Path.GetTempPath(), "satou-desktop-prefs-smoke-" +
                         Guid.NewGuid().ToString("N"));
Directory.CreateDirectory(root);
try
{
    Verify(!AvatarPreferences.TryLoad(root, out var absent) &&
           absent == AvatarPreferences.Default,
           "missing file returns harmless defaults");

    var chosen = AvatarPreferences.Default with {
        Mode = "full", ChibiHeightPx = 135, FullHeightPx = 725,
        Anchor = "left", X = -1180, Y = 55, AlwaysOnTop = false,
    };
    Verify(AvatarPreferences.TrySave(root, chosen), "save local visual settings");
    Verify(AvatarPreferences.TryLoad(root, out var loaded) &&
           loaded == chosen, "restart restores both mode sizes, placement, topmost");

    var current = File.ReadAllText(AvatarPreferences.FilePath(root));
    Verify(!current.Contains("tool.execute", StringComparison.Ordinal) &&
           !current.Contains("transcript", StringComparison.Ordinal) &&
           !current.Contains("microphone", StringComparison.Ordinal),
           "preference JSON does not contain tool/audio/conversation data");

    Verify(!AvatarPreferences.TrySave(root, chosen with { Mode = "other" }) &&
           AvatarPreferences.TryLoad(root, out var preserved) &&
           preserved == chosen, "invalid setting rejected; prior file unchanged");

    File.WriteAllText(AvatarPreferences.FilePath(root), "{not JSON");
    Verify(!AvatarPreferences.TryLoad(root, out var corrupt) &&
           corrupt == AvatarPreferences.Default,
           "invalid JSON safely returns defaults");

    var duplicate = current.Replace(
        "\"mode\":\"full\"",
        "\"mode\":\"full\",\"mode\":\"chibi\"",
        StringComparison.Ordinal);
    File.WriteAllText(AvatarPreferences.FilePath(root), duplicate);
    Verify(!AvatarPreferences.TryLoad(root, out _),
           "duplicate settings properties rejected");

    File.WriteAllText(AvatarPreferences.FilePath(root),
                      new string(' ', 5000));
    Verify(!AvatarPreferences.TryLoad(root, out _),
           "oversized preferences rejected");

    var screens = new[] {
        new Rectangle(0, 0, 1920, 1080),
        new Rectangle(-1600, 0, 1600, 900),
    };
    var secondary = AvatarPreferences.ClampToScreens(
        new Point(-1450, 100), new Size(160, 200), screens);
    Verify(secondary == new Point(-1450, 100),
           "negative-coordinate secondary monitor retained");

    var gone = AvatarPreferences.ClampToScreens(
        new Point(-9000, 6500), new Size(160, 200), screens);
    Verify(gone.X >= 0 && gone.Y >= 0 &&
           gone.X + 160 <= 1920 && gone.Y + 200 <= 1080,
           "disconnected monitor recovers to primary screen");

    var edge = AvatarPreferences.ClampToScreens(
        new Point(1890, 1060), new Size(210, 280), screens);
    Verify(edge.X == 1710 && edge.Y == 800,
           "window clamped to working area after DPI/size changes");

    // S11-C2: .env editing is strictly allowlisted and must never leak keys.
    var secretEnv = "GEMINI_API_KEY=private_dummy_secret\nSATOU_MODEL_CHAT=qwen3.5:2b\n";
    File.WriteAllText(Path.Combine(root, ".env"), secretEnv);
    var inputs = SafeEnvSettings.Read(root);
    Verify(inputs["SATOU_MODEL_CHAT"] == "qwen3.5:2b",
           "settings UI reads only allowlisted model values");

    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["GEMINI_API_KEY"] = "any",
    }, out _), "secret/key editing denied");

    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_MODEL_CHAT"] = "../bad model;rm",
    }, out _), "unsafe model string rejected");

    Verify(SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_MODEL_CHAT"] = "qwen3.5:4b",
        ["SATOU_LLM_STREAMING"] = "true",
    }, out _), "allowlisted settings can be saved");
    var afterEnv = File.ReadAllText(Path.Combine(root, ".env"));
    Verify(afterEnv.Contains("GEMINI_API_KEY=private_dummy_secret") &&
           afterEnv.Contains("SATOU_MODEL_CHAT=qwen3.5:4b"),
           "unrelated secret line is preserved, not edited or displayed");

    Verify(SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_MODEL_EMBED"] = "embeddinggemma",
        ["SATOU_STT_BEAM"] = "4",
        ["SATOU_SUPERTONIC_SPEED"] = "1.15",
        ["SATOU_SUPERTONIC_STEPS"] = "8",
        ["SATOU_OLLAMA_KEEP_ALIVE"] = "30m",
    }, out _), "expanded non-secret model, STT/TTS and runtime settings accepted");

    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_SUPERTONIC_SPEED"] = "NaN",
    }, out _), "unsafe floating point speed rejected");

    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_VOICE_TOOL_EXECUTE"] = "true",
    }, out _), "sensitive voice tool permission cannot be enabled from GUI");

    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_OLLAMA_KEEP_ALIVE"] = "1h;del",
    }, out _), "unsafe keep-alive value rejected");

    Verify(SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_SUPERTONIC_VOICE"] = "F5",
        ["SATOU_SUPERTONIC_LANGUAGE"] = "auto",
        ["SATOU_PIPER_SPEED"] = "1.1",
    }, out _), "custom supported local voice selection accepted");

    Verify(!SafeEnvSettings.TrySave(root, new Dictionary<string, string> {
        ["SATOU_SUPERTONIC_VOICE"] = "F6",
    }, out _), "unsupported Supertonic voice rejected");

    Verify(ChatPreferences.Load(root) == ChatPreferences.Default, "default chat preferences");
    var chat = ChatPreferences.Default with { RevealMode = "sync", SizeMode = "adaptive",
        Width = 620, Height = 380, RevealSpeed = 25, AutoOpenVoice = false };
    chat = chat with { AdaptiveMinHeight = 310 };
    ChatPreferences.Save(root, chat);
    Verify(ChatPreferences.Load(root) == chat, "chat settings and adaptive minimum persist across restart");
    ChatPreferences.Save(root, chat with { AdaptiveMinHeight = 50 });
    Verify(ChatPreferences.Load(root) == chat, "invalid adaptive minimum rejected");
    ChatPreferences.Save(root, chat with { Width = -20 });
    Verify(ChatPreferences.Load(root) == chat, "invalid chat settings preserve previous values");
    var chatFile = Path.Combine(root, "workspace", "avatar", "chat-preferences.json");
    var chatJson = File.ReadAllText(chatFile);
    Verify(!chatJson.Contains("transcript", StringComparison.OrdinalIgnoreCase) &&
           !chatJson.Contains("permission", StringComparison.OrdinalIgnoreCase),
           "chat preferences contain visual settings only");
    File.WriteAllText(chatFile, "{bad");
    Verify(ChatPreferences.Load(root) == ChatPreferences.Default, "invalid chat file recovers to defaults");

    var behavior = ChatPreferences.Default with { VoiceOpenMode = "answer", ReopenMode = "blank" };
    ChatPreferences.Save(root, behavior);
    Verify(ChatPreferences.Load(root) == behavior, "voice open and reopen preferences persist");
    ChatPreferences.Save(root, behavior with { VoiceOpenMode = "invalid" });
    Verify(ChatPreferences.Load(root) == behavior, "invalid voice open mode rejected");
    ChatPreferences.Save(root, behavior with { ReopenMode = "invalid" });
    Verify(ChatPreferences.Load(root) == behavior, "invalid reopen mode rejected");
    // Old preferences lack both fields; the previous checkbox remains effective.
    File.WriteAllText(chatFile, "{\"RevealMode\":\"sync\",\"SizeMode\":\"adaptive\",\"Width\":450,\"Height\":420,\"RevealSpeed\":18,\"AutoOpenVoice\":false,\"AdaptiveMinHeight\":210}");
    var legacy = ChatPreferences.Load(root);
    Verify(legacy.EffectiveVoiceOpenMode == "manual" && legacy.ReopenMode == "keep" &&
           legacy.RevealMode == "sync", "old chat preferences migrate without losing settings");
    File.WriteAllText(chatFile, File.ReadAllText(chatFile).Replace("\"AutoOpenVoice\":false", "\"AutoOpenVoice\":true"));
    Verify(ChatPreferences.Load(root).EffectiveVoiceOpenMode == "recording", "legacy enabled voice auto-open retained");
    ChatPreferences.Save(root, behavior with { VoiceOpenMode = "recording", ReopenMode = "clear" });
    Verify(ChatPreferences.Load(root).ReopenMode == "clear", "clear-display mode persists");

    Verify(AnimationPolicy.Interval("balanced", "speaking", 12, true) == 83, "balanced uses sprite cadence");
    Verify(AnimationPolicy.Interval("balanced", "idle", 30, true) >= 165, "balanced idle capped");
    Verify(AnimationPolicy.Interval("eco", "idle", 30, true) == 1000, "eco idle one update per second");
    Verify(AnimationPolicy.Interval("eco", "speaking", 30, true) == 166, "eco speech redraw capped");
    Verify(AnimationPolicy.Interval("eco", "speaking", 2, true) == 500, "eco respects slower sprites");
    Verify(AnimationPolicy.Interval("static", "speaking", 30, true) == 0, "static stops animation timer");
    Verify(AnimationPolicy.Interval("balanced", "speaking", 30, false) == 0, "hidden avatar stops animation");
    Verify(AnimationPolicy.Interval("invalid", "idle", 0, true) == 1000, "invalid mode and fps safe fallback");
    var animated = AvatarPreferences.Default with { MotionMode = "eco" };
    Verify(AvatarPreferences.TrySave(root, animated) &&
        AvatarPreferences.TryLoad(root, out var loadedMotion) && loadedMotion == animated,
        "animation mode persists");
    Verify(!AvatarPreferences.TrySave(root, animated with { MotionMode = "bad" }), "invalid motion preference rejected");
    var legacyVisual = File.ReadAllText(AvatarPreferences.FilePath(root)).Replace(",\"motion_mode\":\"eco\"", "");
    Verify(AvatarPreferences.Parse(legacyVisual).MotionMode == "balanced", "legacy visual preferences retained");
    var duplicateMotion = legacyVisual[..^1] + ",\"motion_mode\":\"eco\",\"motion_mode\":\"static\"}";
    bool rejectedMotion = false;
    try { AvatarPreferences.Parse(duplicateMotion); } catch (InvalidDataException) { rejectedMotion = true; }
    Verify(rejectedMotion, "duplicate motion preference rejected");

    var packed = AvatarPreferences.Default with { PackId = "capri-desktop" };
    Verify(AvatarPreferences.TrySave(root, packed) &&
        AvatarPreferences.TryLoad(root, out var loadedPack) && loadedPack == packed,
        "character selection persists");
    Verify(!AvatarPreferences.TrySave(root, packed with { PackId = "../outside" }), "unsafe character ID rejected");
    Verify(!AvatarPreferences.TrySave(root, packed with { PackId = "CON/other" }), "invalid character ID rejected");
    var beforePacks = File.ReadAllText(AvatarPreferences.FilePath(root)).Replace(",\"pack_id\":\"capri-desktop\"", "");
    Verify(AvatarPreferences.Parse(beforePacks).PackId == "default", "legacy avatar preferences choose original model");
    bool duplicatePack = false;
    try { AvatarPreferences.Parse(beforePacks[..^1] + ",\"pack_id\":\"default\",\"pack_id\":\"capri-desktop\"}"); }
    catch (InvalidDataException) { duplicatePack = true; }
    Verify(duplicatePack, "duplicate character selection rejected");

    Verify(DockPreferences.Load(root) == DockPreferences.Default, "dock defaults");
    var dock = DockPreferences.Default with { Theme = "violet", ShowName = false, TopMost = false, StartVisible = false, X = -480, Y = 60, Collapsed = true };
    Verify(DockPreferences.Save(root, dock) && DockPreferences.Load(root) == dock, "dock settings and negative coordinates persist");
    Verify(!DockPreferences.Save(root, dock with { Theme = "invalid" }), "invalid dock theme rejected");
    Verify(!DockPreferences.Save(root, dock with { SummonMode = "invalid" }), "invalid summon mode rejected");
    Verify(!DockPreferences.Save(root, dock with { Y = null }), "partial dock position rejected");
    Verify(DockPreferences.Load(root) == dock, "invalid dock updates preserve saved settings");
    Verify(DockPreferences.Home(new Rectangle(1500, 1010, 250, 42), new Size(150, 300), new Rectangle(0, 0, 1920, 1080)) == new Point(1550, 704), "avatar returns above dock");
    Verify(DockPreferences.Home(new Rectangle(-1920, 0, 80, 42), new Size(300, 400), new Rectangle(-1920, 0, 1920, 1080)) == new Point(-1920, 0), "recall clamped on secondary monitor");
    File.WriteAllText(DockPreferences.PathFor(root), "{bad");
    Verify(DockPreferences.Load(root) == DockPreferences.Default, "corrupt dock preferences recover");

    var cyber = DockPreferences.Default with { Theme = "capricorn", Orientation = "vertical",
        ScalePercent = 140, ShowStatus = false, OpacityPercent = 85, Glow = "high", LockPosition = true };
    Verify(DockPreferences.Save(root, cyber) && DockPreferences.Load(root) == cyber, "cyber dock settings persist");
    Verify(!DockPreferences.Save(root, cyber with { ScalePercent = 69 }), "too-small dock rejected");
    Verify(!DockPreferences.Save(root, cyber with { ScalePercent = 181 }), "oversized dock rejected");
    Verify(!DockPreferences.Save(root, cyber with { Orientation = "diagonal" }), "invalid dock orientation rejected");
    Verify(!DockPreferences.Save(root, cyber with { OpacityPercent = 0 }), "invisible dock rejected");
    Verify(!DockPreferences.Save(root, cyber with { Glow = "invalid" }), "invalid highlight rejected");
    Verify(DockPreferences.Load(root) == cyber, "invalid cyber dock settings retain previous value");
    Verify(DockPreferences.Default.Pixels(32,96) == 32 && cyber.Pixels(32,96) == 45, "user scale applies to controls");
    Verify(cyber.Pixels(32,144) == 67, "user scale combines with monitor DPI");
    Verify(DockPreferences.Save(root, cyber with { Theme = "cyberchip" }), "cyberchip palette accepted");
    File.WriteAllText(DockPreferences.PathFor(root), "{\"Theme\":\"violet\",\"ShowName\":false,\"TopMost\":false,\"StartVisible\":true,\"SummonMode\":\"toggle\",\"Collapsed\":true,\"X\":100,\"Y\":200}");
    var legacyDock = DockPreferences.Load(root);
    Verify(legacyDock.Theme == "violet" && !legacyDock.ShowName && !legacyDock.TopMost &&
        legacyDock.Orientation == "horizontal" && legacyDock.ScalePercent == 100 &&
        legacyDock.OpacityPercent == 100 && legacyDock.ShowStatus &&
        legacyDock.X == 100 && legacyDock.Collapsed, "legacy dock settings migrate");
    File.WriteAllText(DockPreferences.PathFor(root), "{\"ScalePercent\":100,\"ScalePercent\":140}");
    Verify(DockPreferences.Load(root) == DockPreferences.Default, "duplicate dock fields rejected");

    Console.WriteLine("PASS: " + checks + " S11-C desktop settings smoke checks.");
}
finally
{
    try { Directory.Delete(root, recursive: true); }
    catch (IOException) { }
    catch (UnauthorizedAccessException) { }
}
