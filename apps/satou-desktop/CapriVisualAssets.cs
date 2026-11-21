using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text.Json;

namespace Satou.Desktop;

// Optional, hash-verified, read-only local CapriCore expression frames.
// Never fetches artwork over a network, never imports executable content and
// never caches more than three large 1254px canvases in decoded RAM.
internal sealed class CapriVisualAssets : IDisposable
{
    private const int Canvas = 1254;
    private const long MaxCatalog = 85_000;
    private const long MaxImage = 4 * 1024 * 1024;
    private readonly Dictionary<string, (string Path, string Hash)> catalog = new(
        StringComparer.Ordinal);
    private readonly Dictionary<string, Bitmap> cache = new(StringComparer.Ordinal);
    private readonly LinkedList<string> lru = new();
    private readonly List<(string Key, int DurationMs)> intro = new();
    internal bool HasIntro => intro.Count == 7;

    private CapriVisualAssets() { }

    internal static bool TryOpen(string projectRoot, out CapriVisualAssets? result,
        out string report)
    {
        result = null;
        report = "Capri expressions not installed (run local importer)";
        var root = Path.Combine(projectRoot, "workspace", "avatar",
            "packs", "capri-desktop", "third_party", "CapriCore",
            "assets", "capri");
        try
        {
            CheckNoLinkedDirectories(root);
            var expressions = Path.Combine(root, "sprites", "v1");
            var poses = Path.Combine(root, "sprites", "poses-v2");
            var assets = new CapriVisualAssets();
            // CapriCore uses v2 for expression catalog and v1 for poses.
            // Keep version checks strict so malformed catalogs fail closed.
            assets.ReadCatalog(Path.Combine(expressions, "runtime-sprite-set.json"),
                expressions, "sprites", expectedSchemaVersion: 2);
            assets.ReadCatalog(Path.Combine(poses, "runtime-poses.json"),
                Path.Combine(poses, "PNG"), "sprites", expectedSchemaVersion: 1);
            assets.ReadIntro(Path.Combine(root, "intro-v1", "runtime-intro.json"),
                Path.Combine(root, "intro-v1"));
            foreach (var required in new[] { "capri-idle-happy.png",
                "capri-idle-surprised.png", "capri-idle-thinking.png",
                "capri-idle-attentive.png", "capri-idle-concerned.png",
                "capri-idle-blink_closed.png" })
                if (!assets.catalog.ContainsKey(required))
                    throw new InvalidDataException("missing_expression_catalog");
            result = assets;
            report = "CapriCore expressions available (local, hashed)";
            return true;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
                                   or InvalidDataException or JsonException
                                   or ArgumentException or InvalidOperationException
                                   or KeyNotFoundException)
        {
            report = "CapriCore expressions unavailable (original sprites retained)";
            return false;
        }
    }

    private static void CheckNoLinkedDirectories(string path)
    {
        for (var part = new DirectoryInfo(Path.GetFullPath(path));
             part != null; part = part.Parent)
            if (part.Exists && (part.Attributes & FileAttributes.ReparsePoint) != 0)
                throw new InvalidDataException("linked_directory");
    }

    private void ReadCatalog(string manifest, string folder, string group,
        int expectedSchemaVersion)
    {
        if (!File.Exists(manifest) || new FileInfo(manifest).Length > MaxCatalog ||
            (File.GetAttributes(manifest) & FileAttributes.ReparsePoint) != 0)
            throw new InvalidDataException("invalid_catalog");
        using var data = JsonDocument.Parse(File.ReadAllText(manifest),
            new JsonDocumentOptions { MaxDepth = 12 });
        var root = data.RootElement;
        if (root.GetProperty("schemaVersion").GetInt32() != expectedSchemaVersion)
            throw new InvalidDataException("invalid_version");
        var entries = root.GetProperty(group);
        if (entries.ValueKind != JsonValueKind.Array || entries.GetArrayLength() > 100)
            throw new InvalidDataException("too_many_assets");
        foreach (var entry in entries.EnumerateArray())
        {
            var name = entry.GetProperty("file").GetString();
            var hash = entry.GetProperty("sha256").GetString();
            if (!CapriVisualPolicy.IsAllowed(name) || hash == null) continue;
            if (hash.Length != 64 || hash.Any(c => !Uri.IsHexDigit(c)))
                throw new InvalidDataException("invalid_hash");
            var full = Path.Combine(folder, name!);
            if (!File.Exists(full) || new FileInfo(full).Length > MaxImage ||
                (File.GetAttributes(full) & FileAttributes.ReparsePoint) != 0)
                continue;
            if (!catalog.TryAdd(name!, (full, hash)))
                throw new InvalidDataException("duplicate_asset");
        }
    }


    private void ReadIntro(string manifest, string folder)
    {
        // This catalog is optional; expressions still work without it.
        if (!File.Exists(manifest) || new FileInfo(manifest).Length > MaxCatalog)
            return;
        using var doc = JsonDocument.Parse(File.ReadAllText(manifest),
            new JsonDocumentOptions { MaxDepth = 10 });
        if (doc.RootElement.GetProperty("schemaVersion").GetInt32() != 1)
            return;
        var frames = doc.RootElement.GetProperty("frames");
        if (frames.ValueKind != JsonValueKind.Array || frames.GetArrayLength() != 7)
            return;
        string[] expected = { "01-signal", "02-gaze", "03-arrival",
            "04-landing", "05-greeting", "06-wink", "07-ready" };
        var candidate = new List<(string Key, int DurationMs)>();
        foreach (var (entry, i) in frames.EnumerateArray().Select((entry, i) => (entry, i)))
        {
            string? id = entry.GetProperty("id").GetString();
            string? file = entry.GetProperty("file").GetString();
            string? hash = entry.GetProperty("sha256").GetString();
            int duration = entry.GetProperty("ms").GetInt32();
            if (id != expected[i] || file != "PNG/" + id + ".png" ||
                hash == null || hash.Length != 64 ||
                hash.Any(c => !Uri.IsHexDigit(c)) || duration < 70 || duration > 2000)
                return;
            string path = Path.Combine(folder, "PNG", id + ".png");
            if (!File.Exists(path) || new FileInfo(path).Length > MaxImage ||
                (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                return;
            string key = "intro:" + id;
            catalog.Add(key, (path, hash));
            candidate.Add((key, duration));
        }
        intro.AddRange(candidate);
    }

    internal bool TryDrawIntro(Graphics canvas, long elapsedMs,
        int displayHeight, int windowWidth, int windowHeight)
    {
        if (!HasIntro || elapsedMs < 0) return false;
        foreach (var item in intro)
        {
            if (elapsedMs < item.DurationMs)
                return TryDraw(canvas, item.Key, displayHeight,
                    windowWidth, windowHeight);
            elapsedMs -= item.DurationMs;
        }
        return false;
    }

    internal bool TryDraw(Graphics canvas, string key, int displayHeight,
        int windowWidth, int windowHeight)
    {
        if (!catalog.TryGetValue(key, out var path)) return false;
        Bitmap? picture = GetImage(key, path);
        if (picture == null) return false;
        float scale = displayHeight / (float)Canvas;
        int x = (int)Math.Round(windowWidth / 2f - 627f * scale);
        int y = (int)Math.Round(windowHeight - 7f - 1166f * scale);
        var dest = new Rectangle(x, y,
            Math.Max(1, (int)Math.Round(Canvas * scale)),
            Math.Max(1, (int)Math.Round(Canvas * scale)));
        canvas.InterpolationMode = InterpolationMode.HighQualityBicubic;
        canvas.DrawImage(picture, dest, new Rectangle(0, 0, Canvas, Canvas),
            GraphicsUnit.Pixel);
        return true;
    }

    private Bitmap? GetImage(string key, (string Path, string Hash) entry)
    {
        if (cache.TryGetValue(key, out var existing))
        {
            lru.Remove(key);
            lru.AddLast(key);
            return existing;
        }
        try
        {
            var file = new FileInfo(entry.Path);
            if (!file.Exists || file.Length <= 33 || file.Length > MaxImage ||
                (file.Attributes & FileAttributes.ReparsePoint) != 0)
                return null;
            byte[] bytes = File.ReadAllBytes(entry.Path);
            if (!SHA256.HashData(bytes).AsSpan().SequenceEqual(
                    Convert.FromHexString(entry.Hash)))
                return null;
            using var stream = new MemoryStream(bytes, writable: false);
            using var decoded = new Bitmap(stream);
            if (decoded.Width != Canvas || decoded.Height != Canvas) return null;
            var image = new Bitmap(decoded); // detach from local file/stream
            cache.Add(key, image);
            lru.AddLast(key);
            while (cache.Count > 3)
            {
                string first = lru.First!.Value;
                lru.RemoveFirst();
                cache.Remove(first, out var old);
                old?.Dispose();
            }
            return image;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
                                   or ArgumentException or InvalidDataException
                                   or OutOfMemoryException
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
