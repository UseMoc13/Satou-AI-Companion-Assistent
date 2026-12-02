using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;

namespace Satou.Desktop;

// Optional Capri Desktop-only animation clips, from the original artist.
// Deliberately never opens a file in CapriCore's tree. Movement is not enabled
// here; the walk strip is prepared for a later bounded movement controller.
internal sealed class CapriDesktopAnimations : IDisposable
{
    internal sealed record Clip(string File, int Frames, int Fps, bool Loop,
        int CellWidth = 240, int Columns = 0, int Rows = 1,
        int CellHeight = 384);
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
            ["idle_flipped"] = new("idle_flipped.png", 60, 24, true, 116),
            ["idle_blink"] = new("idle_blink.png", 8, 24, false, 116),
            ["idle_blink_flipped"] = new("idle_blink_flipped.png", 8, 24, false, 116),
            // Verified from user-supplied sprites.zip: 928x384 = 8 frames,
            // 116x384 each. Modern idle glitch replaces generic 240px glitch.
            ["idle_blink_glitch"] = new("idle_blink_glitch.png", 8, 12, false, 116, 8, 1),
            ["idle_blink_glitch_flipped"] = new("idle_blink_glitch_flipped.png", 8, 12, false, 116, 8, 1),
            ["idle_mouth"] = new("idle_mouth.png", 5, 12, true, 116),
            ["idle_legacy"] = new("idle_legacy.png", 16, 8, true),
            ["mouth"] = new("mouth.png", 5, 12, true),
            // Use shipped desktop assets' real grid, not Quest demo
            // metadata: desktop perch 60x(196x384) is one row,
            // laydown 60x(372x250); laydown_glitch 10x(440x250).
            ["perch"] = new("perch.png", 60, 30, true, 196, 60, 1),
            ["perch_flipped"] = new("perch_flipped.png", 60, 30, true, 196, 60, 1),
            ["perch_blink"] = new("perch_blink.png", 8, 30, false, 196),
            // Uploaded sprite pack review: _flipped strips retain the same
            // original facing; the renderer must still mirror them for left.
            ["perch_blink_flipped"] = new("perch_blink_flipped.png", 8, 30, false, 196),
            ["perch_talk"] = new("perch_talk.png", 60, 30, true, 196, 60, 1),
            ["perch_talk_flipped"] = new("perch_talk_flipped.png", 60, 30, true, 196, 60, 1),
            ["perch_arrive"] = new("perch_arrive.png", 14, 15, false, 288),
            ["perch_arrive_flipped"] = new("perch_arrive_flipped.png", 14, 15, false, 288),
            ["perch_leave"] = new("perch_leave.png", 12, 15, false, 288),
            ["perch_leave_flipped"] = new("perch_leave_flipped.png", 12, 15, false, 288),
            ["perch_glitch"] = new("perch_glitch.png", 10, 15, false, 288),
            ["perch_glitch_flipped"] = new("perch_glitch_flipped.png", 10, 15, false, 288),
            ["perch_blink_glitch"] = new("perch_blink_glitch.png", 8, 12, false, 196, 8, 1),
            ["perch_blink_glitch_flipped"] = new("perch_blink_glitch_flipped.png", 8, 12, false, 196, 8, 1),
            ["perch_music"] = new("perch_music.png", 60, 30, true, 196, 60, 1),
            ["perch_music_flipped"] = new("perch_music_flipped.png", 60, 30, true, 196, 60, 1),
            ["glitch"] = new("glitch.png", 10, 15, false),
            ["laydown"] = new("laydown.png", 60, 30, true, 372, 60, 1, 250),
            ["laydown_flipped"] = new("laydown_flipped.png", 60, 30, true, 372, 60, 1, 250),
            ["laydown_blink"] = new("laydown_blink.png", 8, 30, false, 372, 8, 1, 250),
            ["laydown_blink_flipped"] = new("laydown_blink_flipped.png", 8, 30, false, 372, 8, 1, 250),
            ["laydown_talk"] = new("laydown_talk.png", 60, 30, true, 372, 60, 1, 250),
            ["laydown_talk_flipped"] = new("laydown_talk_flipped.png", 60, 30, true, 372, 60, 1, 250),
            ["laydown_sleep"] = new("laydown_sleep.png", 60, 30, true, 372, 60, 1, 250),
            ["laydown_sleep_flipped"] = new("laydown_sleep_flipped.png", 60, 30, true, 372, 60, 1, 250),
            // Source desktop sheet: 12 frames, one row, 440x250 cells.
            // There is no laydown_arrive source strip: its last-phase
            // accent uses the separate laydown_glitch art instead.
            ["laydown_leave"] = new("laydown_leave.png", 12, 15, false, 440, 12, 1, 250),
            ["laydown_leave_flipped"] = new("laydown_leave_flipped.png", 12, 15, false, 440, 12, 1, 250),
            ["laydown_glitch"] = new("laydown_glitch.png", 10, 15, false, 440, 10, 1, 250),
            ["laydown_glitch_flipped"] = new("laydown_glitch_flipped.png", 10, 15, false, 440, 10, 1, 250),
            ["laydown_blink_glitch"] = new("laydown_blink_glitch.png", 8, 12, false, 372, 8, 1, 250),
            ["laydown_blink_glitch_flipped"] = new("laydown_blink_glitch_flipped.png", 8, 12, false, 372, 8, 1, 250),
            ["sleep"] = new("sleep.png", 16, 6, true),
            ["wake"] = new("wake.png", 13, 15, false),
            ["dance"] = new("dance.png", 16, 16, true),
            ["dangle"] = new("dangle.png", 24, 10, true, 240, 0, 0)
        };

    private readonly string folder;
    private readonly Dictionary<string, Bitmap> cache = new(StringComparer.Ordinal);
    private readonly LinkedList<string> lru = new();
    private readonly Dictionary<string, bool> presence = new(StringComparer.Ordinal);
    private readonly Dictionary<string, Rectangle> visualAlphaBounds = new(StringComparer.Ordinal);

    // Pixel-accurate hover positioning: the WinForms window is intentionally
    // sized for the largest laydown sprite, so its rectangle is NOT the body.
    // Scan frame zero only once per native pose variant; its stable silhouette
    // is preferable to chasing each blink/glitch frame with a moving toolbar.
    internal bool TryVisualScreenBounds(string clipName, int displayHeight,
        Rectangle avatarWindow, bool flipHorizontal, out Rectangle visible)
    {
        visible = Rectangle.Empty;
        if (!Clips.TryGetValue(clipName, out var clip)) return false;
        if (!visualAlphaBounds.TryGetValue(clipName, out var pixels))
        {
            if (Get(clipName, clip) is not { } image) return false;
            try
            {
                var firstFrame = new Rectangle(0, 0, clip.CellWidth, clip.CellHeight);
                using var frame = image.Clone(firstFrame, PixelFormat.Format32bppArgb);
                var data = frame.LockBits(firstFrame, ImageLockMode.ReadOnly,
                    PixelFormat.Format32bppArgb);
                try
                {
                    int stride = Math.Abs(data.Stride);
                    var raw = new byte[stride * clip.CellHeight];
                    Marshal.Copy(data.Scan0, raw, 0, raw.Length);
                    int xMin = clip.CellWidth, xMax = -1;
                    int yMin = clip.CellHeight, yMax = -1;
                    for (int y = 0; y < clip.CellHeight; y++)
                    {
                        int offset = (data.Stride < 0
                            ? clip.CellHeight - 1 - y : y) * stride;
                        for (int x = 0; x < clip.CellWidth; x++)
                        {
                            // BGRA alpha, reject transparent anti-alias noise.
                            if (raw[offset + x * 4 + 3] < 12) continue;
                            xMin = Math.Min(xMin, x);
                            xMax = Math.Max(xMax, x);
                            yMin = Math.Min(yMin, y);
                            yMax = Math.Max(yMax, y);
                        }
                    }
                    if (xMax < xMin || yMax < yMin) return false;
                    pixels = Rectangle.FromLTRB(xMin, yMin, xMax + 1, yMax + 1);
                }
                finally { frame.UnlockBits(data); }
                visualAlphaBounds[clipName] = pixels;
            }
            catch (Exception ex) when (ex is ArgumentException or
                InvalidOperationException or OutOfMemoryException or
                ExternalException)
            {
                return false;
            }
        }

        float scale = displayHeight / 384f;
        bool standing = clipName.StartsWith("idle", StringComparison.Ordinal);
        float offsetX = clipName.StartsWith("perch", StringComparison.Ordinal)
            ? 26f : 0f;
        float anchorShift = standing ? CompanionScenePolicy.ModernStandingAnchorShift : 0f;
        int artX = (int)Math.Round(avatarWindow.Width / 2f -
            (clip.CellWidth / 2f + (flipHorizontal ? -offsetX : offsetX)
            - anchorShift) * scale);
        int artY = standing
            ? CompanionScenePolicy.StandingTop(avatarWindow.Height, displayHeight)
            : CompanionScenePolicy.EventTop(clipName, avatarWindow.Height,
                displayHeight, clip.CellHeight);
        int sourceLeft = flipHorizontal
            ? clip.CellWidth - pixels.Right : pixels.Left;
        int sourceRight = flipHorizontal
            ? clip.CellWidth - pixels.Left : pixels.Right;
        int left = avatarWindow.Left + artX +
            (int)Math.Floor(sourceLeft * scale);
        int top = avatarWindow.Top + artY +
            (int)Math.Floor(pixels.Top * scale);
        int right = avatarWindow.Left + artX +
            (int)Math.Ceiling(sourceRight * scale);
        int bottom = avatarWindow.Top + artY +
            (int)Math.Ceiling(pixels.Bottom * scale);
        visible = Rectangle.FromLTRB(left, top, right, bottom);
        return visible.Width > 0 && visible.Height > 0;
    }

    internal bool HasClip(string key)
    {
        if (!Clips.TryGetValue(key, out var clip)) return false;
        if (presence.TryGetValue(key, out var exists)) return exists;
        exists = Get(key, clip) != null;
        presence[key] = exists;
        return exists;
    }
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

    // Original walk.png is 240px-wide source art. Reuse its Capri animation
    // while moving in both Desktop standing families rather than freezing
    // Modern in an idle stance for the entire walk.
    // Cache the availability probe: a missing optional sprite must not cause
    // filesystem checks every GUI tick.
    internal bool HasWalkSprite
    {
        get
        {
            if (!walkAvailable.HasValue)
            {
                walkAvailable = Clips.TryGetValue("walk", out var clip) &&
                    Get("walk", clip) != null;
                Console.Error.WriteLine(walkAvailable.Value
                    ? "[Satou Avatar] walk.png ready: 12 frames @12 FPS."
                    : "[Satou Avatar] walk.png missing/invalid; expected local 2880x384 PNG (12 x 240x384).");
            }
            return walkAvailable.Value;
        }
    }

    // Keep the compatibility alias for older smoke checks and call sites.
    internal bool HasClassicWalk => HasWalkSprite;

    // Load the native 240x384 Classic leave strip lazily before starting
    // an exit. A missing/corrupt source falls back to immediate hide.
    internal bool HasClassicLeave =>
        Clips.TryGetValue("leave", out var clip) &&
        Get("leave", clip) != null;

    // Render one pose family only. The previous "idle.png" from the simple
    // Satou pack is NOT used here because its relationship to the original
    // Capri Desktop art was not verified. This method uses the source PNGs
    // imported by the user and draws the native matching mouth overlay.
    // Stable, user-colored afterimage from the exact source sprite frame.
    // Never pauses or randomly disappears; fade and tint are settings-only.
    internal bool DrawModernShadowAura(Graphics g, long now, long elapsedMs,
        int displayHeight, int windowWidth, int windowHeight,
        bool flipHorizontal, bool floating,
        IReadOnlyList<CapriShadowLayerSettings> styles, int count)
    {
        if (!Clips.TryGetValue("idle", out var clip) ||
            Get("idle", clip) is not { } image || count <= 0) return false;
        int frame = (int)((Math.Max(0L, elapsedMs) *
            clip.Fps / 1000L) % clip.Frames);
        float scale = displayHeight / 384f;
        int x = (int)Math.Round(windowWidth / 2f -
            (clip.CellWidth / 2f - 11) * scale);
        int y = CompanionScenePolicy.StandingTop(windowHeight, displayHeight);
        var source = new Rectangle(frame * clip.CellWidth, 0, clip.CellWidth, 384);
        var dest = new Rectangle(x, y,
            Math.Max(1, (int)Math.Round(clip.CellWidth * scale)),
            Math.Max(1, (int)Math.Round(384f * scale)));
        return DrawShadowLayers(g, image, source, dest,
            flipHorizontal, now, floating, styles, count);
    }

    // Use the matching native frame for drag/perch/walk. Drag DANGLE
    // selection itself stays unchanged; the shadow is drawn behind it.
    internal bool DrawShadowForClip(Graphics g, string clipName,
        long elapsedMs, int displayHeight, int windowWidth, int windowHeight,
        bool flipHorizontal, long now, bool floating,
        IReadOnlyList<CapriShadowLayerSettings> styles, int count,
        int? holdFrame = null)
    {
        if (!Clips.TryGetValue(clipName, out var clip) ||
            elapsedMs < 0 || count <= 0) return false;
        long index = (long?)holdFrame ?? elapsedMs * clip.Fps / 1000L;
        if (holdFrame == null && !clip.Loop && index >= clip.Frames)
            return false;
        if (clip.Loop && holdFrame == null) index %= clip.Frames;
        if (index < 0 || index >= clip.Frames) return false;
        var image = Get(clipName, clip);
        if (image == null || !Layout(clip, image.Width, image.Height,
                out int columns, out _, out int cellWidth)) return false;
        float scale = displayHeight / 384f;
        float offsetX = clipName.StartsWith("perch", StringComparison.Ordinal)
            ? 26f : 0f;
        int top = CompanionScenePolicy.EventTop(clipName, windowHeight,
            displayHeight, clip.CellHeight);
        var dest = new Rectangle(
            (int)Math.Round(windowWidth / 2f -
                (cellWidth / 2f + (flipHorizontal ? -offsetX : offsetX)) * scale),
            top,
            Math.Max(1, (int)Math.Round(cellWidth * scale)),
            Math.Max(1, (int)Math.Round(clip.CellHeight * scale)));
        var source = new Rectangle((int)(index % columns) * cellWidth,
            (int)(index / columns) * clip.CellHeight, cellWidth, clip.CellHeight);
        return DrawShadowLayers(g, image, source, dest,
            flipHorizontal, now, floating, styles, count);
    }

    private static bool DrawShadowLayers(Graphics g, Bitmap sourceBitmap,
        Rectangle source, Rectangle originalDest, bool flip,
        long now, bool floating,
        IReadOnlyList<CapriShadowLayerSettings> styles, int count)
    {
        if (styles == null || count < 1 ||
            count > CapriShadowStyle.MaximumLayers ||
            styles.Count < count) return false;
        bool painted = false;
        for (int layer = count - 1; layer >= 0; layer--)
        {
            CapriShadowLayerSettings style = styles[layer];
            if (style is not { Valid: true } || style.Opacity == 0) continue;
            Point offset = CapriShadowStyle.ExactLayerOffset(
                style, now, floating, layer);
            var destination = new Rectangle(
                originalDest.X + offset.X, originalDest.Y + offset.Y,
                originalDest.Width, originalDest.Height);
            using var attributes = new ImageAttributes();
            // Source alpha remains the mask. Tint and opacity share the
            // exact matrix used by pixel-level WinForms smoke tests.
            attributes.SetColorMatrix(
                CapriShadowStyle.TintMatrix(style.Color, style.Opacity, 0),
                ColorMatrixFlag.Default, ColorAdjustType.Bitmap);
            var saved = g.Save();
            try
            {
                if (flip)
                {
                    g.TranslateTransform(destination.Left + destination.Right, 0);
                    g.ScaleTransform(-1, 1);
                }
                g.DrawImage(sourceBitmap, destination,
                    source.X, source.Y, source.Width, source.Height,
                    GraphicsUnit.Pixel, attributes);
            }
            finally { g.Restore(saved); }
            painted = true;
        }
        return painted;
    }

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
        // The supplied sprites include native Modern standing variants.
        // Resolve body and blink to their matching *_flipped artwork before
        // applying the shared GDI facing mirror (artist art is not pre-mirrored).
        if (flipHorizontal && baseKey is ("idle" or "idle_blink") &&
            HasClip(baseKey + "_flipped"))
            baseKey += "_flipped";
        if (baseKey == null || !Clips.TryGetValue(baseKey, out var clip))
            return false;
        var baseBitmap = Get(baseKey, clip);
        if (baseBitmap == null) return false;
        float scale = displayHeight / 384f;
        int cellWidth = clip.CellWidth;
        int anchorShift = preset == CapriPoseFamily.Modern
            ? CompanionScenePolicy.ModernStandingAnchorShift : 0;
        int x = (int)Math.Round(windowWidth / 2f -
            (cellWidth / 2f - anchorShift) * scale);
        int y = CompanionScenePolicy.StandingTop(windowHeight, displayHeight);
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
        // Transform the drawing surface instead of using a reversed
        // destination parallelogram. Both full-opacity and blended draws
        // now mirror identically (including standing, walk and dangle).
        GraphicsState state = g.Save();
        try
        {
            if (flipHorizontal)
            {
                g.TranslateTransform(destination.Left + destination.Right, 0);
                g.ScaleTransform(-1, 1);
            }
            if (opacity >= .999f)
            {
                g.DrawImage(image, destination, source, GraphicsUnit.Pixel);
                return;
            }
            using var attributes = new ImageAttributes();
            attributes.SetColorMatrix(new ColorMatrix {
                Matrix33 = Math.Clamp(opacity, 0f, 1f)
            }, ColorMatrixFlag.Default, ColorAdjustType.Bitmap);
            g.DrawImage(image, destination, source.X, source.Y,
                source.Width, source.Height, GraphicsUnit.Pixel, attributes);
        }
        finally { g.Restore(state); }
    }

    private static bool Layout(Clip clip, int width, int height,
        out int columns, out int rows, out int cellWidth)
    {
        columns = rows = cellWidth = 0;
        if (clip.CellHeight is < 120 or > 600 ||
            height < clip.CellHeight || height > clip.CellHeight * 4 ||
            height % clip.CellHeight != 0 ||
            width < 60 || width > 30000)
            return false;
        rows = clip.Rows <= 0 ? height / clip.CellHeight : clip.Rows;
        if (height != rows * clip.CellHeight || rows > 4) return false;
        // Original desktop releases may pack dangle as a single row,
        // while the Quest sample uses a multi-row sheet. Derive the
        // number of columns from native pixel width when unspecified.
        columns = clip.Columns > 0 ? clip.Columns :
            clip.CellWidth > 0 && width % clip.CellWidth == 0
                ? width / clip.CellWidth
                : (int)Math.Ceiling(clip.Frames / (double)rows);
        if (columns < 1 || columns > 60 || rows * columns < clip.Frames ||
            width % columns != 0)
            return false;
        cellWidth = width / columns;
        return cellWidth >= 64 && cellWidth <= 500 &&
            (clip.CellWidth == 0 || cellWidth == clip.CellWidth);
    }

    // User-provided local sprite sheets only. The renderer validates their
    // PNG header/grid and loads nothing from the network. In particular,
    // multi-row perch/laydown/dangle sheets are not read as a single row.
    internal bool Draw(Graphics g, string? clipName, long elapsedMs,
        int displayHeight, int windowWidth, int windowHeight,
        bool flipHorizontal = false, float opacity = 1f,
        int? holdFrame = null, int baselineShiftPx = 0)
    {
        if (clipName == null || !Clips.TryGetValue(clipName, out var clip) ||
            elapsedMs < 0 || opacity <= 0f) return false;
        long index = (long?)holdFrame ?? (elapsedMs * clip.Fps / 1000L);
        if (holdFrame == null && !clip.Loop && index >= clip.Frames)
            return false;
        if (clip.Loop && holdFrame == null) index %= clip.Frames;
        if (index < 0 || index >= clip.Frames) return false;
        var image = Get(clipName, clip);
        if (image == null ||
            !Layout(clip, image.Width, image.Height,
                out int columns, out _, out int cellWidth))
            return false;

        float scale = displayHeight / 384f;
        // Exactly one global scale, including the native 250px laydown art.
        float artScale = scale;
        float offsetX = clipName.StartsWith("perch", StringComparison.Ordinal)
            ? 26f : 0f;
        // Register the 116px idle glitch on the same artist pivot as idle.
        float standingAnchorX = CompanionScenePolicy.IdleGlitchAnchorShift(clipName);
        // The bottom pixel stays inside the form; the form itself may
        // hang below the screen on a taskbar, as in the original Capri.
        int top = CompanionScenePolicy.EventTop(clipName, windowHeight,
            displayHeight, clip.CellHeight);
        var dest = new Rectangle(
            (int)Math.Round(windowWidth / 2f -
                (cellWidth / 2f + (flipHorizontal ? -offsetX : offsetX)
                 - standingAnchorX) * artScale),
            top,
            Math.Max(1, (int)Math.Round(cellWidth * artScale)),
            Math.Max(1, (int)Math.Round(clip.CellHeight * artScale)));
        var source = new Rectangle((int)(index % columns) * cellWidth,
            (int)(index / columns) * clip.CellHeight,
            cellWidth, clip.CellHeight);
        g.InterpolationMode = InterpolationMode.HighQualityBicubic;
        DrawOpacity(g, image, dest, source, opacity, flipHorizontal);
        return true;
    }

    // Settings-only detached native frame. Reuse the bounded, local sprite
    // loader, but never expose or modify its cached sheet.
    internal Bitmap? CalibrationFrame(int pose,bool mirror,int frame)
    {
        if (!CapriBodyCalibrationPolicy.TryClip(pose,mirror,frame,out var key,out var size) ||
            !Clips.TryGetValue(key,out var clip) || Get(key,clip) is not { } sheet ||
            !Layout(clip,sheet.Width,sheet.Height,out int columns,out _,out int cellWidth) ||
            size.Width!=cellWidth || size.Height!=clip.CellHeight) return null;
        Bitmap? result=null;
        try
        {
            result=sheet.Clone(new Rectangle(frame%columns*cellWidth,frame/columns*clip.CellHeight,
                cellWidth,clip.CellHeight),PixelFormat.Format32bppArgb);
            if(mirror) result.RotateFlip(RotateFlipType.RotateNoneFlipX);
            return result;
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
            ExternalException or OutOfMemoryException)
        { result?.Dispose(); return null; }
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
                !Layout(clip,
                    BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(16,4)),
                    BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(20,4)),
                    out _, out _, out _))
                return null;
            using var data = new MemoryStream(bytes, writable: false);
            using var decoded = new Bitmap(data);
            if (!Layout(clip, decoded.Width, decoded.Height,
                    out _, out _, out _))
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
