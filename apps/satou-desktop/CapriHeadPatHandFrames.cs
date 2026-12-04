using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Collections.Generic;

namespace Satou.Desktop;

// Owner-selected local GIF, bounded decode once, no independent animation window.
internal sealed class CapriHeadPatHandFrames : IDisposable
{
    private readonly List<Bitmap> frames = new();
    internal int Count => frames.Count;
    internal Bitmap this[int index] => frames[index];

    internal static CapriHeadPatHandFrames? TryLoad(string? root)
    {
        if (string.IsNullOrWhiteSpace(root)) return null;
        var result = new CapriHeadPatHandFrames();
        try
        {
            var path = Path.Combine(root, "workspace", "avatar", "packs", "capri-desktop",
                "interaction", "headpat", "headpat.gif");
            if (!CapriHeadPatPreferences.SafePath(path)) return null;
            using var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);
            if (file.Length is < 13 or > 4 * 1024 * 1024) return null;
            byte[] data = new byte[(int)file.Length];
            file.ReadExactly(data);
            var header = data.AsSpan(0, 6);
            if (!header.SequenceEqual("GIF87a"u8) && !header.SequenceEqual("GIF89a"u8)) return null;
            int width = data[6] | data[7] << 8;
            int height = data[8] | data[9] << 8;
            if (width is < 1 or > 1024 || height is < 1 or > 1024) return null;
            using var stream = new MemoryStream(data, writable: false);
            using var image = Image.FromStream(stream, false, true);
            if (image.RawFormat.Guid != ImageFormat.Gif.Guid ||
                image.Width != width || image.Height != height) return null;
            int count = image.GetFrameCount(FrameDimension.Time);
            if (count is < 1 or > 16 || (long)width * height * count > 4_194_304) return null;
            for (int i = 0; i < count; i++)
            {
                image.SelectActiveFrame(FrameDimension.Time, i);
                var frame = new Bitmap(width, height, PixelFormat.Format32bppArgb);
                result.frames.Add(frame);
                using var g = Graphics.FromImage(frame);
                g.CompositingMode = System.Drawing.Drawing2D.CompositingMode.SourceCopy;
                g.DrawImage(image, new Rectangle(0, 0, width, height),
                    0, 0, width, height, GraphicsUnit.Pixel);
            }
            return result;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or
            ArgumentException or NotSupportedException or InvalidOperationException or
            System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
        {
            result.Dispose();
            return null;
        }
    }

    public void Dispose()
    {
        foreach (var frame in frames) frame.Dispose();
        frames.Clear();
    }
}
