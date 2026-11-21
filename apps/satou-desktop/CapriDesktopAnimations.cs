using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;

namespace Satou.Desktop;

// Optional Capri Desktop-only animation clips, from the original artist.
// Deliberately never opens a file in CapriCore's tree. Movement is not enabled
// here; the walk strip is prepared for a later bounded movement controller.
internal sealed class CapriDesktopAnimations : IDisposable
{
    internal sealed record Clip(string File, int Frames, int Fps, bool Loop);
    internal static readonly IReadOnlyDictionary<string, Clip> Clips =
        new Dictionary<string, Clip>(StringComparer.Ordinal)
        {
            ["blink"] = new("blink.png", 4, 8, false),
            ["grin"] = new("grin.png", 16, 8, false),
            ["arrive"] = new("arrive.png", 14, 15, false),
            ["walk"] = new("walk.png", 12, 12, true)
        };

    private readonly string folder;
    private readonly Dictionary<string, Bitmap> cache = new(StringComparer.Ordinal);
    private readonly LinkedList<string> lru = new();
    private CapriDesktopAnimations(string folder) => this.folder = folder;

    internal static bool TryOpen(string projectRoot, out CapriDesktopAnimations? result)
    {
        result = null;
        var folder = Path.Combine(projectRoot, "workspace", "avatar", "packs",
            "capri-desktop", "third_party", "capri-desktop", "assets", "sprites");
        try
        {
            CheckNoLinks(folder);
            if (!Directory.Exists(folder)) return false;
            if (!File.Exists(Path.Combine(folder, "grin.png")) ||
                !File.Exists(Path.Combine(folder, "blink.png"))) return false;
            result = new CapriDesktopAnimations(folder);
            return true;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
                                   or InvalidDataException or ArgumentException)
        {
            return false;
        }
    }

    private static void CheckNoLinks(string path)
    {
        for (var part = new DirectoryInfo(Path.GetFullPath(path));
             part != null; part = part.Parent)
            if (part.Exists && (part.Attributes & FileAttributes.ReparsePoint) != 0)
                throw new InvalidDataException("linked_directory");
    }

    // A closed local event-to-sprite mapping. Unlike Core, Desktop shows the
    // original animated reaction strips rather than static facial pictures.
    internal static string? Choose(string phase, string source, bool blink)
    {
        if (phase != "idle") return null; // speaking keeps legacy animated mouth
        return source switch
        {
            "avatar.summoned" => "arrive",
            "avatar.clicked" or "model.switched" => "grin",
            "chat.opened" => "blink",
            _ => blink ? "blink" : null,
        };
    }

    internal bool Draw(Graphics g, string? clipName, long elapsedMs,
        int displayHeight, int windowWidth, int windowHeight)
    {
        if (clipName == null || !Clips.TryGetValue(clipName, out var clip) ||
            elapsedMs < 0) return false;
        long index = elapsedMs * clip.Fps / 1000L;
        if (!clip.Loop && index >= clip.Frames) return false;
        if (clip.Loop) index %= clip.Frames;
        var image = Get(clipName, clip);
        if (image == null) return false;

        // Capri Desktop's sprite sheets use 240x384 cells; pivotY=.0547
        // measures from the lower edge in its original game runtime.
        float scale = displayHeight / 384f;
        var dest = new Rectangle(
            (int)Math.Round(windowWidth / 2f - 120f * scale),
            (int)Math.Round(windowHeight - 7f - 363f * scale),
            Math.Max(1, (int)Math.Round(240f * scale)),
            Math.Max(1, (int)Math.Round(384f * scale)));
        var source = new Rectangle((int)index * 240, 0, 240, 384);
        g.InterpolationMode = InterpolationMode.HighQualityBicubic;
        g.DrawImage(image, dest, source, GraphicsUnit.Pixel);
        return true;
    }

    private Bitmap? Get(string key, Clip clip)
    {
        if (cache.TryGetValue(key, out var bitmap))
        {
            lru.Remove(key);
            lru.AddLast(key);
            return bitmap;
        }
        try
        {
            var path = Path.Combine(folder, clip.File);
            var info = new FileInfo(path);
            if (!info.Exists || info.Length < 33 || info.Length > 4 * 1024 * 1024 ||
                (info.Attributes & FileAttributes.ReparsePoint) != 0) return null;
            var bytes = File.ReadAllBytes(path);
            if (!bytes.AsSpan(0, 8).SequenceEqual(new byte[] {
                137,80,78,71,13,10,26,10 }) ||
                BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(16,4)) != clip.Frames * 240 ||
                BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(20,4)) != 384)
                return null;
            using var data = new MemoryStream(bytes, writable: false);
            using var decoded = new Bitmap(data);
            if (decoded.Width != clip.Frames * 240 || decoded.Height != 384)
                return null;
            bitmap = new Bitmap(decoded);
            cache.Add(key, bitmap);
            lru.AddLast(key);
            while (cache.Count > 3)
            {
                var oldest = lru.First!.Value;
                lru.RemoveFirst();
                cache.Remove(oldest, out var discarded);
                discarded?.Dispose();
            }
            return bitmap;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
                                   or ArgumentException or OutOfMemoryException
                                   or System.Runtime.InteropServices.ExternalException)
        {
            return null;
        }
    }

    public void Dispose()
    {
        foreach (var image in cache.Values) image.Dispose();
        cache.Clear();
        lru.Clear();
    }
}
