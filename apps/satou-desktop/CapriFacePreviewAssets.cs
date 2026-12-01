using System;
using System.Drawing;
using System.IO;
using System.Security.Cryptography;
using System.Text.Json;
using System.Collections.Generic;

namespace Satou.Desktop;

// Explicit Settings preview only; reads two validated local images on request.
// Does not read the original avatar pack, start timers or mutate runtime state.
internal static class CapriFacePreviewAssets
{
    internal static readonly (string Label, string Eyes, string Mouth)[] Presets =
        CapriFaceExpressionPolicy.Presets;

    private static void CheckPath(string path)
    {
        for (string? p = Path.GetFullPath(path); p != null; p = Path.GetDirectoryName(p))
        {
            if ((File.GetAttributes(p) & FileAttributes.ReparsePoint) != 0)
                throw new IOException("linked path");
            if (Path.GetDirectoryName(p) == p) break;
        }
    }

    private static Bitmap Read(string folder, JsonElement entries, string name)
    {
        var info = entries.GetProperty(name);
        var path = Path.Combine(folder, name);
        CheckPath(path);
        int length = info.GetProperty("bytes").GetInt32();
        if (length <= 0 || length > 1024 * 1024)
            throw new InvalidDataException("size");
        using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);
        if (stream.Length != length) throw new InvalidDataException("length");
        var bytes = new byte[length];
        stream.ReadExactly(bytes);
        if (!string.Equals(Convert.ToHexString(SHA256.HashData(bytes)),
                info.GetProperty("sha256").GetString(), StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("hash");
        // Check dimensions before invoking the decoder.
        if (bytes.Length < 33 || !bytes.AsSpan(0, 16).SequenceEqual(
            new byte[] {137,80,78,71,13,10,26,10,0,0,0,13,73,72,68,82}))
            throw new InvalidDataException("header");
        int w = System.Buffers.Binary.BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(16,4));
        int h = System.Buffers.Binary.BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(20,4));
        if (w != 1024 || h is not (339 or 341 or 342) || bytes[24] != 8 || bytes[25] != 6 ||
            info.GetProperty("width").GetInt32() != w || info.GetProperty("height").GetInt32() != h)
            throw new InvalidDataException("dimensions");
        using var memory = new MemoryStream(bytes, writable: false);
        using var decoded = Image.FromStream(memory, false, true);
        if (decoded.Width != w || decoded.Height != h ||
            decoded.RawFormat.Guid != System.Drawing.Imaging.ImageFormat.Png.Guid)
            throw new InvalidDataException("decoded image");
        return new Bitmap(decoded);
    }

    internal static bool TryLoad(string? root, int preset, out Bitmap? eyes,
        out Bitmap? mouth)
    {
        eyes = mouth = null;
        if (!CapriFaceExpressionPolicy.TryPreset(preset, out int eyeIndex, out int mouthIndex))
            return false;
        return TryLoadPair(root, eyeIndex, mouthIndex, out eyes, out mouth);
    }

    internal static bool TryLoadPair(string? root, int eyeIndex, int mouthIndex,
        out Bitmap? eyes, out Bitmap? mouth)
    {
        eyes = mouth = null;
        if (string.IsNullOrWhiteSpace(root) ||
            !CapriFaceExpressionPolicy.TryPair(eyeIndex, mouthIndex, out var eyeName, out var mouthName))
            return false;
        try
        {
            var folder = Path.Combine(root, "workspace", "avatar", "packs", "capri-desktop", "interaction", "face-v1");
            var manifest = Path.Combine(folder, "manifest.json");
            CheckPath(manifest);
            using var stream = new FileStream(manifest, FileMode.Open, FileAccess.Read, FileShare.Read);
            if (stream.Length > 65536) return false;
            using var json = JsonDocument.Parse(stream, new JsonDocumentOptions { MaxDepth = 8 });
            var catalog = json.RootElement;
            if (catalog.GetProperty("schemaVersion").GetInt32() != 1 ||
                catalog.GetProperty("eyes").GetInt32() != 39 ||
                catalog.GetProperty("mouths").GetInt32() != 13) return false;
            var entries = catalog.GetProperty("assets");
            var names = new HashSet<string>(StringComparer.Ordinal);
            foreach (var entry in entries.EnumerateObject())
                if (!names.Add(entry.Name)) return false;
            if (names.Count != 52) return false;
            eyes = Read(folder, entries, eyeName);
            mouth = Read(folder, entries, mouthName);
            return true;
        }
        catch (Exception ex) when (ex is InvalidDataException or IOException or UnauthorizedAccessException or
            JsonException or InvalidOperationException or ArgumentException or
            KeyNotFoundException or FormatException or OverflowException or
            System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
        {
            eyes?.Dispose();
            mouth?.Dispose();
            eyes = mouth = null;
            return false;
        }
    }

    internal static Bitmap? Compose(Bitmap eyes, Bitmap mouth, int mouthOffset, bool flip,
        bool greenEyePanel = true)
    {
        if (!CapriFaceExpressionPolicy.TryLayout(eyes.Size, mouth.Size, mouthOffset,
            out var eyeRect, out var mouthRect)) return null;
        Bitmap? result = null;
        try
        {
            result = new Bitmap(CapriFaceExpressionPolicy.CanvasWidth,
                CapriFaceExpressionPolicy.CanvasHeight, System.Drawing.Imaging.PixelFormat.Format32bppPArgb);
            using (var g = Graphics.FromImage(result))
            {
                g.Clear(Color.Transparent);
                if (greenEyePanel)
                {
                    using var panelBrush = new SolidBrush(CapriFaceExpressionPolicy.EyePanelColor);
                    g.FillRectangle(panelBrush, CapriFaceExpressionPolicy.EyePanelBounds);
                }
                g.DrawImageUnscaled(eyes, eyeRect.Location);
                g.DrawImageUnscaled(mouth, mouthRect.Location);
            }
            if (flip) result.RotateFlip(RotateFlipType.RotateNoneFlipX);
            return result;
        }
        catch (Exception ex) when (ex is ArgumentException or InvalidOperationException or
            System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
        {
            result?.Dispose();
            return null;
        }
    }
}
