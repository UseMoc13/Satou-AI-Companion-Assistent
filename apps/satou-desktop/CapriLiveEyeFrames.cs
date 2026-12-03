using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;

namespace Satou.Desktop;

// Cache independent eye/panel and mouth layers rather than the cartesian
// product of expressions. Auto Expression caches bounded activity and mood layers.
// No asset reads or managed bitmap allocations on animation ticks.
internal sealed class CapriLiveEyeFrames : IDisposable
{
    private readonly Dictionary<int, Bitmap> eyes = new();
    private readonly Dictionary<int, Bitmap> mouths = new();

    internal Bitmap? Get(int eye) => eyes.TryGetValue(eye, out var frame) ? frame : null;
    internal Bitmap? GetMouth(int mouth) => mouths.TryGetValue(mouth, out var frame) ? frame : null;

    private static void AddLayer(Dictionary<int, Bitmap> target, int index, Bitmap source, Size size)
    {
        var frame = new Bitmap(size.Width, size.Height, PixelFormat.Format32bppPArgb);
        try
        {
            using var g = Graphics.FromImage(frame);
            g.CompositingMode = CompositingMode.SourceCopy;
            g.InterpolationMode = InterpolationMode.HighQualityBicubic;
            g.PixelOffsetMode = PixelOffsetMode.HighQuality;
            g.DrawImage(source, new Rectangle(Point.Empty, size),
                new Rectangle(Point.Empty, source.Size), GraphicsUnit.Pixel);
            target.Add(index, frame);
        }
        catch { frame.Dispose(); throw; }
    }

    internal static CapriLiveEyeFrames? TryCreate(string? root, int eye, int mouth,
        int offset, bool flip, bool panel, bool gaze, bool blink, string mode, Size size, bool autoExpression = false, bool exact = false)
    {
        var cache = new CapriLiveEyeFrames();
        bool complete = false;
        try
        {
            if (size.Width < CapriFaceExpressionPolicy.MinLiveWidth ||
                size.Width > CapriFaceExpressionPolicy.MaxLiveWidth ||
                size.Height <= 0 || size.Height > 480 ||
                !CapriFaceExpressionPolicy.ValidMouthMode(mode)) return null;
            using var blankMouth = new Bitmap(1024,339,PixelFormat.Format32bppPArgb);
            using var blankEyes = new Bitmap(1024,342,PixelFormat.Format32bppPArgb);
            int[] requiredEyes = exact ? new[] { eye } :
                CapriFaceExpressionPolicy.PresentationEyes(eye, mouth, gaze, blink, autoExpression, mood: true);
            int[] eyes = !exact && autoExpression ?
                CapriFaceExpressionPolicy.PresentationEyes(eye, mouth, gaze, blink, true, mood: true, speech: true) :
                requiredEyes;
            foreach (int index in eyes)
            {
                if (!CapriFacePreviewAssets.TryLoadPair(root, index, mouth, out var layer, out var unused))
                {
                    if (Array.IndexOf(requiredEyes, index) >= 0) return null;
                    continue;
                }
                using (layer)
                using (unused)
                {
                    if (layer == null) return null;
                    using var composite = CapriFacePreviewAssets.Compose(layer, blankMouth, offset, flip, panel);
                    if (composite == null) return null;
                    AddLayer(cache.eyes, index, composite, size);
                }
            }
            int[] requiredMouths = exact ? new[] { mouth } :
                CapriFaceExpressionPolicy.PresentationMouths(eye, mouth, mode, autoExpression, mood: true);
            int[] mouths = !exact && autoExpression ?
                CapriFaceExpressionPolicy.PresentationMouths(eye, mouth, mode, true, mood: true, speech: true) :
                requiredMouths;
            foreach (int index in mouths)
            {
                if (!CapriFacePreviewAssets.TryLoadPair(root, eye, index, out var unused, out var layer))
                {
                    if (Array.IndexOf(requiredMouths, index) >= 0) return null;
                    continue;
                }
                using (unused)
                using (layer)
                {
                    if (layer == null) return null;
                    using var composite = CapriFacePreviewAssets.Compose(blankEyes, layer, offset, flip, false);
                    if (composite == null) return null;
                    AddLayer(cache.mouths, index, composite, size);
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
        foreach (var frame in eyes.Values) frame.Dispose();
        foreach (var frame in mouths.Values) frame.Dispose();
        eyes.Clear();
        mouths.Clear();
    }
}
