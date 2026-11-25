using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

// Capri-only, non-activating actions. The chrome intentionally reuses the
// active Capri dock's palette rather than inventing a second blue UI theme.
// Chat, All and Mic remain routed through AvatarForm's trusted handlers.
internal sealed class CapriHoverBar : Form
{
    private readonly DockVisualStyle palette;
    private readonly ToolTip hints = new() { InitialDelay = 450, AutoPopDelay = 3000 };
    protected override bool ShowWithoutActivation => true;

    internal CapriHoverBar(Action openChat, Action openAllChat,
        Action microphone, string dockTheme = "capricorn")
    {
        palette = DockVisualStyle.ForTheme(
            dockTheme is "capricorn" or "cyberchip" ? dockTheme : "capricorn");
        Text = "Capri Night City Quick Actions";
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        TopMost = true;
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(184, 42);
        BackColor = palette.ShellBase;
        Padding = new Padding(11, 8, 11, 7);
        SetStyle(ControlStyles.AllPaintingInWmPaint |
            ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer |
            ControlStyles.ResizeRedraw, true);

        var row = new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = 3, RowCount = 1,
            BackColor = palette.ShellBase, Margin = Padding.Empty,
            Padding = Padding.Empty
        };
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 35));
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 32));
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 33));
        row.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        Controls.Add(row);
        Add(row, 0, "◌", "Chat", openChat, "Buka chat");
        Add(row, 1, "≡", "All", openAllChat, "Tampilkan semua chat");
        Add(row, 2, "●", "Mic", microphone, "Panduan F9 untuk mikrofon");
        Resize += (_, _) => SetChromeRegion();
        SetChromeRegion();
    }

    private void Add(TableLayoutPanel row, int column, string glyph,
        string label, Action action, string hint)
    {
        var button = new NightActionButton(palette, glyph, label) {
            Dock = DockStyle.Fill, Cursor = Cursors.Hand, TabStop = false,
            Margin = new Padding(2, 0, 2, 0),
            AccessibleName = hint,
        };
        button.Click += (_, _) => action();
        hints.SetToolTip(button, hint);
        row.Controls.Add(button, column, 0);
    }

    private static GraphicsPath Chamfer(Rectangle rect, int cut)
    {
        int left = rect.Left, top = rect.Top, right = rect.Right, bottom = rect.Bottom;
        cut = Math.Min(cut, Math.Min(rect.Width, rect.Height) / 3);
        var path = new GraphicsPath();
        path.AddPolygon(new[] {
            new Point(left + cut, top), new Point(right - cut, top),
            new Point(right, top + cut), new Point(right, bottom - cut),
            new Point(right - cut, bottom), new Point(left + cut, bottom),
            new Point(left, bottom - cut), new Point(left, top + cut),
        });
        return path;
    }

    private void SetChromeRegion()
    {
        if (Width < 4 || Height < 4) return;
        using var path = Chamfer(new Rectangle(0, 0, Width, Height), 10);
        var old = Region;
        Region = new Region(path);
        old?.Dispose();
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        var full = new Rectangle(0, 0, Width - 1, Height - 1);
        using (var shell = Chamfer(full, 10))
        using (var fill = new LinearGradientBrush(full,
            palette.ShellShade, palette.ShellBase, LinearGradientMode.Vertical))
        using (var outline = new Pen(palette.Border, 1f))
        {
            e.Graphics.FillPath(fill, shell);
            e.Graphics.DrawPath(outline, shell);
        }
        // The narrow chromatic rails and contact marks match the Capri dock.
        using var rail = new Pen(palette.RailPrimary, 2);
        using var secondary = new Pen(palette.RailSecondary, 1);
        e.Graphics.DrawLine(rail, 12, 3, Width - 13, 3);
        e.Graphics.DrawLine(secondary, 10, Height - 4, Width - 11, Height - 4);
        using var contact = new SolidBrush(palette.ContactMetal);
        e.Graphics.FillRectangle(contact, 6, 17, 2, 3);
        e.Graphics.FillRectangle(contact, 6, 23, 2, 3);
        e.Graphics.FillRectangle(contact, Width - 8, 17, 2, 3);
    }

    public void Follow(Rectangle avatar, Rectangle workingArea)
    {
        var next = CapriChatPlacement.Hover(avatar, Size, workingArea);
        if (Location != next) Location = next;
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing) hints.Dispose();
        base.Dispose(disposing);
    }

    private sealed class NightActionButton : Button
    {
        private readonly DockVisualStyle palette;
        private readonly string glyph;
        private readonly string caption;
        private bool hovered;
        private readonly Font captionFont = new("Segoe UI", 8f, FontStyle.Bold);
        private readonly Font glyphFont = new("Segoe UI Symbol", 9f);

        internal NightActionButton(DockVisualStyle style, string icon, string text)
        {
            palette = style;
            glyph = icon;
            caption = text;
            FlatStyle = FlatStyle.Flat;
            FlatAppearance.BorderSize = 0;
            UseVisualStyleBackColor = false;
            BackColor = style.ButtonFill;
            ForeColor = style.Text;
            SetStyle(ControlStyles.AllPaintingInWmPaint |
                ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer, true);
        }

        protected override void OnMouseEnter(EventArgs e)
        {
            hovered = true;
            Invalidate();
            base.OnMouseEnter(e);
        }

        protected override void OnMouseLeave(EventArgs e)
        {
            hovered = false;
            Invalidate();
            base.OnMouseLeave(e);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            var area = new Rectangle(0, 0, Math.Max(1, Width - 1),
                Math.Max(1, Height - 1));
            using var path = Chamfer(area, 5);
            using var brush = new SolidBrush(hovered
                ? palette.ButtonHover : palette.ButtonFill);
            using var border = new Pen(palette.ButtonBorder, 1);
            e.Graphics.FillPath(brush, path);
            e.Graphics.DrawPath(border, path);
            using var bright = new SolidBrush(hovered
                ? palette.RailPrimary : palette.Text);
            using var format = new StringFormat {
                Alignment = StringAlignment.Center,
                LineAlignment = StringAlignment.Center,
                Trimming = StringTrimming.EllipsisCharacter
            };
            using var faint = new SolidBrush(palette.RailPrimary);
            e.Graphics.FillRectangle(faint, 6, 4, Math.Max(4, Width - 12), 1);
            int glyphWidth = 13;
            var center = new Rectangle(2, 2, Width - 4, Height - 4);
            var iconRect = new Rectangle(center.Left + 3, center.Top,
                glyphWidth, center.Height);
            var textRect = new Rectangle(iconRect.Right, center.Top,
                Math.Max(1, center.Right - iconRect.Right - 2), center.Height);
            e.Graphics.DrawString(glyph, glyphFont, bright, iconRect, format);
            e.Graphics.DrawString(caption, captionFont, bright, textRect, format);
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing) { captionFont.Dispose(); glyphFont.Dispose(); }
            base.Dispose(disposing);
        }
    }
}
