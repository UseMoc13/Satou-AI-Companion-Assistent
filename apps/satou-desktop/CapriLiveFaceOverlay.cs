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

    internal bool Present(Bitmap frame, Bitmap mouth, byte opacity = 255, string effect = "fade", int intensity = 1, Rectangle[]? visibleFragments = null, int ambientKind = 0, int peekStep = 0, CapriAceFaceFrame ace = default, Bitmap? wink = null, Bitmap? baseEyes = null, Bitmap? baseMouth = null, Rectangle? settleBounds = null)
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
            if(ambientKind==0 && !ace.Active && settleBounds is { } settled &&
                settled.Width>0 && settled.Height>0 && main.Contains(settled))main=settled;
            if(ace.Active && ambientKind==0) DrawAceFace(g,frame,mouth,main,ace,wink,baseEyes,baseMouth);
            else
            {
                g.DrawImage(frame, main,new Rectangle(0,0,frame.Width,frame.Height),GraphicsUnit.Pixel);
                g.DrawImage(mouth, main,new Rectangle(0,0,mouth.Width,mouth.Height),GraphicsUnit.Pixel);
            }
            if(ambientKind==1)
                g.DrawImage(frame,CapriPossessionPolicy.AmbientEyes(Size),
                    CapriPossessionPolicy.AmbientEyeSource(frame.Size),GraphicsUnit.Pixel);
            }
            finally { g.Restore(state); }
        },opacity);
    }


    // All drawing is clipped to the existing native surface. No new HWNDs,
    // capture, pointer input, window movement, or tick-created bitmaps.
    private static void DrawAceFace(Graphics g,Bitmap eyes,Bitmap mouth,Rectangle main,CapriAceFaceFrame ace,Bitmap? wink,Bitmap? baseEyes,Bitmap? baseMouth)
    {
        var src=new Rectangle(Point.Empty,eyes.Size);
        var lipSrc=new Rectangle(Point.Empty,mouth.Size);
        double pulse=CapriAceFacePolicy.Pulse(ace);
        var saved=g.Save();
        try
        {
            g.SetClip(main,CombineMode.Intersect);
            void Pair(Rectangle dst)
            {
                g.DrawImage(eyes,dst,src,GraphicsUnit.Pixel);
                g.DrawImage(mouth,dst,lipSrc,GraphicsUnit.Pixel);
            }
            if(ace.Effect=="fragment")
            {
                for(int i=0;i<8;i++)
                {
                    var band=Rectangle.FromLTRB(main.Left,main.Top+i*main.Height/8,main.Right,main.Top+(i+1)*main.Height/8);
                    var state=g.Save();
                    try {g.SetClip(band,CombineMode.Intersect);var dst=main;dst.Offset(CapriAceFacePolicy.BandShift(i,ace,main.Width),0);Pair(dst);}
                    finally {g.Restore(state);}
                }
                return;
            }
            if(ace.Effect=="dissolve")
            {
                using var region=new Region();region.MakeEmpty();
                for(int i=0;i<64;i++) if(CapriAceFacePolicy.TileVisible(i,ace))
                    region.Union(Rectangle.FromLTRB(main.Left+(i%8)*main.Width/8,main.Top+(i/8)*main.Height/8,
                        main.Left+(i%8+1)*main.Width/8,main.Top+(i/8+1)*main.Height/8));
                g.SetClip(region,CombineMode.Intersect);Pair(main);return;
            }
            if(ace.Effect=="expand")
            {
                int extra=(int)Math.Round(main.Width*.18*pulse);
                var expanded=main;expanded.Inflate(extra,0);
                g.DrawImage(eyes,expanded,src,GraphicsUnit.Pixel);
                g.DrawImage(mouth,main,lipSrc,GraphicsUnit.Pixel);return;
            }
            if(ace.Effect=="morph")
            {
                using var attrs=new System.Drawing.Imaging.ImageAttributes();
                void Blend(Bitmap bitmap,float alpha)
                {
                    attrs.SetColorMatrix(new System.Drawing.Imaging.ColorMatrix {Matrix33=alpha});
                    g.DrawImage(bitmap,main,0,0,bitmap.Width,bitmap.Height,GraphicsUnit.Pixel,attrs);
                }
                if(baseEyes!=null && baseMouth!=null)
                {
                    Blend(baseEyes,(float)(1-pulse));Blend(baseMouth,(float)(1-pulse));
                }
                Blend(eyes,(float)pulse);Blend(mouth,(float)pulse);return;
            }
            if(ace.Effect=="echo")
            {
                using var attrs=new System.Drawing.Imaging.ImageAttributes();
                var matrix=new System.Drawing.Imaging.ColorMatrix {Matrix33=(float)(.30*pulse)};
                attrs.SetColorMatrix(matrix);
                for(int side=-1;side<=1;side+=2)
                {
                    var echo=main;echo.Inflate(-main.Width/7,-main.Height/7);
                    echo.Offset(side*main.Width/7,main.Height/12);
                    g.DrawImage(eyes,echo,0,0,eyes.Width,eyes.Height,GraphicsUnit.Pixel,attrs);
                    g.DrawImage(mouth,echo,0,0,mouth.Width,mouth.Height,GraphicsUnit.Pixel,attrs);
                }
                var center=main;center.Inflate(-main.Width/10,-main.Height/10);Pair(center);return;
            }
            if(ace.Effect=="wink" && wink!=null)
            {
                // Compose halves independently: transparent blink pixels must
                // not leave the original open eye underneath.
                for(int side=0;side<2;side++)
                {
                    var state=g.Save();
                    try
                    {
                        int split=main.Left+main.Width/2;
                        var half=side==0?Rectangle.FromLTRB(main.Left,main.Top,split,main.Bottom):
                            Rectangle.FromLTRB(split,main.Top,main.Right,main.Bottom);
                        g.SetClip(half,CombineMode.Intersect);
                        g.DrawImage(side==0?wink:eyes,main,src,GraphicsUnit.Pixel);
                    }
                    finally{g.Restore(state);}
                }
                g.DrawImage(mouth,main,lipSrc,GraphicsUnit.Pixel);
                return;
            }
            Pair(main);
            if(ace.Effect=="multi-eye")
            {
                var eyeSrc=CapriPossessionPolicy.AmbientEyeSource(eyes.Size);
                int w=main.Width/3,h=Math.Max(1,main.Height/8);
                g.DrawImage(eyes,new Rectangle(main.Left+main.Width/12,main.Bottom-h-main.Height/20,w,h),eyeSrc,GraphicsUnit.Pixel);
                g.DrawImage(eyes,new Rectangle(main.Right-w-main.Width/12,main.Bottom-h-main.Height/20,w,h),eyeSrc,GraphicsUnit.Pixel);
            }
            if(ace.Effect=="scan")
            {
                int y=main.Top+(int)(main.Height*ace.Progress);
                using var brush=new SolidBrush(Color.FromArgb(120,2,250,149));
                g.FillRectangle(brush,main.Left,y,main.Width,Math.Max(2,main.Height/30));
            }
            string symbol=ace.Effect switch {"heart"=>"♥","question"=>"?","sleep"=>"Zz",_=>""};
            if(symbol.Length>0)
            {
                using var brush=new SolidBrush(Color.FromArgb(235,2,250,149));
                using var font=new Font(FontFamily.GenericSansSerif,Math.Max(9,main.Width/10f),FontStyle.Bold,GraphicsUnit.Pixel);
                g.DrawString(symbol,font,brush,main.Left+main.Width*.72f,main.Top+main.Height*.02f);
            }
        }
        finally {g.Restore(saved);}
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing) surface.Dispose();
        base.Dispose(disposing);
    }
}
