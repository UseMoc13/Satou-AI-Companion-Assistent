using System;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

// A small, click-through, non-activating transparent window connecting the
// avatar and summon button. No mouse/keyboard interception or extra timers.
internal sealed class DockTransitOverlay : Form
{
    private static readonly Color Key = Color.FromArgb(2, 3, 4);
    private Point start, end;
    private string style = "off", intensity = "medium";
    private Color primary, secondary;
    private float progress;

    internal DockTransitOverlay(Point from, Point to, Rectangle virtualScreen,
        string characterId, string effectStyle, string effectIntensity,
        bool topMost)
    {
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        AutoScaleMode = AutoScaleMode.None;
        BackColor = Key;
        TransparencyKey = Key;
        TopMost = topMost;
        var bounds = DockTransitPolicy.BoundsFor(from, to, virtualScreen);
        if (bounds.IsEmpty)
            throw new ArgumentException("FX path is outside virtual screen");
        Bounds = bounds;
        start = new Point(from.X - bounds.X, from.Y - bounds.Y);
        end = new Point(to.X - bounds.X, to.Y - bounds.Y);
        style = effectStyle;
        intensity = effectIntensity;
        (primary, secondary) = DockTransitPolicy.Palette(characterId);
        SetStyle(ControlStyles.AllPaintingInWmPaint |
            ControlStyles.UserPaint |
            ControlStyles.OptimizedDoubleBuffer, true);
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
        Invalidate();
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        e.Graphics.Clear(Key);
        DockTransitFx.Draw(e.Graphics, start, end, progress,
            style, intensity, primary, secondary);
    }
}
