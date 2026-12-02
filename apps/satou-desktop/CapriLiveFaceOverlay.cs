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

    internal bool Present(Bitmap frame, Bitmap mouth, byte opacity = 255, string effect = "fade", int intensity = 1, Rectangle[]? visibleFragments = null, int ambientKind = 0, int peekStep = 0)
    {
        return surface.Render(this, g => {
            g.InterpolationMode = InterpolationMode.HighQualityBicubic;
            g.PixelOffsetMode = PixelOffsetMode.HighQuality;
            var state=g.Save();
            try
            {
            if(visibleFragments!=null)
            {
                using var visible=new Region();
                visible.MakeEmpty();
                foreach(var fragment in visibleFragments) visible.Union(fragment);
                g.SetClip(visible,CombineMode.Intersect);
            }
            if(opacity is >0 and <255 && effect is ("scanline" or "glitch" or "pixel"))
            {
                var (cols,rows)=CapriAvatarModePolicy.MaskGrid(effect,intensity);
                using var mask=new Region();
                mask.MakeEmpty();
                for(int y=0;y<rows;y++)
                    for(int x=0;x<cols;x++)
                        if(CapriAvatarModePolicy.TileVisible(effect,y*cols+x,cols*rows,opacity))
                            mask.Union(Rectangle.FromLTRB(x*Width/cols,y*Height/rows,
                                (x+1)*Width/cols,(y+1)*Height/rows));
                g.SetClip(mask,CombineMode.Intersect);
            }
            var main=CapriPossessionPolicy.AmbientMain(Size,ambientKind,peekStep);
            g.DrawImage(frame, main,new Rectangle(0,0,frame.Width,frame.Height),GraphicsUnit.Pixel);
            g.DrawImage(mouth, main,new Rectangle(0,0,mouth.Width,mouth.Height),GraphicsUnit.Pixel);
            if(ambientKind==1)
                g.DrawImage(frame,CapriPossessionPolicy.AmbientEyes(Size),
                    CapriPossessionPolicy.AmbientEyeSource(frame.Size),GraphicsUnit.Pixel);
            }
            finally { g.Restore(state); }
        },opacity);
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing) surface.Dispose();
        base.Dispose(disposing);
    }
}
