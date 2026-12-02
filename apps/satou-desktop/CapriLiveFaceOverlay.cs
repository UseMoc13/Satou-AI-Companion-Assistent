using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

// Explicit diagnostic surface; click-through and non-activating. Same native
// premultiplied alpha DIB renderer already used by the Capri radial UI.
internal sealed class CapriLiveFaceOverlay : Form
{
    private readonly RadialLayeredSurface surface = new();

    internal CapriLiveFaceOverlay(Rectangle bounds, bool topmost)
    {
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        AutoScaleMode = AutoScaleMode.None;
        ShowInTaskbar = false;
        TopMost = topmost;
        Bounds = bounds;
        SetStyle(ControlStyles.Opaque | ControlStyles.AllPaintingInWmPaint |
            ControlStyles.UserPaint, true);
    }

    protected override bool ShowWithoutActivation => true;

    protected override CreateParams CreateParams
    {
        get
        {
            var p = base.CreateParams;
            p.ExStyle |= 0x00080000 | 0x00000020 | 0x08000000 | 0x00000080;
            return p;
        }
    }

    protected override void OnPaintBackground(PaintEventArgs e) { }
    protected override void OnPaint(PaintEventArgs e) { }

    internal bool Present(Bitmap frame, Bitmap mouth, byte opacity = 255)
    {
        return surface.Render(this, g => {
            g.InterpolationMode = InterpolationMode.HighQualityBicubic;
            g.PixelOffsetMode = PixelOffsetMode.HighQuality;
            g.DrawImage(frame, new Rectangle(0, 0, Width, Height),
                new Rectangle(0, 0, frame.Width, frame.Height), GraphicsUnit.Pixel);
            g.DrawImage(mouth, new Rectangle(0, 0, Width, Height),
                new Rectangle(0, 0, mouth.Width, mouth.Height), GraphicsUnit.Pixel);
        },opacity);
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing) surface.Dispose();
        base.Dispose(disposing);
    }
}
