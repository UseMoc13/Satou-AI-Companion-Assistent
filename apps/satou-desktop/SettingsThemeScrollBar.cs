using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

// Owner-painted overlay on the built-in ScrollableControl scrollbar.
// Native AutoScroll still owns layout, clipping and mouse-wheel behavior;
// this control only paints and manipulates the existing scroll position.
internal sealed class SettingsThemeScrollBar : Control
{
    private readonly ScrollableControl source;
    private readonly SettingsVisualTheme theme;
    private bool dragging;
    private int grabOffset;

    private SettingsThemeScrollBar(ScrollableControl source,
        SettingsVisualTheme theme)
    {
        this.source = source;
        this.theme = theme;
        Width = Math.Max(18, SystemInformation.VerticalScrollBarWidth + 2);
        SetStyle(ControlStyles.AllPaintingInWmPaint |
                 ControlStyles.OptimizedDoubleBuffer |
                 ControlStyles.UserPaint | ControlStyles.Selectable, true);
        BackColor = theme.Sidebar;
        TabStop = true;
        AccessibleName = "Settings vertical scrollbar";
        AccessibleRole = AccessibleRole.ScrollBar;
        Cursor = Cursors.Hand;
    }

    internal static SettingsThemeScrollBar Attach(
        ScrollableControl source, Control host, SettingsVisualTheme theme)
    {
        var bar = new SettingsThemeScrollBar(source, theme);
        host.Controls.Add(bar);
        bool updating = false;
        void Position()
        {
            if (updating || bar.IsDisposed || host.IsDisposed || source.IsDisposed)
                return;
            updating = true;
            try
            {
                var bounds = new Rectangle(
                    Math.Max(0, host.ClientSize.Width - bar.Width), 0,
                    bar.Width, Math.Max(1, host.ClientSize.Height));
                if (bar.Bounds != bounds) bar.Bounds = bounds;
                bool shouldShow = bar.ScrollMax > 1;
                if (bar.Visible != shouldShow) bar.Visible = shouldShow;
                if (shouldShow) bar.BringToFront();
                bar.Invalidate();
            }
            finally { updating = false; }
        }
        source.Scroll += (_, _) => bar.Invalidate();
        source.MouseWheel += (_, _) => bar.Invalidate();
        source.SizeChanged += (_, _) => Position();
        source.Layout += (_, _) => Position();
        source.ControlAdded += (_, _) => Position();
        source.ControlRemoved += (_, _) => Position();
        source.Paint += (_, _) => bar.Invalidate();
        host.SizeChanged += (_, _) => Position();
        Position();
        return bar;
    }

    private int ScrollMax => Math.Max(0,
        Math.Max(source.DisplayRectangle.Height, source.AutoScrollMinSize.Height)
        - source.ClientSize.Height);
    private int Current => Math.Clamp(-source.AutoScrollPosition.Y, 0, ScrollMax);

    private Rectangle Thumb()
    {
        int max = ScrollMax;
        int trackHeight = Math.Max(1, Height - 8);
        if (max < 1) return new Rectangle(4, 4, Math.Max(4, Width - 8), trackHeight);
        int content = max + Math.Max(1, source.ClientSize.Height);
        int thumbHeight = Math.Clamp((int)Math.Round(
            trackHeight * (source.ClientSize.Height / (double)content)),
            Math.Min(28, trackHeight), trackHeight);
        int position = (int)Math.Round(
            (trackHeight - thumbHeight) * Current / (double)max);
        return new Rectangle(4, 4 + position,
            Math.Max(4, Width - 8), thumbHeight);
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        e.Graphics.Clear(theme.Sidebar);
        if (ScrollMax < 1) return;
        using var track = new SolidBrush(theme.IsCapri
            ? Color.FromArgb(44, 24, 49) : Color.FromArgb(32, 39, 53));
        e.Graphics.FillRectangle(track, 5, 4,
            Math.Max(2, Width - 10), Math.Max(1, Height - 8));
        var thumb = Thumb();
        using var ink = new SolidBrush(theme.Accent);
        e.Graphics.FillRectangle(ink, thumb);
    }

    private void SetPosition(int position)
    {
        if (ScrollMax < 1) return;
        source.AutoScrollPosition = new Point(0, Math.Clamp(position, 0, ScrollMax));
        Invalidate();
    }

    protected override void OnMouseDown(MouseEventArgs e)
    {
        base.OnMouseDown(e);
        if (e.Button != MouseButtons.Left || ScrollMax < 1) return;
        Focus();
        var thumb = Thumb();
        if (thumb.Contains(e.Location))
        {
            grabOffset = e.Y - thumb.Top;
            dragging = true;
            Capture = true;
        }
        else SetPosition(Current + (e.Y < thumb.Top ? -1 : 1) *
            Math.Max(32, source.ClientSize.Height - 35));
    }

    protected override void OnMouseMove(MouseEventArgs e)
    {
        base.OnMouseMove(e);
        if (!dragging || ScrollMax < 1) return;
        var thumb = Thumb();
        int travel = Math.Max(1, Height - 8 - thumb.Height);
        int y = Math.Clamp(e.Y - grabOffset - 4, 0, travel);
        SetPosition((int)Math.Round(ScrollMax * (y / (double)travel)));
    }

    protected override void OnMouseUp(MouseEventArgs e)
    {
        dragging = false;
        Capture = false;
        base.OnMouseUp(e);
    }

    protected override void OnMouseWheel(MouseEventArgs e)
    {
        SetPosition(Current - Math.Sign(e.Delta) * 52);
        base.OnMouseWheel(e);
    }

    protected override bool IsInputKey(Keys keyData) =>
        keyData is Keys.Up or Keys.Down or Keys.PageDown or Keys.PageUp or
            Keys.Home or Keys.End || base.IsInputKey(keyData);

    protected override void OnKeyDown(KeyEventArgs e)
    {
        int delta = e.KeyCode switch {
            Keys.Up => -36, Keys.Down => 36,
            Keys.PageUp => -source.ClientSize.Height,
            Keys.PageDown => source.ClientSize.Height,
            Keys.Home => -ScrollMax,
            Keys.End => ScrollMax,
            _ => 0
        };
        if (delta != 0)
        {
            SetPosition(e.KeyCode == Keys.Home ? 0 :
                e.KeyCode == Keys.End ? ScrollMax : Current + delta);
            e.Handled = true;
        }
        base.OnKeyDown(e);
    }
}
