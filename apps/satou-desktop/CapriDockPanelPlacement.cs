using System;
using System.Drawing;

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
