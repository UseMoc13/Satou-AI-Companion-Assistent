using System;
using System.Buffers.Binary;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;

namespace Satou.Desktop;

// Uses only the optional, local disapires.png spritesheet behind Capri.
// Nothing is downloaded, generated on disk, or required for older packs.
internal static class CapriTeleportFxPolicy
{
    internal const int AfterglowMs = 480;

    internal static int Frame(int frames, float progress, bool reversed)
    {
        if (frames < 1) return 0;
        int index = Math.Clamp((int)(Math.Clamp(progress, 0f, 1f) * frames),
            0, frames - 1);
        return reversed ? frames - 1 - index : index;
    }

    // Optional calibration for artist-specific sheets where the native
    // frame grid cannot be inferred from dimensions. Example: "8x1".
    // Invalid values fall back to Auto; never allow out-of-bounds crops.
    internal static (int Columns, int Rows) ChooseGrid(int width, int height,
        string? overrideGrid)
    {
        if (!string.IsNullOrWhiteSpace(overrideGrid))
        {
            string[] parts = overrideGrid.Trim().ToLowerInvariant()
                .Split('x', StringSplitOptions.TrimEntries);
            if (parts.Length == 2 &&
                int.TryParse(parts[0], out int columns) &&
                int.TryParse(parts[1], out int rows) &&
                columns is >= 1 and <= 60 && rows is >= 1 and <= 12 &&
                columns * rows is >= 2 and <= 120 &&
                width % columns == 0 && height % rows == 0 &&
                width / columns is >= 16 and <= 4096 &&
                height / rows is >= 16 and <= 4096)
                return (columns, rows);
        }
        return GuessGrid(width, height);
    }

    internal static (int Columns, int Rows) GuessGrid(int width, int height)
    {
        if (width <= 0 || height <= 0) return (0, 0);
        // The original artist may ship 384px-high horizontal strips.
        if (height == 384)
        {
            foreach (int cell in new[] { 240, 288, 196, 116 })
                if (width % cell == 0 && width / cell is >= 2 and <= 60)
                    return (width / cell, 1);
        }
        // Also support artist strips whose native frames stack vertically.
        if (height % 384 == 0 && height / 384 is >= 2 and <= 12 &&
            width is 116 or 196 or 240 or 288)
            return (1, height / 384);
        // Other artist sheets can have square frames packed as a strip,
        // not only the Capri standing-family 384px source cell height.
        if (height is >= 64 and <= 800 && width % height == 0 &&
            width / height is >= 2 and <= 60)
            return (width / height, 1);
        if (width is >= 64 and <= 800 && height % width == 0 &&
            height / width is >= 2 and <= 12)
            return (1, height / width);
        // User-supplied disapires.png was inspected at 1448x1086:
        // 4 columns x 3 rows, each frame exactly 362x362 pixels.
        // Also recognize other genuinely square-tiled 4x3 sprite sheets.
        // A 1920x1080 screenshot is NOT 4x3 equal-square cells.
        if (width % 4 == 0 && height % 3 == 0 &&
            width / 4 == height / 3 && width / 4 is >= 64 and <= 800)
            return (4, 3);
        // Never draw an entire unknown sheet as one giant frame. The
        // owner can provide an explicit COLSxROWS override after checking
        // image dimensions; unknown layouts are skipped safely.
        return (0, 0);
    }
}

internal sealed class CapriTeleportEffects : IDisposable
{
    private sealed class Artwork : IDisposable
    {
        internal readonly Bitmap Bitmap;
        internal readonly int Columns;
        internal readonly int Rows;
        internal int Count => Columns * Rows;
        internal int CellWidth => Bitmap.Width / Columns;
        internal int CellHeight => Bitmap.Height / Rows;

        internal Artwork(Bitmap bitmap, int columns, int rows)
        {
            Bitmap = bitmap;
            Columns = columns;
            Rows = rows;
        }

        internal Rectangle Cell(int index)
        {
            index = Math.Clamp(index, 0, Count - 1);
            return new Rectangle(index % Columns * CellWidth,
                index / Columns * CellHeight, CellWidth, CellHeight);
        }

        public void Dispose() => Bitmap.Dispose();
    }

    private readonly Artwork? disappears;
    internal bool Available => disappears != null;
    internal bool HasDisappears => disappears != null;
    internal int DisapiresFrameCount => disappears?.Count ?? 0;

    private CapriTeleportEffects(Artwork disappears)
    {
        this.disappears = disappears;
    }

    // The two-argument overload stays compatible with all existing
    // avatar callers. The diagnostic overload tells QA WHY a local file
    // could not be used instead of silently reducing its frame count to 0.
    internal static bool TryOpen(string projectRoot,
        out CapriTeleportEffects? effect) =>
        TryOpen(projectRoot, out effect, out _);

    internal static bool TryOpen(string projectRoot,
        out CapriTeleportEffects? effect, out string diagnostic)
    {
        effect = null;
        diagnostic = "not inspected";
        try
        {
            var baseDir = Path.Combine(projectRoot, "workspace", "avatar",
                "packs", "capri-desktop", "third_party", "capri-desktop", "assets");
            if (LinkedDirectory(baseDir))
            {
                diagnostic = "asset parent uses a linked/reparse directory";
                return false;
            }
            // Artist's exact spelling; not 'disappears.png'.
            var disappears = Open(Path.Combine(baseDir, "other", "disapires.png"),
                Environment.GetEnvironmentVariable("SATOU_CAPRI_DISAPIRES_GRID"),
                out string disappearsResult);
            diagnostic = "disapires.png: " + disappearsResult;
            if (disappears == null) return false;
            effect = new CapriTeleportEffects(disappears);
            return true;
        }
        catch (Exception ex) when (ex is ArgumentException or IOException or
                                   UnauthorizedAccessException or OutOfMemoryException)
        {
            effect?.Dispose();
            effect = null;
            diagnostic = "top-level load failure: " + ex.GetType().Name;
            return false;
        }
    }

    private static bool LinkedDirectory(string path)
    {
        for (DirectoryInfo? node = new DirectoryInfo(Path.GetFullPath(path));
             node != null; node = node.Parent)
            if (node.Exists &&
                (node.Attributes & FileAttributes.ReparsePoint) != 0)
                return true;
        return false;
    }

    private static Artwork? Open(string path, string? layout,
        out string diagnostic)
    {
        diagnostic = "not checked";
        string dims = "";
        try
        {
            // Reject junctions/symlinks in sprites/ and other/ as well.
            if (LinkedDirectory(Path.GetDirectoryName(path)!))
            {
                diagnostic = "blocked linked/reparse directory";
                return null;
            }
            var file = new FileInfo(path);
            if (!file.Exists)
            {
                diagnostic = "MISSING";
                return null;
            }
            if ((file.Attributes & FileAttributes.ReparsePoint) != 0)
            {
                diagnostic = "blocked linked/reparse file";
                return null;
            }
            if (file.Length is < 33 or > 12_000_000)
            {
                diagnostic = "invalid file size (" + file.Length + " bytes)";
                return null;
            }
            byte[] bytes = File.ReadAllBytes(path);
            if (bytes.Length < 33 || !bytes.AsSpan(0, 8).SequenceEqual(
                    new byte[] { 137, 80, 78, 71, 13, 10, 26, 10 }))
            {
                diagnostic = "invalid PNG signature";
                return null;
            }
            int w = BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(16, 4));
            int h = BinaryPrimitives.ReadInt32BigEndian(bytes.AsSpan(20, 4));
            dims = w + "x" + h;
            if (w is < 16 or > 16000 || h is < 16 or > 16000 ||
                (long)w * h > 35_000_000)
            {
                diagnostic = dims + " rejected PNG pixel dimensions";
                return null;
            }
            var (columns, rows) = CapriTeleportFxPolicy.ChooseGrid(w, h, layout);
            if (columns < 1 || rows < 1 || columns * rows < 2)
            {
                diagnostic = dims + " unknown frame grid" +
                    (string.IsNullOrEmpty(layout) ? "" : " (override '" +
                        layout + "' rejected)");
                return null;
            }
            using var stream = new MemoryStream(bytes, writable: false);
            using var decoded = new Bitmap(stream);
            if (decoded.Width != w || decoded.Height != h)
            {
                diagnostic = dims + " GDI+ size mismatch";
                return null;
            }
            var bitmap = new Bitmap(decoded);
            // A black background on legacy energy PNGs is not an opaque
            // rectangle in the avatar. Preserve existing alpha if present.
            Color corner = bitmap.GetPixel(0, 0);
            if (corner.A == 255 && corner.R == 0 &&
                corner.G == 0 && corner.B == 0)
                bitmap.MakeTransparent(Color.Black);
            diagnostic = dims + " grid=" + columns + "x" + rows +
                " frames=" + (columns * rows) + " OK";
            return new Artwork(bitmap, columns, rows);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
                                   or ArgumentException or OutOfMemoryException
                                   or System.Runtime.InteropServices.ExternalException)
        {
            diagnostic = (dims.Length == 0 ? "" : dims + " ") +
                "load failure: " + ex.GetType().Name;
            return null; // malformed optional artwork never stops voice/GUI
        }
    }

    // Draw behind the normal Capri pose, never replace or obscure the
    // native idle/perch/blink sprite. disapires.png is sliced by grid.
    internal void DrawTransitionBack(Graphics g, float progress, bool entering,
        int displayHeight, int windowWidth, int windowHeight)
    {
        if (!Available) return;
        progress = Math.Clamp(progress, 0f, 1f);
        float intensity = .35f + .65f * MathF.Sin(MathF.PI * progress);
        DrawEnergy(g, progress, displayHeight, windowWidth, windowHeight,
            intensity * .78f);
        if (disappears != null)
            DrawArt(g, disappears, CapriTeleportFxPolicy.Frame(disappears.Count,
                    progress, reversed: entering),
                displayHeight, windowWidth, windowHeight,
                intensity * .85f, 1.2f);
    }

    // The remaining disapires energy stays BEHIND the normal sprite.
    internal void DrawAfterglowBack(Graphics g, long elapsedMs,
        int displayHeight, int windowWidth, int windowHeight)
    {
        if (!Available || elapsedMs < 0 ||
            elapsedMs >= CapriTeleportFxPolicy.AfterglowMs) return;
        float t = elapsedMs / (float)CapriTeleportFxPolicy.AfterglowMs;
        float fade = 1f - t;
        DrawEnergy(g, t, displayHeight, windowWidth, windowHeight,
            .36f * fade);
        if (disappears != null)
            DrawArt(g, disappears, CapriTeleportFxPolicy.Frame(
                    disappears.Count, t, reversed: true),
                displayHeight, windowWidth, windowHeight,
                .23f * fade, 1.17f);
    }

    private static void DrawArt(Graphics g, Artwork art, int index,
        int displayHeight, int windowWidth, int windowHeight,
        float opacity, float scaleMultiplier)
    {
        if (opacity <= .001f) return;
        Rectangle src = art.Cell(index);
        float scale = Math.Min(displayHeight * scaleMultiplier /
            Math.Max(1f, src.Height), windowWidth * 1.3f /
            Math.Max(1f, src.Width));
        int width = Math.Max(1, (int)MathF.Round(src.Width * scale));
        int height = Math.Max(1, (int)MathF.Round(src.Height * scale));
        var dest = new Rectangle((windowWidth - width) / 2,
            windowHeight - height - 7, width, height);
        var saved = g.Save();
        try
        {
            g.InterpolationMode = InterpolationMode.HighQualityBicubic;
            using var attributes = new ImageAttributes();
            attributes.SetColorMatrix(new ColorMatrix {
                Matrix33 = Math.Clamp(opacity, 0f, 1f)
            }, ColorMatrixFlag.Default, ColorAdjustType.Bitmap);
            g.DrawImage(art.Bitmap, dest, src.X, src.Y, src.Width,
                src.Height, GraphicsUnit.Pixel, attributes);
        }
        finally { g.Restore(saved); }
    }

    private static void DrawEnergy(Graphics g, float progress,
        int displayHeight, int windowWidth, int windowHeight, float opacity)
    {
        if (opacity <= .001f) return;
        float cx = windowWidth * .5f;
        float cy = windowHeight - displayHeight * .49f - 7;
        float span = displayHeight * (.36f + .22f * MathF.Sin(progress * MathF.PI));
        var state = g.Save();
        try
        {
            g.SmoothingMode = SmoothingMode.AntiAlias;
            for (int i = 0; i < 5; i++)
            {
                float wave = progress * 6.28318f + i * 1.31f;
                float sign = i % 2 == 0 ? -1 : 1;
                float displacement = MathF.Sin(wave) * span * .38f;
                var color = i == 3 ? Color.Lime : Color.FromArgb(255, 0, 84);
                using var pen = new Pen(Color.FromArgb(
                    Math.Clamp((int)(opacity * 255), 0, 255), color),
                    Math.Max(1.4f, displayHeight * (.013f + i * .002f)));
                pen.StartCap = LineCap.Round;
                pen.EndCap = LineCap.Triangle;
                g.DrawBezier(pen,
                    new PointF(cx + sign * span * .82f, cy - span + displacement),
                    new PointF(cx - sign * span * .48f, cy - span * .29f),
                    new PointF(cx + sign * span * .23f, cy + span * .33f),
                    new PointF(cx - sign * span * .90f, cy + span - displacement));
            }
        }
        finally { g.Restore(state); }
    }

    public void Dispose() => disappears?.Dispose();
}
