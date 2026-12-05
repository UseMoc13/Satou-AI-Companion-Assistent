using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using System.Windows.Forms;

namespace Satou.Desktop;

internal static class CapriCommandPresetIconCatalog
{
    internal static readonly (string Name, string Glyph)[] BuiltIn =
    {
        ("Browser", "🌐"), ("Firefox", "🦊"), ("Screenshot", "📸"),
        ("Notepad", "📝"), ("Folder", "📁"), ("Search", "🔍"),
        ("Music", "🎵"), ("Microphone", "🎙️"), ("Calculator", "🧮"),
        ("Settings", "⚙️"), ("Window", "🪟"), ("Clean", "🧹"),
        ("Lock", "🔒"), ("Camera", "📷"), ("Play", "▶️"),
        ("Stop", "⏹️"), ("Navigation", "🧭"), ("Chat", "💬"),
        ("Notification", "🔔"), ("Tools", "🧰"), ("Home", "🏠"),
        ("Puzzle", "🧩"), ("Lightning", "⚡"), ("Desktop", "🖥️")
    };

    private const string FolderName = "capri-command-preset-icons";

    internal static bool ValidAssetPath(string? value) =>
        string.IsNullOrEmpty(value) ||
        Regex.IsMatch(value, @"\Acapri-command-preset-icons/[0-9a-f]{32}\.png\z");

    private static bool IsReparsePoint(string path) =>
        (File.Exists(path) || Directory.Exists(path)) &&
        (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0;

    private static bool TryFolder(string? root, bool create, out string folder)
    {
        folder = "";
        if (string.IsNullOrWhiteSpace(root)) return false;
        try
        {
            string workspace = Path.Combine(root, "workspace");
            string avatar = Path.Combine(workspace, "avatar");
            folder = Path.Combine(avatar, FolderName);
            if (new[] { workspace, avatar, folder }.Any(IsReparsePoint))
                return false;
            if (create) Directory.CreateDirectory(folder);
            return Directory.Exists(folder) && !IsReparsePoint(folder);
        }
        catch (Exception exception) when (exception is IOException or
            UnauthorizedAccessException or ArgumentException)
        {
            folder = "";
            return false;
        }
    }

    internal static string? Import(string? root, string sourcePath)
    {
        string extension;
        try
        {
            if (string.IsNullOrWhiteSpace(sourcePath) ||
                !File.Exists(sourcePath) || IsReparsePoint(sourcePath))
                return null;
            extension = Path.GetExtension(sourcePath).ToLowerInvariant();
            if (extension is not (".png" or ".jpg" or ".jpeg" or ".bmp" or ".gif" or ".ico"))
                return null;
        }
        catch (Exception exception) when (exception is IOException or
            UnauthorizedAccessException or ArgumentException)
        {
            return null;
        }

        string? temporary = null;
        try
        {
            var info = new FileInfo(sourcePath);
            if (info.Length is <= 0 or > 4 * 1024 * 1024) return null;
            using var input = new FileStream(sourcePath, FileMode.Open, FileAccess.Read, FileShare.Read);
            using var source = Image.FromStream(input, false, true);
            if (source.Width is < 1 or > 4096 || source.Height is < 1 or > 4096)
                return null;
            using var normalized = RenderSquare(source);
            if (!TryFolder(root, true, out string folder)) return null;

            string name = Guid.NewGuid().ToString("N") + ".png";
            string destination = Path.Combine(folder, name);
            temporary = Path.Combine(folder, "." + Guid.NewGuid().ToString("N") + ".tmp");
            normalized.Save(temporary, ImageFormat.Png);
            File.Move(temporary, destination, false);
            temporary = null;
            return FolderName + "/" + name;
        }
        catch (Exception exception) when (exception is IOException or
            UnauthorizedAccessException or ArgumentException or
            System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
        {
            return null;
        }
        finally
        {
            if (temporary != null)
            {
                try { File.Delete(temporary); }
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
            }
        }
    }

    internal static Bitmap? Load(string? root, string? relativePath)
    {
        if (!ValidAssetPath(relativePath) || string.IsNullOrEmpty(relativePath) ||
            !TryFolder(root, false, out string folder))
            return null;
        try
        {
            string file = Path.Combine(folder, Path.GetFileName(relativePath));
            if (!File.Exists(file) || IsReparsePoint(file) ||
                new FileInfo(file).Length is <= 0 or > 1024 * 1024)
                return null;
            using var stream = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.Read);
            using var source = Image.FromStream(stream, false, true);
            if (source.Width is < 1 or > 512 || source.Height is < 1 or > 512)
                return null;
            return RenderSquare(source);
        }
        catch (Exception exception) when (exception is IOException or
            UnauthorizedAccessException or ArgumentException or
            System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
        {
            return null;
        }
    }

    private static Bitmap RenderSquare(Image source)
    {
        var result = new Bitmap(128, 128, PixelFormat.Format32bppArgb);
        using var graphics = Graphics.FromImage(result);
        graphics.Clear(Color.Transparent);
        graphics.InterpolationMode = InterpolationMode.HighQualityBicubic;
        graphics.SmoothingMode = SmoothingMode.HighQuality;
        graphics.PixelOffsetMode = PixelOffsetMode.HighQuality;
        float scale = Math.Min(108f / source.Width, 108f / source.Height);
        int width = Math.Max(1, (int)Math.Round(source.Width * scale));
        int height = Math.Max(1, (int)Math.Round(source.Height * scale));
        var destination = new Rectangle((128 - width) / 2, (128 - height) / 2,
            width, height);
        graphics.DrawImage(source, destination);
        return result;
    }

    internal static void Delete(string? root, string? relativePath)
    {
        if (!ValidAssetPath(relativePath) || string.IsNullOrEmpty(relativePath) ||
            !TryFolder(root, false, out string folder)) return;
        try
        {
            string file = Path.Combine(folder, Path.GetFileName(relativePath));
            if (File.Exists(file) && !IsReparsePoint(file))
                File.Delete(file);
        }
        catch (Exception exception) when (exception is IOException or
            UnauthorizedAccessException or ArgumentException) { }
    }

    internal static void CleanupUnreferenced(string? root,
        CapriCommandPresetPreferences preferences)
    {
        if (!TryFolder(root, false, out string folder) || !preferences.Valid) return;
        var keep = new HashSet<string>(
            preferences.Slots!.Where(slot => !string.IsNullOrEmpty(slot.IconFile))
                .Select(slot => Path.GetFileName(slot.IconFile)),
            StringComparer.OrdinalIgnoreCase);
        try
        {
            foreach (string file in Directory.EnumerateFiles(folder, "*.png"))
            {
                string name = Path.GetFileName(file);
                if (!Regex.IsMatch(name, @"\A[0-9a-f]{32}\.png\z") ||
                    keep.Contains(name) || IsReparsePoint(file))
                    continue;
                try { File.Delete(file); }
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
            }
        }
        catch (Exception exception) when (exception is IOException or
            UnauthorizedAccessException or ArgumentException) { }
    }
}

internal static class CapriCommandPresetPlacement
{
    internal static Rectangle Above(Rectangle dock, Rectangle anchor,
        Rectangle avoid, Size wanted, Rectangle work, int gap = 6)
    {
        if (dock.IsEmpty || work.IsEmpty || wanted.Width < 280 ||
            wanted.Height < 144 || work.Width < 280 || gap < 0)
            return Rectangle.Empty;

        int availableHeight = dock.Top - work.Top - gap;
        if (availableHeight < 144) return Rectangle.Empty;

        int width = Math.Min(wanted.Width, work.Width);
        int height = Math.Min(wanted.Height, availableHeight);
        int y = dock.Top - height - gap;
        int centered = dock.Left + (dock.Width - width) / 2;
        int preferred = anchor.IsEmpty ? centered : anchor.Right - width;
        var candidates = new List<int>
        {
            preferred,
            avoid.IsEmpty ? centered : avoid.Right + gap,
            avoid.IsEmpty ? centered : avoid.Left - width - gap,
            centered,
            dock.Right - width,
            dock.Left,
            work.Left,
            work.Right - width
        };

        foreach (int raw in candidates.Distinct())
        {
            int x = Math.Clamp(raw, work.Left, work.Right - width);
            var bounds = new Rectangle(x, y, width, height);
            if (!work.Contains(bounds) || bounds.Bottom > dock.Top - gap ||
                (!avoid.IsEmpty && bounds.IntersectsWith(avoid)))
                continue;
            return bounds;
        }

        // On narrow monitors, use the widest clear side of the seated avatar.
        if (!avoid.IsEmpty)
        {
            int leftSpace = Math.Max(0, avoid.Left - gap - work.Left);
            int rightSpace = Math.Max(0, work.Right - avoid.Right - gap);
            int sideWidth = Math.Max(leftSpace, rightSpace);
            if (sideWidth >= 280)
            {
                width = Math.Min(width, sideWidth);
                int x = rightSpace >= leftSpace
                    ? avoid.Right + gap
                    : avoid.Left - width - gap;
                x = Math.Clamp(x, work.Left, work.Right - width);
                var bounds = new Rectangle(x, y, width, height);
                if (work.Contains(bounds) && !bounds.IntersectsWith(avoid) &&
                    bounds.Bottom <= dock.Top - gap)
                    return bounds;
            }
        }
        return Rectangle.Empty;
    }
}

internal sealed class CapriCommandPresetTile : Button
{
    private DockVisualStyle palette;
    private readonly Font glyphFont = new("Segoe UI Emoji", 20f, FontStyle.Regular);
    private readonly Font labelFont = new("Segoe UI", 8.5f, FontStyle.Bold);
    private readonly string glyph;
    private Bitmap? image;
    private readonly bool configured;

    internal CapriCommandPresetTile(string label, string icon, Bitmap? customImage,
        bool isConfigured, DockVisualStyle style)
    {
        Text = label;
        glyph = icon;
        image = customImage;
        configured = isConfigured;
        palette = style;
        FlatStyle = FlatStyle.Flat;
        FlatAppearance.BorderSize = 0;
        UseVisualStyleBackColor = false;
        BackColor = style.ButtonFill;
        ForeColor = style.Text;
        Cursor = Cursors.Hand;
        TextAlign = ContentAlignment.MiddleCenter;
        SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
            ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
    }

    internal void ApplyPalette(DockVisualStyle style)
    {
        palette = style;
        BackColor = style.ButtonFill;
        ForeColor = style.Text;
        Invalidate();
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        var graphics = e.Graphics;
        graphics.SmoothingMode = SmoothingMode.AntiAlias;
        graphics.Clear(Parent?.BackColor ?? palette.ShellBase);

        var bounds = new Rectangle(1, 1, Math.Max(1, Width - 3),
            Math.Max(1, Height - 3));
        bool hovered = ClientRectangle.Contains(PointToClient(MousePosition));
        Color fill = hovered ? palette.ButtonHover :
            configured ? palette.ButtonFill : palette.NamePlate;
        using var brush = new SolidBrush(fill);
        using var edge = new Pen(hovered ? palette.RailPrimary : palette.ButtonBorder,
            hovered ? 1.5f : 1f);
        using var path = new GraphicsPath();
        if (palette.Angular)
        {
            int cut = Math.Min(8, Math.Min(bounds.Width, bounds.Height) / 4);
            path.AddPolygon(new[]
            {
                new Point(bounds.Left + cut, bounds.Top),
                new Point(bounds.Right - cut, bounds.Top),
                new Point(bounds.Right, bounds.Top + cut),
                new Point(bounds.Right, bounds.Bottom - cut),
                new Point(bounds.Right - cut, bounds.Bottom),
                new Point(bounds.Left + cut, bounds.Bottom),
                new Point(bounds.Left, bounds.Bottom - cut),
                new Point(bounds.Left, bounds.Top + cut)
            });
        }
        else
        {
            int radius = Math.Min(9, Math.Min(bounds.Width, bounds.Height) / 3);
            path.AddArc(bounds.Left, bounds.Top, radius * 2, radius * 2, 180, 90);
            path.AddArc(bounds.Right - radius * 2, bounds.Top, radius * 2,
                radius * 2, 270, 90);
            path.AddArc(bounds.Right - radius * 2, bounds.Bottom - radius * 2,
                radius * 2, radius * 2, 0, 90);
            path.AddArc(bounds.Left, bounds.Bottom - radius * 2, radius * 2,
                radius * 2, 90, 90);
            path.CloseFigure();
        }
        graphics.FillPath(brush, path);
        graphics.DrawPath(edge, path);

        int iconSize = Math.Min(28, Math.Min(Width - 10, Height / 2 - 4));
        var iconBounds = new Rectangle((Width - iconSize) / 2, 5,
            Math.Max(1, iconSize), Math.Max(1, iconSize));
        if (image != null)
            graphics.DrawImage(image, iconBounds);
        else
            TextRenderer.DrawText(graphics, glyph, glyphFont, iconBounds,
                ForeColor, TextFormatFlags.HorizontalCenter |
                TextFormatFlags.VerticalCenter | TextFormatFlags.NoPadding);

        var labelBounds = new Rectangle(4, Height / 2 + 3,
            Math.Max(1, Width - 8), Math.Max(1, Height / 2 - 5));
        TextRenderer.DrawText(graphics, Text, labelFont, labelBounds,
            ForeColor, TextFormatFlags.HorizontalCenter |
            TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis |
            TextFormatFlags.SingleLine | TextFormatFlags.NoPrefix);
    }

    protected override void OnMouseEnter(EventArgs e)
    {
        base.OnMouseEnter(e);
        Invalidate();
    }

    protected override void OnMouseLeave(EventArgs e)
    {
        base.OnMouseLeave(e);
        Invalidate();
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            image?.Dispose();
            image = null;
            glyphFont.Dispose();
            labelFont.Dispose();
        }
        base.Dispose(disposing);
    }
}
