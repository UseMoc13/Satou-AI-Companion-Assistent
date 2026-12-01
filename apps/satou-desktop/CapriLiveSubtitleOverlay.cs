using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

// Dedicated click-through caption; text is display only, not a chat message.
internal sealed class CapriLiveSubtitleOverlay : Form
{
    private readonly RadialLayeredSurface surface = new();
    internal CapriLiveSubtitleOverlay(Rectangle bounds, bool topmost)
    {
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        AutoScaleMode = AutoScaleMode.None;
        ShowInTaskbar = false; TopMost = topmost; Bounds = bounds;
        SetStyle(ControlStyles.Opaque | ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint, true);
    }
    protected override bool ShowWithoutActivation => true;
    protected override CreateParams CreateParams
    {
        get { var p=base.CreateParams; p.ExStyle |= 0x00080000 | 0x00000020 | 0x08000000 | 0x00000080; return p; }
    }
    protected override void OnPaintBackground(PaintEventArgs e) { }
    protected override void OnPaint(PaintEventArgs e) { }

    internal bool Present(string text, CapriFaceCaptionOptions options)
    {
        return surface.Render(this, g => {
            using var font = new Font("Segoe UI", options.Font, FontStyle.Regular, GraphicsUnit.Pixel);
            using var format = new StringFormat { Alignment=StringAlignment.Center,
                LineAlignment=StringAlignment.Center, Trimming=StringTrimming.EllipsisWord,
                FormatFlags=StringFormatFlags.LineLimit };
            var rect = new RectangleF(1,1,Width-2,Height-2);
            if (options.Style != "text")
            {
                using var fill = new SolidBrush(Color.FromArgb(225,25,15,32));
                using var border = new Pen(Color.FromArgb(235,255,65,149),1);
                if (options.Style == "round")
                {
                    float d = Math.Min(18,Math.Min(rect.Width,rect.Height));
                    using var path = new GraphicsPath();
                    path.AddArc(rect.Left,rect.Top,d,d,180,90);
                    path.AddArc(rect.Right-d,rect.Top,d,d,270,90);
                    path.AddArc(rect.Right-d,rect.Bottom-d,d,d,0,90);
                    path.AddArc(rect.Left,rect.Bottom-d,d,d,90,90);
                    path.CloseFigure();
                    g.FillPath(fill,path); g.DrawPath(border,path);
                }
                else { g.FillRectangle(fill,rect); g.DrawRectangle(border,rect.X,rect.Y,rect.Width,rect.Height); }
            }
            var textRect = new RectangleF(10,6,Width-20,Height-12);
            if (options.Style == "text")
            {
                using var shadow = new SolidBrush(Color.FromArgb(235,0,0,0));
                for(int dx=-1;dx<=1;dx++) for(int dy=-1;dy<=1;dy++)
                    if(dx!=0 || dy!=0) g.DrawString(text,font,shadow,
                        new RectangleF(textRect.X+dx,textRect.Y+dy,textRect.Width,textRect.Height),format);
            }
            g.DrawString(text,font,Brushes.White,textRect,format);
        });
    }
    protected override void Dispose(bool disposing)
    {
        if(disposing) surface.Dispose();
        base.Dispose(disposing);
    }
}
