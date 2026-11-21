using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

// Click-through transparent transit window. A narrow OS-level region protects
// against blank layered-window flashes spanning the avatar/dock bounding box.
internal sealed class DockTransitOverlay : Form
{
    private static readonly Color Key = Color.FromArgb(2, 3, 4);
    private readonly Point start, end;
    private readonly string style;
    private readonly BehaviorPreferences preferences;
    private readonly Color primary, secondary;
    private float progress;

    internal DockTransitOverlay(Point from, Point to, Rectangle virtualScreen,
        string characterId, string effectStyle, BehaviorPreferences effectPreferences,
        bool topMost)
    {
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        AutoScaleMode = AutoScaleMode.None;
        BackColor = Key;
        TransparencyKey = Key;
        TopMost = topMost;
        var bounds = DockTransitPolicy.BoundsFor(from, to, virtualScreen, padding: 100);
        if (bounds.IsEmpty)
            throw new ArgumentException("FX path is outside virtual screen");
        Bounds = bounds;
        start = new Point(from.X - bounds.X, from.Y - bounds.Y);
        end = new Point(to.X - bounds.X, to.Y - bounds.Y);
        style = effectStyle;
        preferences = effectPreferences;
        (primary, secondary) = DockTransitPolicy.Palette(characterId, preferences);

        // The surface may be very large when an avatar is dragged far from the
        // dock. Restrict the *window shape* to an 88 px route corridor rather
        // than expose a full rectangle to DWM/Windows transparency-key paint.
        Region = CorridorRegion(start, end);
        SetStyle(ControlStyles.Opaque | ControlStyles.AllPaintingInWmPaint |
            ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer, true);
    }

    private static Region CorridorRegion(Point a, Point b)
    {
        const float radius = 88f;
        float dx = b.X - a.X, dy = b.Y - a.Y;
        float distance = MathF.Max(1f, MathF.Sqrt(dx * dx + dy * dy));
        float nx = -dy / distance * radius;
        float ny = dx / distance * radius;
        using var corridor = new GraphicsPath { FillMode = FillMode.Winding };
        corridor.AddPolygon(new[] {
            new PointF(a.X + nx, a.Y + ny),
            new PointF(b.X + nx, b.Y + ny),
            new PointF(b.X - nx, b.Y - ny),
            new PointF(a.X - nx, a.Y - ny),
        });
        corridor.AddEllipse(a.X - radius, a.Y - radius,
            radius * 2f, radius * 2f);
        corridor.AddEllipse(b.X - radius, b.Y - radius,
            radius * 2f, radius * 2f);
        return new Region(corridor);
    }

    protected override bool ShowWithoutActivation => true;

    protected override CreateParams CreateParams
    {
        get
        {
            var p = base.CreateParams;
            p.ExStyle |= 0x00000020 | 0x08000000 | 0x00000080;
            // WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW.
            return p;
        }
    }

    internal void SetProgress(float value)
    {
        progress = Math.Clamp(value, 0f, 1f);
        if (IsHandleCreated) Invalidate();
    }

    // Never let the standard Form background erase the transparent color
    // region with a transient opaque system brush.
    protected override void OnPaintBackground(PaintEventArgs e) { }

    protected override void OnPaint(PaintEventArgs e)
    {
        e.Graphics.Clear(Key);
        DockTransitFx.Draw(e.Graphics, start, end, progress,
            style, preferences, primary, secondary);
        base.OnPaint(e);
    }
}
