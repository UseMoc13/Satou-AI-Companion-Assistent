using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Windows.Forms;

namespace Satou.Desktop;

// An isolated comparison panel. Owns its frame and expression layers;
// never borrows a bitmap or sets any state on the live AvatarForm.
internal sealed class CapriBodyCalibrationPreview : Panel
{
    private Bitmap? body, eyes, mouth;
    private Rectangle eyeRect,mouthRect;
    private int opacity=100;
    private bool panel=true,flipFace,outline=true;
    internal CapriBodyCalibrationPreview() { DoubleBuffered=true; ResizeRedraw=true; }
    internal bool LoadFrame(string? root,int pose,bool mirror,int frame,int eye,int lip)
    {
        Release();
        if(string.IsNullOrWhiteSpace(root) ||
            !CapriDesktopAnimations.TryOpen(root,out var animations) || animations==null) return false;
        using(animations)
        {
            body=animations.CalibrationFrame(pose,mirror,frame);
        }
        if(body==null || !CapriFacePreviewAssets.TryLoadPair(root,eye,lip,out eyes,out mouth) ||
            eyes==null || mouth==null) { Release(); return false; }
        Invalidate(); return true;
    }
    internal void SetPlacement(Rectangle eye,Rectangle lip,int alpha,bool green,bool flip,bool guides)
    { eyeRect=eye; mouthRect=lip; opacity=alpha; panel=green; flipFace=flip; outline=guides; Invalidate(); }
    internal void Release()
    {
        body?.Dispose(); eyes?.Dispose(); mouth?.Dispose();
        body=eyes=mouth=null;
        if(!IsDisposed) Invalidate();
    }

    private static void Layer(Graphics g,Bitmap image,Rectangle dest,bool flip,ImageAttributes attrs)
    {
        var points=flip ? new[]{new Point(dest.Right,dest.Top),dest.Location,new Point(dest.Right,dest.Bottom)}
            : new[]{dest.Location,new Point(dest.Right,dest.Top),new Point(dest.Left,dest.Bottom)};
        g.DrawImage(image,points,new Rectangle(Point.Empty,image.Size),GraphicsUnit.Pixel,attrs);
    }
    private void DrawBody(Graphics g,RectangleF region,bool overlay)
    {
        if(body==null) return;
        float scale=Math.Min(region.Width/body.Width,region.Height/body.Height);
        if(scale<=0) return;
        var state=g.Save();
        try
        {
            g.TranslateTransform(region.Left+(region.Width-body.Width*scale)/2,
                region.Top+(region.Height-body.Height*scale)/2);
            g.ScaleTransform(scale,scale);
            g.InterpolationMode=InterpolationMode.NearestNeighbor;
            g.PixelOffsetMode=PixelOffsetMode.Half;
            g.DrawImage(body,new Rectangle(Point.Empty,body.Size),new Rectangle(Point.Empty,body.Size),GraphicsUnit.Pixel);
            if(!overlay || eyes==null || mouth==null ||
                !CapriBodyCalibrationPolicy.ValidPlacement(body.Size,eyeRect,mouthRect,opacity)) return;
            using var attr=new ImageAttributes();
            attr.SetColorMatrix(new ColorMatrix {Matrix33=opacity/100f});
            if(panel)
            {
                using var green=new SolidBrush(Color.FromArgb((int)Math.Round(opacity*2.55),
                    CapriFaceExpressionPolicy.EyePanelColor));
                g.FillRectangle(green,eyeRect);
            }
            Layer(g,eyes,eyeRect,flipFace,attr);
            Layer(g,mouth,mouthRect,flipFace,attr);
            if(outline)
            {
                using var pen=new Pen(Color.White,1/scale);
                pen.DashStyle=DashStyle.Dash;
                g.DrawRectangle(pen,eyeRect); g.DrawRectangle(pen,mouthRect);
            }
        }
        finally { g.Restore(state); }
    }
    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        if(body==null)
        { e.Graphics.DrawString("Muat frame tubuh + wajah terlebih dahulu.",Font,Brushes.White,8,8); return; }
        float w=(ClientSize.Width-24)/2f,h=ClientSize.Height-36;
        if(w<=0 || h<=0) return;
        e.Graphics.DrawString("ASLI",Font,Brushes.White,8,8);
        e.Graphics.DrawString("CALIBRATION",Font,Brushes.White,w+16,8);
        DrawBody(e.Graphics,new RectangleF(8,28,w,h),false);
        DrawBody(e.Graphics,new RectangleF(w+16,28,w,h),true);
    }
    protected override void Dispose(bool disposing)
    { if(disposing) Release(); base.Dispose(disposing); }
}
