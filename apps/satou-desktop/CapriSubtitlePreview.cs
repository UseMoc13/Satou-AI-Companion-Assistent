using System;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

// A local diagram of the current working area, not a screenshot. Drag only
// in Settings; the live subtitle remains click-through and never takes focus.
internal sealed class CapriSubtitlePreview : Panel
{
    internal const string Sample="Hei, sedang apa? Aku ingin menemanimu hari ini.";
    internal event Action<Point>? PositionChanged;
    private Rectangle work, face, caption;
    private CapriFaceCaptionOptions options;
    private float scale;
    private PointF origin;
    private bool dragging;
    private Point start;
    private Rectangle initial;
    internal CapriSubtitlePreview() { DoubleBuffered=true; ResizeRedraw=true; }
    internal void UpdatePreview(Rectangle area,int width,int position,CapriFaceCaptionOptions next)
    {
        work=area; options=next;
        CapriFaceExpressionPolicy.TryLiveBounds(work,width,position,default,default,out face);
        if(!dragging) ComputeCaption();
        Invalidate();
    }
    private void ComputeCaption()
    {
        caption=Rectangle.Empty;
        if(face.IsEmpty || !options.Enabled) return;
        int width=Math.Min(options.Width,work.Width-16);
        if(width<80) return;
        int height=CapriLiveSubtitleOverlay.MeasureHeight(Sample,options,width);
        CapriFaceCaptionPolicy.TryBounds(work,face,options,height,default,default,out caption);
    }
    private RectangleF Map(Rectangle r) => new(origin.X+(r.Left-work.Left)*scale,
        origin.Y+(r.Top-work.Top)*scale,r.Width*scale,r.Height*scale);
    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        if(work.Width<=0 || work.Height<=0 || ClientSize.Width<20 || ClientSize.Height<20) return;
        scale=Math.Min((ClientSize.Width-20)/(float)work.Width,(ClientSize.Height-20)/(float)work.Height);
        origin=new((ClientSize.Width-work.Width*scale)/2,(ClientSize.Height-work.Height*scale)/2);
        var display=Map(work);
        e.Graphics.FillRectangle(Brushes.DimGray,display);
        e.Graphics.DrawRectangle(Pens.Gray,display.X,display.Y,display.Width,display.Height);
        if(!face.IsEmpty)
        {
            var f=Map(face);
            using var green=new SolidBrush(CapriFaceExpressionPolicy.EyePanelColor);
            e.Graphics.FillRectangle(green,f.X,f.Y+f.Height*80/920,f.Width,f.Height*342/920);
            e.Graphics.DrawLine(Pens.White,f.X+f.Width*.3f,f.Y+f.Height*.65f,f.Right-f.Width*.3f,f.Y+f.Height*.65f);
        }
        if(caption.IsEmpty)
        {
            if(options.Enabled) e.Graphics.DrawString("Tidak ada ruang preview; ubah posisi.",Font,Brushes.White,display.Location);
            return;
        }
        var r=Map(caption);
        var state=e.Graphics.Save();
        e.Graphics.TranslateTransform(r.X,r.Y);e.Graphics.ScaleTransform(scale,scale);
        CapriLiveSubtitleOverlay.DrawCaption(e.Graphics,Sample,options,caption.Width,caption.Height);
        e.Graphics.Restore(state);
        e.Graphics.DrawRectangle(Pens.White,r.X,r.Y,r.Width,r.Height);
    }
    protected override void OnMouseDown(MouseEventArgs e)
    {
        base.OnMouseDown(e);
        if(e.Button!=MouseButtons.Left || caption.IsEmpty || scale<=0 || !Map(caption).Contains(e.Location)) return;
        dragging=true; start=e.Location; initial=caption; Capture=true; Cursor=Cursors.SizeAll;
    }
    protected override void OnMouseMove(MouseEventArgs e)
    {
        base.OnMouseMove(e);
        if(!dragging || scale<=0) return;
        int x=initial.X+(int)Math.Round((e.X-start.X)/scale);
        int y=initial.Y+(int)Math.Round((e.Y-start.Y)/scale);
        caption=new Rectangle(Math.Clamp(x,work.Left+8,work.Right-initial.Width-8),
            Math.Clamp(y,work.Top+8,work.Bottom-initial.Height-8),initial.Width,initial.Height);
        Invalidate();
    }
    protected override void OnMouseUp(MouseEventArgs e)
    {
        base.OnMouseUp(e);
        if(!dragging || e.Button!=MouseButtons.Left) return;
        dragging=false; Capture=false; Cursor=Cursors.Default;
        PositionChanged?.Invoke(CapriFaceCaptionPolicy.FreeOffset(work,caption));
        ComputeCaption(); Invalidate();
    }
    protected override void OnMouseCaptureChanged(EventArgs e)
    {
        base.OnMouseCaptureChanged(e);
        if(dragging && !Capture) { dragging=false; Cursor=Cursors.Default; ComputeCaption(); Invalidate(); }
    }
}
