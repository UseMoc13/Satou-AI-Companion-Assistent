using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;

namespace Satou.Desktop;

// Bounded session-owned frame cache. No disk I/O or bitmap allocation on
// animation ticks. At most ten output-sized frames (under 8.3 MB of pixels).
internal sealed class CapriLiveEyeFrames : IDisposable
{
    private readonly Dictionary<int, Bitmap> frames = new();

    internal Bitmap? Get(int eye) => frames.TryGetValue(eye, out var frame) ? frame : null;

    internal static CapriLiveEyeFrames? TryCreate(string? root, int eye, int mouth,
        int offset, bool flip, bool panel, bool gaze, bool blink, Size size)
    {
        var cache = new CapriLiveEyeFrames();
        bool complete = false;
        try
        {
            if (size.Width < CapriFaceExpressionPolicy.MinLiveWidth ||
                size.Width > CapriFaceExpressionPolicy.MaxLiveWidth ||
                size.Height <= 0 || size.Height > 480) return null;
            foreach (int index in CapriFaceExpressionPolicy.NeededEyes(eye, gaze, blink))
            {
                if (!CapriFacePreviewAssets.TryLoadPair(root, index, mouth, out var eyes, out var lips))
                    return null;
                using (eyes)
                using (lips)
                {
                    if (eyes == null || lips == null) return null;
                    using var composite = CapriFacePreviewAssets.Compose(eyes, lips, offset, flip, panel);
                    if (composite == null) return null;
                    var frame = new Bitmap(size.Width, size.Height, PixelFormat.Format32bppPArgb);
                    try
                    {
                        using var g = Graphics.FromImage(frame);
                        g.CompositingMode = CompositingMode.SourceCopy;
                        g.InterpolationMode = InterpolationMode.HighQualityBicubic;
                        g.PixelOffsetMode = PixelOffsetMode.HighQuality;
                        g.DrawImage(composite, new Rectangle(Point.Empty,size),
                            new Rectangle(Point.Empty,composite.Size), GraphicsUnit.Pixel);
                        cache.frames.Add(index, frame);
                    }
                    catch { frame.Dispose(); throw; }
                }
            }
            complete = true;
            return cache;
        }
        catch (Exception ex) when (ex is ArgumentException or InvalidOperationException or
            System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
        { return null; }
        finally { if (!complete) cache.Dispose(); }
    }

    public void Dispose()
    {
        foreach (var frame in frames.Values) frame.Dispose();
        frames.Clear();
    }
}
