using System;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

// Uses native avatar art, never screenshots or external window content.
internal sealed class CapriMischiefPeekOverlay : Form
{
    private readonly RadialLayeredSurface surface=new();
    internal CapriMischiefPeekOverlay(Rectangle bounds)
    {
        FormBorderStyle=FormBorderStyle.None;
        StartPosition=FormStartPosition.Manual;
        AutoScaleMode=AutoScaleMode.None;
        ShowInTaskbar=false; TopMost=true; Bounds=bounds;
        SetStyle(ControlStyles.Opaque | ControlStyles.AllPaintingInWmPaint |
            ControlStyles.UserPaint,true);
    }
    protected override bool ShowWithoutActivation=>true;
    protected override CreateParams CreateParams
    {
        get { var p=base.CreateParams; p.ExStyle|=0x00080000|0x00000020|0x08000000|0x00000080; return p; }
    }
    protected override void OnPaintBackground(PaintEventArgs e) { }
    protected override void OnPaint(PaintEventArgs e) { }
    internal bool Present(Rectangle clip,Func<Graphics,bool> draw,byte opacity=255)
    {
        bool painted=clip.IsEmpty || clip.Width==0 || clip.Height==0;
        return surface.Render(this,g=>{
            if(clip.Width<=0 || clip.Height<=0) return;
            g.SetClip(clip); painted=draw(g); g.ResetClip();
        },opacity) && painted;
    }
    protected override void Dispose(bool disposing)
    { if(disposing) surface.Dispose(); base.Dispose(disposing); }
}
