using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

// One thin edge only, never a full-window bitmap. No focus or input capture.
internal sealed class CapriPossessionBorderOverlay : Form
{
    private readonly RadialLayeredSurface surface=new();
    internal CapriPossessionBorderOverlay(Rectangle bounds)
    {
        FormBorderStyle=FormBorderStyle.None;
        StartPosition=FormStartPosition.Manual;
        AutoScaleMode=AutoScaleMode.None;
        ShowInTaskbar=false;
        TopMost=true;
        Bounds=bounds;
        SetStyle(ControlStyles.Opaque|ControlStyles.AllPaintingInWmPaint|ControlStyles.UserPaint,true);
    }
    protected override bool ShowWithoutActivation=>true;
    protected override CreateParams CreateParams
    {
        get
        {
            var p=base.CreateParams;
            p.ExStyle|=0x00080000|0x00000020|0x08000000|0x00000080;
            return p;
        }
    }
    protected override void OnPaintBackground(PaintEventArgs e) { }
    protected override void OnPaint(PaintEventArgs e) { }
    internal bool Present(long elapsed,int detail,Rectangle[] fragments,CapriBorderTuning tuning)
    {
        return surface.Render(this,g=>{
            using var clip=new Region();
            clip.MakeEmpty();
            foreach(var fragment in fragments) clip.Union(fragment);
            var saved=g.Save();
            try
            {
                g.SetClip(clip,CombineMode.Intersect);
                g.SmoothingMode=SmoothingMode.None;
                using var primary=new SolidBrush(Color.FromArgb(unchecked((int)0xFF000000)|tuning.PrimaryRgb));
                using var secondary=new SolidBrush(Color.FromArgb(unchecked((int)0xFF000000)|tuning.SecondaryRgb));
                var segments=CapriPossessionPolicy.BorderSegments(Size,elapsed,detail,tuning.DurationMs);
                for(int i=0;i<segments.Length;i++)
                    g.FillRectangle(i%2==0?primary:secondary,segments[i]);
            }
            finally { g.Restore(saved); }
        },CapriPossessionPolicy.BorderAlpha(elapsed,tuning));
    }
    protected override void Dispose(bool disposing)
    {
        if(disposing) surface.Dispose();
        base.Dispose(disposing);
    }
}
