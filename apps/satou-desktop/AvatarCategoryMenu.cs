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
    private static readonly Color Accent = Color.FromArgb(99, 150, 230);

    private readonly List<(MenuRow Row, AvatarCategoryItem Item)> rows = new();
    private readonly bool persona;
    private readonly bool neon;

    internal AvatarCategoryMenu(AvatarRadialCategory category, Point anchor, int sourceDpi,
        IReadOnlyList<AvatarCategoryItem> items, RadialMenuPreferences preferences)
    {
        if (!preferences.Valid) throw new ArgumentException("Menu settings invalid");
        persona = preferences.Theme is "persona" or "persona_shatter";
        neon = preferences.Theme == "cyberpunk";
        var ratio = Math.Clamp(sourceDpi / 96f, .75f, 2.0f);
        int P(float value) => Math.Max(1, (int)Math.Round(value * ratio));

        var work = Screen.FromPoint(anchor).WorkingArea;
        // Compact window. Never resize to the complete length of the Pose list.
        int width = Math.Min(P(preferences.BoxWidthPx), Math.Max(P(160), work.Width - P(16)));
        if (persona) width = Math.Min(P(preferences.BoxWidthPx + 24),
            Math.Max(P(160), work.Width - P(16)));
        int groupCount = 0;
        string? previousGroup = null;
        foreach (var item in items)
            if (item.Section != previousGroup)
            {
                groupCount++;
                previousGroup = item.Section;
            }
        // UI-R2D: single-line quick-menu rows and thin separators only.
        int desiredHeight = P(39) + items.Count * P(29) +
            Math.Max(0, groupCount - 1) * P(9) + P(8);
        int heightLimit = Math.Min(P(preferences.BoxHeightPx),
            Math.Max(P(120), work.Height - P(16)));
        if (persona) heightLimit = Math.Min(P(preferences.BoxHeightPx + 54),
            Math.Max(P(120), work.Height - P(16)));
        int height = Math.Min(Math.Max(P(120), desiredHeight), heightLimit);

        Text = "Satou · " + category;
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        AutoScaleMode = AutoScaleMode.None;
        TopMost = true;
        KeyPreview = true;
        BackColor = persona ? Color.FromArgb(17, 13, 22)
            : neon ? Color.FromArgb(14, 22, 32) : Shell;
        ForeColor = Ink;
        Size = new Size(width, height);
        // Prefer opening alongside the pointer; flip to the other side
        // before clamping, so the top options stay visible near a taskbar.
        Location = AvatarCategoryLayout.Clamp(
            AvatarCategoryLayout.PreferAdjacent(anchor, Size, work, P(10)),
            Size, work, P(8));

        var (title, glyph) = CategoryLabel(category);
        // Fixed header and independent scrolling body: always reveal the
        // very first action, including when opened above the taskbar.
        var heading = new Panel {
            Bounds = new Rectangle(0, 0, width, P(38)),
            BackColor = persona ? Color.FromArgb(24, 17, 28)
                : neon ? Color.FromArgb(14, 29, 40) : Header
        };
        if (persona || neon) heading.Paint += (_, ev) => {
            var g = ev.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            Color tint = persona ? Color.FromArgb(255, 19, 66)
                : Color.FromArgb(0, 214, 242);
            using var pen = new Pen(tint, Math.Max(1.5f, P(2)));
            g.DrawLine(pen, P(7), P(37), width - P(12), P(37));
            using var slash = new SolidBrush(tint);
            for (int k = 0; k < 3; k++) {
                int x = width - P(72) + k * P(12);
                g.FillPolygon(slash, new[] {
                    new Point(x, P(31)), new Point(x + P(6), P(24)),
                    new Point(x + P(9), P(24)), new Point(x + P(3), P(31))
                });
            }
        };
        heading.Controls.Add(new Label {
            Text = glyph, ForeColor = persona ? Color.FromArgb(255, 26, 77)
                : neon ? Color.FromArgb(0, 222, 240) : Accent,
            Font = new Font("Segoe UI Symbol", P(13), FontStyle.Bold, GraphicsUnit.Pixel),
            TextAlign = ContentAlignment.MiddleCenter,
            Bounds = new Rectangle(P(6), P(6), P(23), P(26))
        });
        heading.Controls.Add(new Label {
            Text = title, ForeColor = Ink,
            Font = new Font(persona ? "Arial" : "Segoe UI", P(11.5f),
                persona ? FontStyle.Bold | FontStyle.Italic : FontStyle.Bold,
                GraphicsUnit.Pixel),
            Location = new Point(P(31), P(9)),
            Size = new Size(Math.Max(55, width - P(60)), P(21)),
            AutoEllipsis = true
        });
        var close = new Button {
            Text = "×", AccessibleName = "Tutup menu kategori",
            Width = P(22), Height = P(22), Left = width - P(25), Top = P(7),
            FlatStyle = FlatStyle.Flat, TabStop = true,
            BackColor = heading.BackColor, ForeColor = Ink,
            Font = new Font("Segoe UI", P(14), FontStyle.Regular, GraphicsUnit.Pixel)
        };
        close.FlatAppearance.BorderSize = 0;
        close.Click += (_, _) => Close();
        heading.Controls.Add(close);

        var body = new FlowLayoutPanel {
            Bounds = new Rectangle(0, P(38), width, Math.Max(P(26), height - P(38))),
            FlowDirection = FlowDirection.TopDown,
            WrapContents = false, AutoScroll = true,
            BackColor = persona ? Color.FromArgb(17, 13, 22)
                : neon ? Color.FromArgb(14, 22, 32) : Shell,
            Padding = new Padding(P(5), P(3), P(3), P(4)),
            TabStop = false
        };
        // Reserve scrollbar width *even before* WinForms makes it visible.
        // This prevents unexpected horizontal scrolling at high DPI.
        int rowWidth = Math.Max(P(94), width - P(15) - SystemInformation.VerticalScrollBarWidth);
        int index = 0;
        previousGroup = null;
        foreach (var item in items)
        {
            if (item.Section != previousGroup)
            {
                // Keep groups for internal organization/accessibility, but
                // show only a subtle context-menu separator (no extra text).
                if (previousGroup != null)
                    body.Controls.Add(new Panel {
                        AccessibleName = "Pemisah " + item.Section,
                        BackColor = persona ? Color.FromArgb(116, 28, 51)
                            : neon ? Color.FromArgb(35, 90, 109)
                            : Color.FromArgb(65, 74, 93),
                        Width = rowWidth - P(8), Height = P(1),
                        Margin = new Padding(P(4), P(4), 0, P(4)),
                        TabStop = false
                    });
                previousGroup = item.Section;
            }
            var row = new MenuRow(item, ratio, preferences.Theme) {
                Width = rowWidth, Height = P(27),
                Margin = new Padding(0, P(1), 0, P(1)),
                TabIndex = index++
            };
            row.Click += (_, _) => Execute(item);
            rows.Add((row, item));
            body.Controls.Add(row);
        }

        Controls.Add(body);
        Controls.Add(heading);
        heading.BringToFront();
        GraphicScrollRail? graphicRail = null;
        if (persona || neon)
        {
            // The track sits directly over the native WinForms scrollbar.
            // AutoScroll, wheel, keyboard and focus remain owned by body.
            graphicRail = new GraphicScrollRail(body, preferences.Theme, ratio) {
                Bounds = new Rectangle(width - P(19), P(40),
                    P(18), Math.Max(P(20), height - P(42)))
            };
            Controls.Add(graphicRail);
            graphicRail.BringToFront();
        }
        Deactivate += (_, _) => { if (!IsDisposed) Close(); };
        Shown += (_, _) => {
            RefreshAvailability();
            // Do not auto-focus a row far below the viewport; WinForms
            // may then scroll it into view and clip the first section.
            if (!IsHandleCreated) return;
            BeginInvoke((Action)(() => {
                if (IsDisposed || body.IsDisposed || close.IsDisposed) return;
                ActiveControl = close;
                close.Focus();
                body.AutoScrollPosition = Point.Empty;
                if (graphicRail != null)
                {
                    graphicRail.Visible = body.DisplayRectangle.Height >
                        body.ClientSize.Height;
                    graphicRail.Invalidate();
                }
            }));
        };
    }

    internal static (string Title, string Glyph) CategoryLabel(
        AvatarRadialCategory category) => category switch
    {
        AvatarRadialCategory.Pose => ("Pose & Gerakan", "✦"),
        AvatarRadialCategory.Tools => ("Assistant Tools", "⚒"),
        AvatarRadialCategory.Productivity => ("Productivity", "▣"),
        AvatarRadialCategory.ChatVoice => ("Chat & Voice", "◉"),
        AvatarRadialCategory.Character => ("Character", "★"),
        AvatarRadialCategory.Settings => ("Settings", "⚙"),
        _ => ("Menu", "•")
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
        Color trim = persona ? Color.FromArgb(246, 20, 69)
            : neon ? Color.FromArgb(0, 218, 239) : Color.FromArgb(91, 104, 130);
        using var pen = new Pen(trim, persona ? 1.7f : 1f);
        var bounds = ClientRectangle;
        bounds.Width--; bounds.Height--;
        e.Graphics.DrawRectangle(pen, bounds);
        if (persona || neon)
        {
            // Angular outer corners and three racing stripes are all native
            // GDI+ primitives. No copyrighted artwork or downloaded assets.
            using var brush = new SolidBrush(trim);
            e.Graphics.FillPolygon(brush, new[] {
                new Point(0, 0), new Point(12, 0),
                new Point(0, 12)
            });
            e.Graphics.FillPolygon(brush, new[] {
                new Point(Width, Height - 13),
                new Point(Width, Height),
                new Point(Width - 13, Height)
            });
        }
    }

    private sealed class MenuRow : Button
    {
        private readonly AvatarCategoryItem item;
        private readonly float scale;
        private readonly string theme;
        private readonly System.Windows.Forms.Timer? hoverTimer;
        private float hoverProgress;

        internal MenuRow(AvatarCategoryItem item, float scale, string theme)
        {
            this.item = item;
            this.scale = scale;
            this.theme = theme;
            Text = item.Title;
            AccessibleName = item.Title;
            // Preserve full detail for screen readers, not visual clutter.
            AccessibleDescription = item.Section + ": " + item.Description;
            FlatStyle = FlatStyle.Flat;
            UseVisualStyleBackColor = false;
            Cursor = Cursors.Hand;
            TabStop = true;
            FlatAppearance.BorderSize = 0;
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                     ControlStyles.OptimizedDoubleBuffer, true);
            if (theme != "normal")
            {
                hoverTimer = new System.Windows.Forms.Timer { Interval = 16 };
                hoverTimer.Tick += (_, _) => {
                    if (IsDisposed) { hoverTimer.Stop(); return; }
                    float target = Enabled &&
                        (ClientRectangle.Contains(PointToClient(Control.MousePosition)) ||
                         Focused) ? 1f : 0f;
                    // Ease the graphic bounds and type size, not the actual
                    // Button dimensions; hit-testing and scroll stay stable.
                    hoverProgress += (target - hoverProgress) * .26f;
                    if (Math.Abs(hoverProgress - target) < .015f)
                    {
                        hoverProgress = target;
                        hoverTimer.Stop();
                    }
                    Invalidate();
                };
                MouseEnter += (_, _) => BeginHover();
                MouseLeave += (_, _) => BeginHover();
                GotFocus += (_, _) => BeginHover();
                LostFocus += (_, _) => BeginHover();
                EnabledChanged += (_, _) => BeginHover();
            }
        }

        private void BeginHover()
        {
            if (hoverTimer == null || IsDisposed) return;
            hoverTimer.Start();
            Invalidate();
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing && hoverTimer != null)
            {
                hoverTimer.Stop();
                hoverTimer.Dispose();
            }
            base.Dispose(disposing);
        }

        private void PaintGraphicRow(Graphics g)
        {
            bool persona = theme is "persona" or "persona_shatter";
            g.SmoothingMode = SmoothingMode.AntiAlias;
            Color accent = persona ? Color.FromArgb(255, 25, 74)
                : Color.FromArgb(0, 219, 243);
            Color bg = !Enabled ? Color.FromArgb(28, 28, 34)
                : persona ? Color.FromArgb(29, 20, 37)
                : Color.FromArgb(18, 33, 44);
            float push = Math.Clamp(hoverProgress, 0, 1);
            float inset = Math.Max(1f, (3f - push * 2f) * scale);
            var rect = new RectangleF(inset, Math.Max(1f, (2f - push) * scale),
                Width - inset * 2 - 1, Height - Math.Max(2f, (4f - push * 2) * scale));
            using var slab = new GraphicsPath();
            float cut = Math.Max(3f, 5f * scale);
            slab.AddPolygon(new[] {
                new PointF(rect.Left + cut, rect.Top),
                new PointF(rect.Right, rect.Top),
                new PointF(rect.Right - cut, rect.Bottom),
                new PointF(rect.Left, rect.Bottom),
                new PointF(rect.Left, rect.Top + cut)
            });
            using var fill = new SolidBrush(push > .01f && Enabled
                ? Color.FromArgb(220, persona ? 110 : 22, persona ? 15 : 73,
                    persona ? 45 : 94)
                : bg);
            using var stroke = new Pen(Color.FromArgb(
                (int)(Enabled ? 95 + 160 * push : 35), accent),
                Math.Max(1f, 1.7f * scale * (1f + .22f * push)));
            g.FillPath(fill, slab);
            g.DrawPath(stroke, slab);
            if (push > .05f && Enabled)
            {
                using var flare = new Pen(Color.FromArgb(
                    (int)(255 * push), Color.White), Math.Max(1f, 1.4f * scale));
                g.DrawLine(flare, rect.Left + cut, rect.Bottom - 1,
                    rect.Right - cut, rect.Bottom - 1);
            }
            // The hovered entry visually grows ~5%, but its real bounds
            // never change; therefore mouse-up cannot jump to another action.
            using var titleFont = new Font(persona ? "Arial" : "Segoe UI",
                Math.Max(9f, (11f + 1.0f * push) * scale),
                persona ? FontStyle.Bold | FontStyle.Italic : FontStyle.Bold,
                GraphicsUnit.Pixel);
            int left = Math.Max(7, (int)(10 * scale));
            int right = item.IsChecked != null
                ? Math.Max(20, (int)(25 * scale)) : Math.Max(7, (int)(9 * scale));
            var titleRect = new Rectangle(left, 0,
                Math.Max(10, Width - left - right), Height);
            var flags = TextFormatFlags.Left | TextFormatFlags.VerticalCenter |
                TextFormatFlags.SingleLine | TextFormatFlags.EndEllipsis |
                TextFormatFlags.NoPrefix;
            var fg = Enabled ? Color.White : Color.FromArgb(114, 114, 123);
            TextRenderer.DrawText(g, item.Title, titleFont, titleRect, fg, flags);
            if (item.IsChecked != null)
            {
                string check = item.IsChecked() ? "✓" : "○";
                using var checkFont = new Font("Segoe UI Symbol",
                    Math.Max(10f, 14 * scale), FontStyle.Bold, GraphicsUnit.Pixel);
                TextRenderer.DrawText(g, check, checkFont,
                    new Rectangle(Width - right, 0, right, Height),
                    Enabled ? accent : Color.FromArgb(96, 103, 119),
                    TextFormatFlags.VerticalCenter | TextFormatFlags.HorizontalCenter);
            }
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            if (theme != "normal")
            {
                PaintGraphicRow(e.Graphics);
                return;
            }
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
            using var titleFont = new Font("Segoe UI", Math.Max(9f, 11 * scale),
                FontStyle.Regular, GraphicsUnit.Pixel);
            int left = Math.Max(7, (int)(9 * scale));
            int right = item.IsChecked != null
                ? Math.Max(20, (int)(25 * scale)) : Math.Max(7, (int)(9 * scale));
            var titleRect = new Rectangle(left, 0,
                Math.Max(10, Width - left - right), Height);
            var fg = Enabled ? Ink : Color.FromArgb(119, 126, 142);
            var hint = Color.FromArgb(96, 103, 119);
            var flags = TextFormatFlags.Left | TextFormatFlags.VerticalCenter |
                TextFormatFlags.SingleLine | TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix;
            TextRenderer.DrawText(g, item.Title, titleFont, titleRect, fg, flags);
            if (item.IsChecked != null)
            {
                string check = item.IsChecked() ? "✓" : "○";
                using var checkFont = new Font("Segoe UI Symbol", Math.Max(10f, 14 * scale),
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
    internal static Point PreferAdjacent(Point anchor, Size size, Rectangle work, int gap)
    {
        int x = anchor.X + gap;
        if (x + size.Width + gap > work.Right)
            x = anchor.X - size.Width - gap;
        int y = anchor.Y - gap;
        if (y + size.Height + gap > work.Bottom)
            y = anchor.Y - size.Height + gap;
        return new Point(x, y);
    }

    internal static Point Clamp(Point desired, Size size, Rectangle work, int padding)
    {
        int minX = work.Left + padding, minY = work.Top + padding;
        int maxX = Math.Max(minX, work.Right - size.Width - padding);
        int maxY = Math.Max(minY, work.Bottom - size.Height - padding);
        return new Point(
            Math.Clamp(desired.X, minX, maxX),
            Math.Clamp(desired.Y, minY, maxY));
    }
}
