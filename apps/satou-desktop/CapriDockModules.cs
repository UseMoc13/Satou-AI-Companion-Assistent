using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

internal sealed class CapriDockModuleForm:Form
{
    private readonly bool passive;
    private bool musicChrome;
    private DockVisualStyle palette=DockVisualStyle.ForTheme("dark");
    internal void UseMusicChrome()
    {
        musicChrome=true;Padding=new Padding(5,7,5,7);
        UpdateMusicRegion();
        SetStyle(ControlStyles.AllPaintingInWmPaint|ControlStyles.OptimizedDoubleBuffer|
            ControlStyles.UserPaint|ControlStyles.ResizeRedraw,true);
    }
    private Point[] MusicOutline(int inset)
    {
        int right = ClientSize.Width - inset;
        int bottom = ClientSize.Height - inset;
        int corner = palette.Angular ? 8 : 4;
        return new[]
        {
            new Point(inset + corner, inset), new Point(right - corner, inset),
            new Point(right, inset + corner), new Point(right, bottom - corner),
            new Point(right - corner, bottom), new Point(inset + corner, bottom),
            new Point(inset, bottom - corner), new Point(inset, inset + corner)
        };
    }

    private void UpdateMusicRegion()
    {
        if (!musicChrome) return;
        var previousRegion = Region;
        if (ClientSize.Width >= 18 && ClientSize.Height >= 18)
        {
            using var path = new GraphicsPath();
            path.AddPolygon(MusicOutline(0));
            Region = new Region(path);
        }
        else Region = null;
        previousRegion?.Dispose();
    }

    protected override void OnSizeChanged(EventArgs e)
    {
        UpdateMusicRegion();
        base.OnSizeChanged(e);
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        if(!musicChrome||Width<18||Height<18)return;
        var g=e.Graphics;g.SmoothingMode=SmoothingMode.AntiAlias;
        using var edge=new Pen(palette.Border);
        using var rail=new Pen(palette.RailPrimary,2);
        g.DrawPolygon(edge, MusicOutline(1));
        g.DrawLine(rail,12,4,Width-13,4);
        g.DrawLine(rail,12,Height-5,Width-13,Height-5);
    }
    internal CapriDockModuleForm(bool passive)
    {
        this.passive=passive;
        FormBorderStyle=FormBorderStyle.None;
        ShowInTaskbar=false;StartPosition=FormStartPosition.Manual;
        AutoScaleMode=AutoScaleMode.None;Padding=new Padding(2);
        KeyPreview=true;
        if(!passive)KeyDown+=(_,e)=>{if(e.KeyCode==Keys.Escape){e.SuppressKeyPress=true;Hide();}};
    }
    protected override bool ShowWithoutActivation=>passive;
    protected override CreateParams CreateParams
    {
        get
        {
            var cp=base.CreateParams;
            if(passive)cp.ExStyle|=0x08000000; // WS_EX_NOACTIVATE
            return cp;
        }
    }
    protected override void WndProc(ref Message m)
    {
        if(passive&&m.Msg==0x0021){m.Result=new IntPtr(3);return;} // MA_NOACTIVATE
        base.WndProc(ref m);
    }
    internal void ApplyPalette(DockVisualStyle style)
    {
        bool shapeChanged = palette.Angular != style.Angular;
        palette=style;
        if (shapeChanged) UpdateMusicRegion();
        BackColor=musicChrome?style.ShellBase:style.RailPrimary;ForeColor=style.Text;
        void Walk(Control parent)
        {
            foreach(Control ctl in parent.Controls)
            {
                ctl.BackColor=ctl is Button?style.ButtonFill:style.ShellBase;
                ctl.ForeColor=style.Text;
                if(ctl is Button b){b.FlatStyle=FlatStyle.Flat;b.FlatAppearance.BorderColor=style.ButtonBorder;}
                Walk(ctl);
            }
        }
        Walk(this);Invalidate();
    }
    internal bool PlaceAbove(Form dock,Size wanted)
    {
        var rect=CapriDockPanelPlacement.Above(dock.Bounds,wanted,Screen.FromControl(dock).WorkingArea);
        if(rect.IsEmpty){Hide();return false;}
        Bounds=rect;TopMost=dock.TopMost;
        return true;
    }
}
