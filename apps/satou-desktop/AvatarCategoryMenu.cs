using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

// A category entry describes navigation, never tool authorization.
internal sealed record AvatarCategoryItem(
    string Section, string Title, string Description, Action? Execute,
    Func<bool>? CanExecute = null, Func<bool>? IsChecked = null, bool KeepOpen = false)
{
    internal bool Available => Execute != null && (CanExecute?.Invoke() ?? true);
}

/// <summary>
/// UI-R2 menu box shared by every radial category. It is a presentation
/// layer only: commands still use existing avatar or Python permission paths.
/// </summary>
internal sealed class AvatarCategoryMenu : Form
{
    private static readonly Color Shell = Color.FromArgb(24, 27, 36);
    private static readonly Color Header = Color.FromArgb(31, 36, 49);
    private static readonly Color Ink = Color.FromArgb(237, 242, 250);
    private static readonly Color Muted = Color.FromArgb(163, 175, 195);
    private static readonly Color Accent = Color.FromArgb(99, 150, 230);

    private readonly int scalePx;
    private readonly List<(MenuRow Row, AvatarCategoryItem Item)> rows = new();

    internal AvatarCategoryMenu(AvatarRadialCategory category, Point anchor, int sourceDpi,
        IReadOnlyList<AvatarCategoryItem> items)
    {
        var ratio = Math.Clamp(sourceDpi / 96f, .75f, 2.0f);
        scalePx = Math.Max(1, (int)Math.Round(12 * ratio));
        int P(float value) => Math.Max(1, (int)Math.Round(value * ratio));

        var work = Screen.FromPoint(anchor).WorkingArea;
        int width = Math.Min(P(396), Math.Max(P(180), work.Width - P(16)));
        int groupCount = 0;
        string? previousGroup = null;
        foreach (var item in items)
            if (item.Section != previousGroup)
            {
                groupCount++;
                previousGroup = item.Section;
            }
        int desiredHeight = P(88) + items.Count * P(58) + groupCount * P(30) + P(22);
        int height = Math.Min(Math.Max(P(236), desiredHeight), Math.Max(P(140), work.Height - P(20)));

        Text = "Satou · " + category;
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        AutoScaleMode = AutoScaleMode.None;
        TopMost = true;
        KeyPreview = true;
        BackColor = Shell;
        ForeColor = Ink;
        Size = new Size(width, height);
        Location = AvatarCategoryLayout.Clamp(
            new Point(anchor.X - P(24), anchor.Y + P(14)),
            Size, work, P(8));

        var (title, subtitle, glyph) = CategoryLabel(category);
        var heading = new Panel {
            Dock = DockStyle.Top, Height = P(80), BackColor = Header
        };
        heading.Controls.Add(new Label {
            Text = glyph, ForeColor = Accent,
            Font = new Font("Segoe UI Symbol", P(21), FontStyle.Bold, GraphicsUnit.Pixel),
            TextAlign = ContentAlignment.MiddleCenter,
            Bounds = new Rectangle(P(12), P(14), P(42), P(42))
        });
        heading.Controls.Add(new Label {
            Text = title, ForeColor = Ink,
            Font = new Font("Segoe UI", P(16), FontStyle.Bold, GraphicsUnit.Pixel),
            Location = new Point(P(58), P(13)),
            Size = new Size(Math.Max(65, width - P(115)), P(26)),
            AutoEllipsis = true
        });
        heading.Controls.Add(new Label {
            Text = subtitle, ForeColor = Muted,
            Font = new Font("Segoe UI", P(10), FontStyle.Regular, GraphicsUnit.Pixel),
            Location = new Point(P(59), P(43)),
            Size = new Size(Math.Max(65, width - P(94)), P(25)),
            AutoEllipsis = true
        });
        var close = new Button {
            Text = "×", AccessibleName = "Tutup menu kategori",
            Width = P(32), Height = P(30), Left = width - P(42), Top = P(11),
            FlatStyle = FlatStyle.Flat, TabStop = true,
            BackColor = Header, ForeColor = Ink,
            Font = new Font("Segoe UI", P(17), FontStyle.Regular, GraphicsUnit.Pixel)
        };
        close.FlatAppearance.BorderSize = 0;
        close.Click += (_, _) => Close();
        heading.Controls.Add(close);

        var body = new FlowLayoutPanel {
            Dock = DockStyle.Fill, FlowDirection = FlowDirection.TopDown,
            WrapContents = false, AutoScroll = true, BackColor = Shell,
            Padding = new Padding(P(10), P(6), P(8), P(12))
        };
        int rowWidth = Math.Max(P(145), width - P(34));
        int index = 0;
        previousGroup = null;
        foreach (var item in items)
        {
            if (item.Section != previousGroup)
            {
                previousGroup = item.Section;
                body.Controls.Add(new Label {
                    Text = item.Section.ToUpperInvariant(),
                    AccessibleName = item.Section,
                    Width = rowWidth, Height = P(29),
                    TextAlign = ContentAlignment.BottomLeft,
                    ForeColor = Accent,
                    Font = new Font("Segoe UI", P(10), FontStyle.Bold, GraphicsUnit.Pixel),
                    Margin = new Padding(P(3), P(2), 0, 0)
                });
            }
            var row = new MenuRow(item, ratio) {
                Width = rowWidth, Height = P(54),
                Margin = new Padding(0, P(2), 0, P(2)),
                TabIndex = index++
            };
            row.Click += (_, _) => Execute(item);
            rows.Add((row, item));
            body.Controls.Add(row);
        }

        Controls.Add(body);
        Controls.Add(heading);
        heading.BringToFront();
        Deactivate += (_, _) => { if (!IsDisposed) Close(); };
        Shown += (_, _) => RefreshAvailability();
    }

    internal static (string Title, string Subtitle, string Glyph) CategoryLabel(
        AvatarRadialCategory category) => category switch
    {
        AvatarRadialCategory.Pose => ("Pose & Gerakan", "Atur pose dan perilaku avatar", "✦"),
        AvatarRadialCategory.Tools => ("Assistant Tools", "Aksi berjalan melalui izin backend", "⚒"),
        AvatarRadialCategory.Productivity => ("Productivity", "Jadwal, catatan, dan tugas lokal", "▣"),
        AvatarRadialCategory.ChatVoice => ("Chat & Voice", "Berinteraksi dengan Satou atau Capri", "◉"),
        AvatarRadialCategory.Character => ("Character", "Identitas dan sesi companion", "★"),
        _ => ("Settings", "Pengaturan desktop companion", "⚙")
    };

    private void Execute(AvatarCategoryItem item)
    {
        // Check again at click time: character switch / voice / tool state
        // may have changed since the menu opened.
        if (!item.Available) { RefreshAvailability(); return; }
        if (!item.KeepOpen) Close();
        item.Execute?.Invoke();
        if (item.KeepOpen && !IsDisposed) RefreshAvailability();
    }

    private void RefreshAvailability()
    {
        foreach (var (row, item) in rows)
        {
            row.Enabled = item.Available;
            row.Invalidate();
        }
    }

    protected override bool ProcessCmdKey(ref Message msg, Keys keyData)
    {
        if (keyData == Keys.Escape) { Close(); return true; }
        return base.ProcessCmdKey(ref msg, keyData);
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        using var pen = new Pen(Color.FromArgb(91, 104, 130), 1f);
        var bounds = ClientRectangle;
        bounds.Width--; bounds.Height--;
        e.Graphics.DrawRectangle(pen, bounds);
    }

    private sealed class MenuRow : Button
    {
        private readonly AvatarCategoryItem item;
        private readonly float scale;

        internal MenuRow(AvatarCategoryItem item, float scale)
        {
            this.item = item;
            this.scale = scale;
            Text = item.Title;
            AccessibleName = item.Title;
            AccessibleDescription = item.Description;
            FlatStyle = FlatStyle.Flat;
            UseVisualStyleBackColor = false;
            Cursor = Cursors.Hand;
            TabStop = true;
            FlatAppearance.BorderSize = 0;
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                     ControlStyles.OptimizedDoubleBuffer, true);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            bool over = ClientRectangle.Contains(PointToClient(Control.MousePosition)) || Focused;
            var background = !Enabled ? Color.FromArgb(32, 34, 42) :
                over ? Color.FromArgb(55, 76, 113) : Color.FromArgb(37, 43, 57);
            using var fill = new SolidBrush(background);
            g.FillRectangle(fill, ClientRectangle);
            if (Enabled && over)
            {
                using var side = new SolidBrush(Accent);
                g.FillRectangle(side, 0, 0, Math.Max(2, (int)(3 * scale)), Height);
            }
            using var titleFont = new Font("Segoe UI", Math.Max(10f, 13 * scale),
                FontStyle.Bold, GraphicsUnit.Pixel);
            using var detailFont = new Font("Segoe UI", Math.Max(9f, 10.5f * scale),
                FontStyle.Regular, GraphicsUnit.Pixel);
            int left = Math.Max(10, (int)(13 * scale));
            int right = Math.Max(13, (int)(24 * scale));
            var titleRect = new Rectangle(left, Math.Max(3, (int)(7 * scale)),
                Math.Max(10, Width - left - right), Math.Max(14, (int)(21 * scale)));
            var detailRect = new Rectangle(left, Math.Max(22, (int)(29 * scale)),
                Math.Max(10, Width - left - right), Math.Max(12, (int)(18 * scale)));
            var fg = Enabled ? Ink : Color.FromArgb(119, 126, 142);
            var hint = Enabled ? Muted : Color.FromArgb(96, 103, 119);
            var flags = TextFormatFlags.Left | TextFormatFlags.VerticalCenter |
                TextFormatFlags.SingleLine | TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix;
            TextRenderer.DrawText(g, item.Title, titleFont, titleRect, fg, flags);
            TextRenderer.DrawText(g, item.Description, detailFont, detailRect, hint, flags);
            if (item.IsChecked != null)
            {
                string check = item.IsChecked() ? "✓" : "○";
                using var checkFont = new Font("Segoe UI Symbol", Math.Max(11f, 16 * scale),
                    FontStyle.Bold, GraphicsUnit.Pixel);
                TextRenderer.DrawText(g, check, checkFont,
                    new Rectangle(Width - right, 0, right, Height),
                    Enabled ? Accent : hint,
                    TextFormatFlags.VerticalCenter | TextFormatFlags.HorizontalCenter);
            }
            if (Focused && Enabled)
            {
                using var outline = new Pen(Accent, 1f);
                g.DrawRectangle(outline, 1, 1, Width - 3, Height - 3);
            }
        }
    }
}

internal static class AvatarCategoryLayout
{
    internal static Point Clamp(Point desired, Size size, Rectangle work, int padding)
    {
        int maxX = Math.Max(work.Left, work.Right - size.Width - padding);
        int maxY = Math.Max(work.Top, work.Bottom - size.Height - padding);
        return new Point(
            Math.Clamp(desired.X, work.Left, maxX),
            Math.Clamp(desired.Y, work.Top, maxY));
    }
}
