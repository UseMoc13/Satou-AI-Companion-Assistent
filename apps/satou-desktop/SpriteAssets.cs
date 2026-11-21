using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

/// <summary>
/// S11-B: bounded local PNG sprite-sheet loader, no network, no plugins,
/// no file writes. Only workspace/avatar/chibi or workspace/avatar/full.
/// Missing or malformed assets fall back to built-in geometric preview.
/// </summary>
internal sealed class SpriteAssets : IDisposable
{
    private const int MaxManifestBytes = 16_384;
    private const long MaxPngBytes = 16L * 1024 * 1024;
    private const int MaxPixels = 8_388_608;
    private static readonly HashSet<string> AllowedStates =
        new(StringComparer.Ordinal) {
            "idle", "recording", "processing", "confirming", "speaking",
        };
    private static readonly Regex SafeFilename =
        new(@"^[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.png$",
            RegexOptions.CultureInvariant | RegexOptions.Compiled);

    private sealed record Strip(Bitmap Image, int Frames, int Fps);
    private readonly Dictionary<string, Strip> strips;

    public int FrameWidth { get; }
    public int FrameHeight { get; }
    public int AnchorX { get; }
    public int AnchorY { get; }

    private SpriteAssets(int width, int height, int anchorX, int anchorY,
                         Dictionary<string, Strip> images)
    {
        FrameWidth = width;
        FrameHeight = height;
        AnchorX = anchorX;
        AnchorY = anchorY;
        strips = images;
    }

    private static bool ExactFields(JsonElement item, params string[] fields)
    {
        if (item.ValueKind != JsonValueKind.Object) return false;
        var accepted = new HashSet<string>(fields, StringComparer.Ordinal);
        var count = 0;
        foreach (var property in item.EnumerateObject())
        {
            if (!accepted.Remove(property.Name)) return false;
            count++;
        }
        return count == fields.Length && accepted.Count == 0;
    }

    private static int RequiredInt(JsonElement element, string property,
                                   int min, int max)
    {
        var part = element.GetProperty(property);
        if (part.ValueKind != JsonValueKind.Number ||
            !part.TryGetInt32(out var value) || value < min || value > max)
            throw new InvalidDataException("invalid_" + property);
        return value;
    }

    private static Bitmap LoadVerifiedPng(string path, int expectedWidth,
                                          int expectedHeight)
    {
        if (!File.Exists(path) ||
            (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
            throw new InvalidDataException("missing_or_linked_png");
        var length = new FileInfo(path).Length;
        if (length < 33 || length > MaxPngBytes)
            throw new InvalidDataException("invalid_png_file_size");

        using var file = File.OpenRead(path);
        var header = new byte[33];
        file.ReadExactly(header);
        var pngMagic = new byte[] { 137, 80, 78, 71, 13, 10, 26, 10 };
        if (!header.AsSpan(0, 8).SequenceEqual(pngMagic) ||
            BinaryPrimitives.ReadInt32BigEndian(header.AsSpan(8, 4)) != 13 ||
            !header.AsSpan(12, 4).SequenceEqual("IHDR"u8))
            throw new InvalidDataException("invalid_png_header");
        int width = BinaryPrimitives.ReadInt32BigEndian(header.AsSpan(16, 4));
        int height = BinaryPrimitives.ReadInt32BigEndian(header.AsSpan(20, 4));
        if (width <= 0 || height <= 0 || width > 8192 || height > 4096 ||
            (long)width * height > MaxPixels)
            throw new InvalidDataException("invalid_png_dimensions");
        if (width != expectedWidth || height != expectedHeight)
            throw new InvalidDataException("sprite_sheet_dimensions_mismatch");
        if (header[24] != 8 || header[25] != 6)
            throw new InvalidDataException("expected_8_bit_rgba_png");
        file.Position = 0;
        using var loaded = Image.FromStream(file, false, true);
        if (loaded.Width != width || loaded.Height != height)
            throw new InvalidDataException("image_header_mismatch");
        // Clone the image so it no longer holds a user artwork file open.
        return new Bitmap(loaded);
    }

    public static bool TryLoad(string projectRoot, string mode,
                               out SpriteAssets? result, out string status)
    {
        result = null;
        status = "Geometric fallback";
        if (mode is not ("chibi" or "full")) return false;
        return TryLoadFolder(Path.Combine(projectRoot, "workspace", "avatar", mode),
            mode, out result, out status);
    }

    internal static bool TryLoadFolder(string folder, string mode,
                                      out SpriteAssets? result, out string status)
    {
        result = null;
        status = "Geometric fallback";
        var manifestPath = Path.Combine(folder, "manifest.json");
        var loaded = new Dictionary<string, Strip>(StringComparer.Ordinal);
        try
        {
            AvatarPackStore.CheckNoLinks(folder);
            if (!File.Exists(manifestPath))
            {
                status = "No " + mode + " sprites (fallback)";
                return false;
            }
            if ((File.GetAttributes(manifestPath) & FileAttributes.ReparsePoint) != 0 ||
                new FileInfo(manifestPath).Length > MaxManifestBytes)
                throw new InvalidDataException("invalid_manifest_file");
            using var document = JsonDocument.Parse(File.ReadAllText(manifestPath),
                new JsonDocumentOptions { MaxDepth = 8 });
            var root = document.RootElement;
            if (!ExactFields(root, "schema_version", "frame_width",
                             "frame_height", "anchor_x", "anchor_y", "animations"))
                throw new InvalidDataException("invalid_manifest_fields");
            if (RequiredInt(root, "schema_version", 1, 1) != 1)
                throw new InvalidDataException("unsupported_manifest_version");
            var width = RequiredInt(root, "frame_width", 1, 2048);
            var height = RequiredInt(root, "frame_height", 1, 2048);
            var anchorX = RequiredInt(root, "anchor_x", 0, width);
            var anchorY = RequiredInt(root, "anchor_y", 0, height);
            var animations = root.GetProperty("animations");
            if (animations.ValueKind != JsonValueKind.Object ||
                !animations.TryGetProperty("idle", out _))
                throw new InvalidDataException("idle_animation_required");
            var count = 0;
            foreach (var item in animations.EnumerateObject())
            {
                if (!AllowedStates.Contains(item.Name))
                    throw new InvalidDataException("unsupported_animation_state");
                if (!ExactFields(item.Value, "file", "frames", "fps"))
                    throw new InvalidDataException("invalid_animation_fields");
                var filePart = item.Value.GetProperty("file");
                if (filePart.ValueKind != JsonValueKind.String)
                    throw new InvalidDataException("invalid_sprite_filename");
                var fileName = filePart.GetString();
                if (fileName == null || !SafeFilename.IsMatch(fileName))
                    throw new InvalidDataException("invalid_sprite_filename");
                var frames = RequiredInt(item.Value, "frames", 1, 64);
                var fps = RequiredInt(item.Value, "fps", 1, 30);
                var sheetWidth = (long)width * frames;
                if (sheetWidth > 8192 || sheetWidth * height > MaxPixels)
                    throw new InvalidDataException("oversized_sprite_sheet");
                var bitmap = LoadVerifiedPng(
                    Path.Combine(folder, fileName), (int)sheetWidth, height);
                loaded.Add(item.Name, new Strip(bitmap, frames, fps));
                count++;
            }
            if (count == 0) throw new InvalidDataException("empty_animations");
            result = new SpriteAssets(width, height, anchorX, anchorY, loaded);
            status = mode + " sprites: " + count + " state(s)";
            return true;
        }
        catch (Exception exc) when (exc is IOException or JsonException
                                   or ArgumentException or UnauthorizedAccessException
                                   or InvalidDataException or InvalidOperationException or OutOfMemoryException
                                   or System.Runtime.InteropServices.ExternalException)
        {
            foreach (var image in loaded.Values) image.Image.Dispose();
            status = "Invalid sprites (fallback)";
            return false;
        }
    }

    public int FramesPerSecond(string phase)
    {
        if (!strips.TryGetValue(phase, out var strip))
            strip = strips["idle"];
        return strip.Fps;
    }

    public void Draw(Graphics graphics, string phase, int displayedHeight,
                     int windowWidth, int windowHeight, long elapsedMs)
    {
        if (!strips.TryGetValue(phase, out var strip))
            strip = strips["idle"];
        var index = (int)((elapsedMs * strip.Fps / 1000L) % strip.Frames);
        var scale = displayedHeight / (float)FrameHeight;
        var w = Math.Max(1, (int)Math.Round(FrameWidth * scale));
        var h = Math.Max(1, (int)Math.Round(FrameHeight * scale));
        var anchorScreenX = windowWidth / 2f;
        var anchorScreenY = windowHeight - 32f;
        var x = (int)Math.Round(anchorScreenX - AnchorX * scale);
        var y = (int)Math.Round(anchorScreenY - AnchorY * scale);
        var destination = new Rectangle(x, y, w, h);
        var source = new Rectangle(index * FrameWidth, 0, FrameWidth, FrameHeight);
        graphics.InterpolationMode = InterpolationMode.HighQualityBicubic;
        graphics.DrawImage(strip.Image, destination, source, GraphicsUnit.Pixel);
    }

    public int WindowWidth(int displayedHeight)
    {
        var scale = displayedHeight / (float)FrameHeight;
        var radius = Math.Max(AnchorX, FrameWidth - AnchorX);
        return Math.Max(130, (int)Math.Ceiling(2 * radius * scale + 28));
    }

    public void Dispose()
    {
        foreach (var strip in strips.Values) strip.Image.Dispose();
        strips.Clear();
    }
}
