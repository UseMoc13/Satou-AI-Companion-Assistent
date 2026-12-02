using System;
using System.IO;
using System.Text;
using System.Globalization;

namespace Satou.Desktop;

// Appearance only. The diagnostic activation/lease and caption text are
// never persisted. Reuse the established bounded local preference writer.
internal readonly record struct CapriFacePreferences(int Preset, string Payload)
{
    internal static CapriFacePreferences Default => new(0,
        "5,1,0,0,1,240,0,1,1,chunk,occasional,video,below,360,16,6,0");
    internal static string PathFor(string root) =>
        Path.Combine(root,"workspace","avatar","capri-face-v1.txt");
    internal string Format() => FormattableString.Invariant($"{Preset}|{Payload}");
    internal static bool TryParse(string value, out CapriFacePreferences result)
    {
        result = Default;
        if (value.Length is < 1 or > 240) return false;
        var parts = value.Split('|');
        if (parts.Length != 2 ||
            !int.TryParse(parts[0],NumberStyles.None,CultureInfo.InvariantCulture,out int preset) ||
            preset < 0 || preset > CapriFaceExpressionPolicy.Presets.Length ||
            !CapriFaceExpressionPolicy.TryParsePresentation(parts[1],out var speech,out _,out _) ||
            !CapriFaceExpressionPolicy.TryParseLiveSpeech(speech,out int eye,out int mouth,
                out _,out _,out _,out _,out _,out _,out _,out _)) return false;
        if (preset < CapriFaceExpressionPolicy.Presets.Length &&
            (!CapriFaceExpressionPolicy.TryPreset(preset,out int e,out int m) || e != eye || m != mouth)) return false;
        result = new(preset,parts[1]); return true;
    }
    internal static CapriFacePreferences Load(string? root)
    {
        if (string.IsNullOrWhiteSpace(root)) return Default;
        try
        {
            var path = PathFor(root);
            if (!CapriHeadPatPreferences.SafePath(path)) return Default;
            using var stream = new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read);
            if (stream.Length is < 1 or > 240) return Default;
            var bytes = new byte[(int)stream.Length];
            stream.ReadExactly(bytes);
            return TryParse(Encoding.ASCII.GetString(bytes),out var saved) ? saved : Default;
        }
        catch(Exception ex) when(ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
        { return Default; }
    }
    internal static bool Save(string? root, CapriFacePreferences value) =>
        !string.IsNullOrWhiteSpace(root) && TryParse(value.Format(),out _) &&
        CapriHeadPatPreferences.SaveText(PathFor(root),value.Format());
}
