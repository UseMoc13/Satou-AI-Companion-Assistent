using System;
using System.IO;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Satou.Desktop;

// Visual preferences only; never store transcripts, AI credentials or permissions.
internal sealed record ChatPreferences(string RevealMode, string SizeMode, int Width,
    int Height, int RevealSpeed, bool AutoOpenVoice, int AdaptiveMinHeight = 210,
    string VoiceOpenMode = "legacy", string ReopenMode = "keep",
    int HoverHideSeconds = 2, int ChatHideSeconds = 25, int AnswerHideSeconds = 20,
    int ComposerHideSeconds = 18)
{
    public static ChatPreferences Default => new("instant", "fixed", 450, 420, 18, true);
    // Preserve the old checkbox setting when loading an S11-C6 file.
    [JsonIgnore]
    public string EffectiveVoiceOpenMode => VoiceOpenMode == "legacy"
        ? (AutoOpenVoice ? "recording" : "manual") : VoiceOpenMode;
    private bool Valid => RevealMode is ("instant" or "sync" or "after" or "immediate" or "typewriter")
        && SizeMode is ("fixed" or "adaptive") && Width is >= 330 and <= 1100
        && Height is >= 180 and <= 900 && RevealSpeed is >= 5 and <= 60
        && AdaptiveMinHeight is >= 180 and <= 900
        && VoiceOpenMode is ("legacy" or "recording" or "answer" or "manual")
        && ReopenMode is ("keep" or "blank" or "clear")
        && HoverHideSeconds is >= 1 and <= 15
        && ChatHideSeconds is >= 0 and <= 300
        && AnswerHideSeconds is >= 0 and <= 300
        && ComposerHideSeconds is >= 0 and <= 300;
    private static string PathFor(string root) => Path.Combine(root, "workspace", "avatar", "chat-preferences.json");
    private static bool IsLink(string path) => (File.Exists(path) || Directory.Exists(path))
        && (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0;

    public static ChatPreferences Load(string? root)
    {
        if (string.IsNullOrWhiteSpace(root)) return Default;
        try
        {
            var file = PathFor(root);
            if (!File.Exists(file) || IsLink(file) || new FileInfo(file).Length > 4096) return Default;
            var value = JsonSerializer.Deserialize<ChatPreferences>(File.ReadAllText(file));
            return value != null && value.Valid ? value : Default;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or JsonException or ArgumentException)
        { return Default; }
    }

    public static void Save(string? root, ChatPreferences value)
    {
        if (string.IsNullOrWhiteSpace(root) || !value.Valid) return;
        string? temp = null;
        try
        {
            var file = PathFor(root);
            var folder = Path.GetDirectoryName(file)!;
            if (IsLink(Path.Combine(root, "workspace")) || IsLink(folder) || IsLink(file)) return;
            Directory.CreateDirectory(folder);
            temp = Path.Combine(folder, "chat-" + Guid.NewGuid().ToString("N") + ".tmp");
            File.WriteAllText(temp, JsonSerializer.Serialize(value));
            File.Move(temp, file, overwrite: true);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or ArgumentException) { }
        finally
        {
            if (temp != null)
                try { File.Delete(temp); } catch (IOException) { } catch (UnauthorizedAccessException) { }
        }
    }
}
