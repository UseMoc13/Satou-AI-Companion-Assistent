using System;
using System.Drawing;

namespace Satou.Desktop;

// Source-frame coordinates, independent of desktop scaling/physics.
// Diagnostic only: rectangular layers cannot erase baked facial artwork.
internal static class CapriBodyCalibrationPolicy
{
    internal static bool TryClip(int pose,bool mirror,int frame,out string clip,out Size size)
    {
        clip=""; size=Size.Empty;
        if(frame is <0 or >=60) return false;
        switch(pose)
        {
            case 0: clip="idle"; size=new(116,384); break;
            case 1: clip="perch"; size=new(196,384); break;
            case 2: clip="laydown"; size=new(372,250); break;
            default: return false;
        }
        if(mirror) clip+="_flipped";
        return true;
    }

    internal static bool ValidLayer(Size cell,Rectangle layer) =>
        cell.Width is >=64 and <=500 && cell.Height is >=120 and <=600 &&
        layer.X>=0 && layer.Y>=0 && layer.Width>=1 && layer.Height>=1 &&
        layer.X<=cell.Width && layer.Y<=cell.Height &&
        layer.Width<=cell.Width-layer.X && layer.Height<=cell.Height-layer.Y;

    internal static Rectangle Mirror(Size cell,Rectangle layer) =>
        ValidLayer(cell,layer) ? new(cell.Width-layer.Right,layer.Y,layer.Width,layer.Height) : Rectangle.Empty;

    internal static bool ValidPlacement(Size cell,Rectangle eyes,Rectangle mouth,int opacity) =>
        ValidLayer(cell,eyes) && ValidLayer(cell,mouth) && opacity is >=0 and <=100;

    // Only a generic starting point for experimentation, NOT a calibrated head.
    internal static (Rectangle Eyes,Rectangle Mouth) Draft(Size cell)
    {
        int width=Math.Max(1,cell.Width/3), x=(cell.Width-width)/2;
        return (new(x,cell.Height/5,width,Math.Max(1,width/3)),
            new(x,cell.Height/5+width/3+2,width,Math.Max(1,width/3)));
    }
}
