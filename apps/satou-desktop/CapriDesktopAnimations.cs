using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;

namespace Satou.Desktop;

// Optional Capri Desktop-only animation clips, from the original artist.
// Deliberately never opens a file in CapriCore's tree. Movement is not enabled
// here; the walk strip is prepared for a later bounded movement controller.
internal sealed class CapriDesktopAnimations : IDisposable
{
    internal sealed record Clip(string File, int Frames, int Fps, bool Loop,
        int CellWidth = 240);
    internal static readonly IReadOnlyDictionary<string, Clip> Clips =
        new Dictionary<string, Clip>(StringComparer.Ordinal)
        {
            ["blink"] = new("blink.png", 4, 8, false),
            ["grin"] = new("grin.png", 16, 8, false),
            ["arrive"] = new("arrive.png", 14, 15, false),
            ["leave"] = new("leave.png", 12, 15, false),
            ["walk"] = new("walk.png", 12, 12, true),
            // Runtime modern standing from cross/Pet.cs (not the old
            // 16-frame 240px idle metadata in quest clips.json).
            ["idle"] = new("idle.png", 60, 24, true, 116),
            ["idle_blink"] = new("idle_blink.png", 8, 24, false, 116),
            ["idle_mouth"] = new("idle_mouth.png", 5, 12, true, 116),
            ["idle_legacy"] = new("idle_legacy.png", 16, 8, true),
            ["mouth"] = new("mouth.png", 5, 12, true)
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
            // Only enable this renderer if every standing-family base and
            // matching mouth/blink strip is present. Any missing sprite
            // keeps the previous Satou pack fallback instead of mixing art.
            foreach (var name in new[] {
                "idle.png", "idle_blink.png", "idle_mouth.png",
                "idle_legacy.png", "blink.png", "mouth.png",
                "grin.png", "arrive.png"
            })
                if (!File.Exists(Path.Combine(folder, name))) return false;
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

    internal int StandingFps(string preset) =>
        CapriPoseFamily.For(preset).IdleFps;

    private bool? walkAvailable;

    // The original walk.png has 240px cells, so only Classic may render it.
    // Cache the availability probe: a missing optional sprite must not cause
    // filesystem checks every GUI tick.
    internal bool HasClassicWalk
    {
        get
        {
            if (!walkAvailable.HasValue)
                walkAvailable = Clips.TryGetValue("walk", out var clip) &&
                    Get("walk", clip) != null;
            return walkAvailable.Value;
        }
    }

    // Load the native 240x384 Classic leave strip lazily before starting
    // an exit. A missing/corrupt source falls back to immediate hide.
    internal bool HasClassicLeave =>
        Clips.TryGetValue("leave", out var clip) &&
        Get("leave", clip) != null;

    // Render one pose family only. The previous "idle.png" from the simple
    // Satou pack is NOT used here because its relationship to the original
    // Capri Desktop art was not verified. This method uses the source PNGs
    // imported by the user and draws the native matching mouth overlay.
    internal bool DrawStanding(Graphics g, string preset, string voicePhase,
        string reactionSource, bool blinkEnabled, long elapsedMs,
        long reactionElapsedMs, int displayHeight, int windowWidth, int windowHeight,
        int? mouthFrameOverride = null,
        CapriDockTransition.Frame? exitFrame = null,
        bool flipHorizontal = false)
    {
        if (!CapriPoseFamily.IsValid(preset)) return false;
        var selected = CapriPoseFamily.Select(preset, voicePhase,
            reactionSource, blinkEnabled, elapsedMs, reactionElapsedMs,
            mouthFrameOverride);
        string? baseKey = selected.BaseFile switch
        {
            "idle.png" => "idle",
            "idle_blink.png" => "idle_blink",
            "idle_legacy.png" => "idle_legacy",
            "blink.png" => "blink",
            "grin.png" => "grin",
            "arrive.png" => "arrive",
            _ => null
        };
        if (baseKey == null || !Clips.TryGetValue(baseKey, out var clip))
            return false;
        var baseBitmap = Get(baseKey, clip);
        if (baseBitmap == null) return false;
        float scale = displayHeight / 384f;
        int cellWidth = clip.CellWidth;
        int anchorShift = preset == CapriPoseFamily.Modern ? 11 : 0;
        int x = (int)Math.Round(windowWidth / 2f -
            (cellWidth / 2f - anchorShift) * scale);
        int y = (int)Math.Round(windowHeight - 7f - 363f * scale);
        if (selected.Bounce)
        {
            var seconds = Math.Max(0L, reactionElapsedMs) / 900f;
            y -= (int)Math.Round(5f * Math.Sin(Math.PI * Math.Min(1f, seconds)));
        }
        var dest = new Rectangle(x, y,
            Math.Max(1, (int)Math.Round(cellWidth * scale)),
            Math.Max(1, (int)Math.Round(384f * scale)));
        var baseRect = new Rectangle(selected.BaseIndex * cellWidth, 0,
            cellWidth, 384);
        g.InterpolationMode = InterpolationMode.HighQualityBicubic;
        float alpha = exitFrame?.Opacity ?? 1f;
        if (exitFrame is { Sprite: "leave.png" } leaving &&
            preset == CapriPoseFamily.Classic &&
            Clips.TryGetValue("leave", out var leaveClip) &&
            Get("leave", leaveClip) is { } leaveBitmap)
        {
            int index = Math.Clamp(leaving.Index, 0, leaveClip.Frames - 1);
            DrawOpacity(g, leaveBitmap, dest, new Rectangle(
                index * leaveClip.CellWidth, 0, leaveClip.CellWidth, 384),
                alpha, flipHorizontal);
            return true;
        }
        if (selected.BlendToIdle > 0f &&
            Clips.TryGetValue("idle_legacy", out var idleClip) &&
            Get("idle_legacy", idleClip) is { } idleBitmap)
        {
            // Reaction settles into its native idle using a 180ms crossfade.
            // Only Classic standing uses this path: same geometry/pivot.
            DrawOpacity(g, baseBitmap, dest, baseRect,
                (1f - selected.BlendToIdle) * alpha, flipHorizontal);
            int idleFrame = (int)((Math.Max(0L, elapsedMs) *
                idleClip.Fps / 1000L) % idleClip.Frames);
            DrawOpacity(g, idleBitmap, dest, new Rectangle(
                idleFrame * idleClip.CellWidth, 0, idleClip.CellWidth, 384),
                selected.BlendToIdle * alpha, flipHorizontal);
        }
        else if (alpha < 1f)
            DrawOpacity(g, baseBitmap, dest, baseRect, alpha, flipHorizontal);
        else
            DrawOpacity(g, baseBitmap, dest, baseRect, 1f, flipHorizontal);

        // Critical: overlay pixels refer to the *same* 116px/240px canvas
        // and destination, not a second body sprite with an unrelated pose.
        if (selected.MouthFile is { } mouth)
        {
            string key = mouth == "idle_mouth.png" ? "idle_mouth" : "mouth";
            if (Clips.TryGetValue(key, out var overlayClip) &&
                overlayClip.CellWidth == cellWidth)
            {
                var overlay = Get(key, overlayClip);
                if (overlay != null)
                {
                    var source = new Rectangle(selected.MouthIndex * cellWidth,
                        0, cellWidth, 384);
                    if (alpha < 1f)
                        DrawOpacity(g, overlay, dest, source, alpha, flipHorizontal);
                    else
                        DrawOpacity(g, overlay, dest, source, 1f, flipHorizontal);
                }
            }
        }
        return true;
    }

    // Same destination geometry is used for both directions: flip only the
    // selected sprite pixels, never the form/client area, dock or chat.
    // Body + blink + mouth + Classic leave are mirrored together to keep
    // all layers registered during idle and voice expression changes.
    private static void DrawOpacity(Graphics g, Bitmap image,
        Rectangle destination, Rectangle source, float opacity,
        bool flipHorizontal = false)
    {
        if (opacity <= 0f) return;
        if (opacity >= 0.999f && !flipHorizontal)
        {
            g.DrawImage(image, destination, source, GraphicsUnit.Pixel);
            return;
        }

        Point[] points = flipHorizontal
            ? new[] {
                new Point(destination.Right, destination.Top),
                new Point(destination.Left, destination.Top),
                new Point(destination.Right, destination.Bottom)
            }
            : new[] {
                new Point(destination.Left, destination.Top),
                new Point(destination.Right, destination.Top),
                new Point(destination.Left, destination.Bottom)
            };
        if (opacity >= 0.999f)
        {
            g.DrawImage(image, points, source, GraphicsUnit.Pixel);
            return;
        }

        using var attributes = new ImageAttributes();
        attributes.SetColorMatrix(new ColorMatrix {
            Matrix33 = Math.Clamp(opacity, 0f, 1f)
        }, ColorMatrixFlag.Default, ColorAdjustType.Bitmap);
        g.DrawImage(image, points, source, GraphicsUnit.Pixel, attributes);
    }

    internal bool Draw(Graphics g, string? clipName, long elapsedMs,
        int displayHeight, int windowWidth, int windowHeight,
        bool flipHorizontal = false, float opacity = 1f)
    {
        // Legacy one-off preview only. Standing Modern/Classic always uses
        // DrawStanding so an accidental generic clip cannot mix families.
        if (clipName is not ("blink" or "grin" or "arrive" or "walk") ||
            !Clips.TryGetValue(clipName, out var clip) ||
            elapsedMs < 0 || opacity <= 0f) return false;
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

        // Flip only the selected 240px walk sprite, never the entire
        // WinForms surface, subtitle, dock or unrelated Modern sprites.
        // GDI+ DrawImage maps source upper-left / upper-right / lower-left
        // into these three destination points. Reversing X mirrors safely.
        Point[] points = flipHorizontal
            ? new[] {
                new Point(dest.Right, dest.Top), new Point(dest.Left, dest.Top),
                new Point(dest.Right, dest.Bottom)
            }
            : new[] {
                new Point(dest.Left, dest.Top), new Point(dest.Right, dest.Top),
                new Point(dest.Left, dest.Bottom)
            };
        if (opacity >= 0.999f)
        {
            if (flipHorizontal)
                g.DrawImage(image, points, source, GraphicsUnit.Pixel);
            else
                g.DrawImage(image, dest, source, GraphicsUnit.Pixel);
        }
        else
        {
            using var attributes = new ImageAttributes();
            attributes.SetColorMatrix(new ColorMatrix {
                Matrix33 = Math.Clamp(opacity, 0f, 1f)
            }, ColorMatrixFlag.Default, ColorAdjustType.Bitmap);
            g.DrawImage(image, points, source, GraphicsUnit.Pixel, attributes);
        }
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
                BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(16,4)) != clip.Frames * clip.CellWidth ||
                BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(20,4)) != 384)
                return null;
            using var data = new MemoryStream(bytes, writable: false);
            using var decoded = new Bitmap(data);
            if (decoded.Width != clip.Frames * clip.CellWidth || decoded.Height != 384)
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
