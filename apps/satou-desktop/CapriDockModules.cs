using System;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

// Only screen geometry. The core dock's bounds never change when a module opens.
internal static class CapriDockPanelPlacement
{
    internal static Rectangle Above(Rectangle dock,Size wanted,Rectangle work)
    {
        if(wanted.Width<=0||wanted.Height<=0||work.Width<180||
            dock.Top-work.Top<wanted.Height+6)return Rectangle.Empty;
        int width=Math.Min(wanted.Width,work.Width);
        int x=Math.Clamp(dock.Left+(dock.Width-width)/2,work.Left,work.Right-width);
        return new Rectangle(x,dock.Top-wanted.Height-6,width,wanted.Height);
    }
}
internal sealed class CapriDockModuleForm:Form
{
    private readonly bool passive;
    internal CapriDockModuleForm(bool passive)
    {
        this.passive=passive;
        FormBorderStyle=FormBorderStyle.None;
        ShowInTaskbar=false;StartPosition=FormStartPosition.Manual;
        AutoScaleMode=AutoScaleMode.None;Padding=new Padding(2);
        KeyPreview=true;
        KeyDown+=(_,e)=>{if(e.KeyCode==Keys.Escape){e.SuppressKeyPress=true;Hide();}};
    }
    protected override bool ShowWithoutActivation=>passive;
    internal void ApplyPalette(DockVisualStyle style)
    {
        BackColor=style.RailPrimary;ForeColor=style.Text;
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
        Walk(this);
    }
    internal bool PlaceAbove(Form dock,Size wanted)
    {
        var rect=CapriDockPanelPlacement.Above(dock.Bounds,wanted,Screen.FromControl(dock).WorkingArea);
        if(rect.IsEmpty){Hide();return false;}
        Bounds=rect;TopMost=dock.TopMost;
        return true;
    }
}
