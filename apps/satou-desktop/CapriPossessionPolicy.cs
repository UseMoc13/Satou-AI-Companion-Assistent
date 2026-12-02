using System;
using System.Drawing;

namespace Satou.Desktop;

// Fixed-size, visual-only possession. No native window mutations.
internal static class CapriPossessionPolicy
{
    internal const int SelectDelayMs=3000;
    internal const int Margin=16;
    internal static bool SameTarget(uint pid,uint thread,uint currentPid,uint currentThread) =>
        pid!=0 && thread!=0 && pid==currentPid && thread==currentThread;
    internal static bool TryBounds(Rectangle window,Rectangle work,Size face,Rectangle dock,out Rectangle bounds)
    {
        bounds=Rectangle.Empty;
        if(face.Width<=0 || face.Height<=0 || face.Width>480 || face.Height>480 ||
            window.IsEmpty || work.IsEmpty) return false;
        var visible=Rectangle.Intersect(window,work);
        if(visible.Width<face.Width+2*Margin || visible.Height<face.Height+2*Margin) return false;
        var right=new Rectangle(visible.Right-Margin-face.Width,visible.Top+Margin,face.Width,face.Height);
        var left=new Rectangle(visible.Left+Margin,visible.Top+Margin,face.Width,face.Height);
        if(!right.IntersectsWith(dock)) { bounds=right; return true; }
        if(!left.IntersectsWith(dock)) { bounds=left; return true; }
        return false;
    }
    internal static bool MayDisplay(bool foreground,bool occluded) => foreground && !occluded;
}
