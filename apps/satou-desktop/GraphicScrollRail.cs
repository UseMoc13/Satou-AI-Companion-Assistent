using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// Visual replacement for WinForms' default vertical-scroll track.
/// The original FlowLayoutPanel still owns scrolling and keyboard focus;
/// this overlay changes only the rail appearance and forwards pointer input.
/// </summary>
internal sealed class GraphicScrollRail : Control
{
    private readonly FlowLayoutPanel body;
    private readonly bool persona;
    private readonly float scale;
    private bool dragging;
    private int grabDelta;

    internal GraphicScrollRail(FlowLayoutPanel scrollBody, string theme, float dpiScale)
    {
        body = scrollBody;
        persona = theme is "persona" or "persona_shatter";
        scale = dpiScale;
        TabStop = false;
        Cursor = Cursors.Hand;
        AccessibleName = "Scrollbar menu kategori";
        BackColor = Color.FromArgb(14, 13, 22);
        SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                 ControlStyles.OptimizedDoubleBuffer, true);
        body.Scroll += (_, _) => { if (!IsDisposed) Invalidate(); };
        body.Layout += (_, _) => { if (!IsDisposed) Invalidate(); };
        body.MouseWheel += (_, _) => { if (!IsDisposed) Invalidate(); };
    }

    private int ScrollExtent =>
        Math.Max(0, body.DisplayRectangle.Height - body.ClientSize.Height);
    private int Offset => Math.Clamp(-body.AutoScrollPosition.Y, 0, ScrollExtent);

    private Rectangle Track =>
        new(Math.Max(3, Width / 2 - Math.Max(3, (int)(4 * scale))),
            Math.Max(3, (int)(5 * scale)),
            Math.Max(5, (int)(8 * scale)),
            Math.Max(6, Height - Math.Max(6, (int)(10 * scale))));

    private Rectangle Thumb
    {
        get
        {
            Rectangle track = Track;
            int extent = ScrollExtent;
            if (extent <= 0) return track;
            int size = Math.Clamp((int)Math.Round(
                track.Height * body.ClientSize.Height / (double)
                    Math.Max(1, extent + body.ClientSize.Height)),
                Math.Min(track.Height, Math.Max(14, (int)(24 * scale))), track.Height);
            int available = Math.Max(0, track.Height - size);
            int y = track.Y + (int)Math.Round(available * Offset / (double)extent);
            return new Rectangle(track.X, y, track.Width, size);
        }
    }

    private void ScrollTo(int y)
    {
        int maximum = ScrollExtent;
        if (maximum == 0) return;
        body.AutoScrollPosition = new Point(0, Math.Clamp(y, 0, maximum));
        Invalidate();
    }

    private void ScrollPointer(int y)
    {
        int extent = ScrollExtent;
        if (extent == 0) return;
        Rectangle track = Track, thumb = Thumb;
        int travel = Math.Max(1, track.Height - thumb.Height);
        int targetY = Math.Clamp(y - grabDelta - track.Top, 0, travel);
        ScrollTo((int)Math.Round((double)targetY / travel * extent));
    }

    protected override void OnMouseDown(MouseEventArgs e)
    {
        base.OnMouseDown(e);
        if (e.Button != MouseButtons.Left || ScrollExtent == 0) return;
        Rectangle thumb = Thumb;
        grabDelta = e.Y >= thumb.Top && e.Y <= thumb.Bottom
            ? e.Y - thumb.Top : thumb.Height / 2;
        dragging = true;
        Capture = true;
        ScrollPointer(e.Y);
    }

    protected override void OnMouseMove(MouseEventArgs e)
    {
        base.OnMouseMove(e);
        if (dragging) ScrollPointer(e.Y);
    }

    protected override void OnMouseUp(MouseEventArgs e)
    {
        base.OnMouseUp(e);
        if (e.Button != MouseButtons.Left) return;
        dragging = false;
        Capture = false;
    }

    protected override void OnMouseCaptureChanged(EventArgs e)
    {
        base.OnMouseCaptureChanged(e);
        if (!Capture) dragging = false;
    }

    protected override void OnMouseWheel(MouseEventArgs e)
    {
        base.OnMouseWheel(e);
        ScrollTo(Offset - Math.Sign(e.Delta) * Math.Max(20, (int)(36 * scale)));
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        var g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.Clear(Color.FromArgb(17, 15, 23));
        Rectangle track = Track;
        using var groove = new SolidBrush(persona
            ? Color.FromArgb(52, 29, 42) : Color.FromArgb(20, 65, 78));
        using var border = new Pen(persona
            ? Color.FromArgb(110, 80, 94) : Color.FromArgb(35, 151, 174), 1f);
        g.FillRectangle(groove, track);
        g.DrawRectangle(border, track.X, track.Y,
            Math.Max(1, track.Width - 1), Math.Max(1, track.Height - 1));
        if (ScrollExtent <= 0) return;
        Rectangle thumb = Thumb;
        Color tint = persona ? Color.FromArgb(245, 19, 70)
                             : Color.FromArgb(0, 218, 237);
        using var active = new SolidBrush(tint);
        using var outline = new Pen(Color.FromArgb(235, 240, 246), 1f);
        Point[] slab = {
            new(thumb.Left + 2, thumb.Top),
            new(thumb.Right - 1, thumb.Top + 4),
            new(thumb.Right - 1, thumb.Bottom - 3),
            new(thumb.Left, thumb.Bottom),
            new(thumb.Left, thumb.Top + 3)
        };
        g.FillPolygon(active, slab);
        g.DrawLines(outline, slab);
        // Small stripes echo the sector panel language.
        if (thumb.Height > 24)
        {
            using var hatch = new Pen(Color.FromArgb(160, 9, 11, 18), 1f);
            for (int n = -3; n <= 3; n += 3)
                g.DrawLine(hatch, track.Left + 2, thumb.Top + thumb.Height / 2 + n,
                    track.Right - 2, thumb.Top + thumb.Height / 2 + n);
        }
    }
}
