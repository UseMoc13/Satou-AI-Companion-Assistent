using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;
namespace Satou.Desktop;
internal sealed class CapriDockToolTile:Button
{
    private readonly string kind;
    internal CapriDockToolTile(string label,string kind)
    {
        Text=label;AccessibleName=label;this.kind=kind;
        FlatStyle=FlatStyle.Flat;Cursor=Cursors.Hand;
        SetStyle(ControlStyles.UserPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.ResizeRedraw,true);
    }
    protected override void OnPaint(PaintEventArgs e)
    {
        var g=e.Graphics;g.SmoothingMode=SmoothingMode.AntiAlias;
        g.Clear(Parent?.BackColor??BackColor);
        using var b=new SolidBrush(ClientRectangle.Contains(PointToClient(MousePosition))?ControlPaint.Light(BackColor):BackColor);
        using var edge=new Pen(FlatAppearance.BorderColor,1.5f);
        using var path=new GraphicsPath();
        var rect=new Rectangle(1,1,Math.Max(1,Width-3),Math.Max(1,Height-3));
        int r=Math.Min(9,Math.Min(rect.Width,rect.Height)/2);
        if(r<1)return;
        path.AddArc(rect.X,rect.Y,2*r,2*r,180,90);path.AddArc(rect.Right-2*r,rect.Y,2*r,2*r,270,90);
        path.AddArc(rect.Right-2*r,rect.Bottom-2*r,2*r,2*r,0,90);path.AddArc(rect.X,rect.Bottom-2*r,2*r,2*r,90,90);path.CloseFigure();
        g.FillPath(b,path);g.DrawPath(edge,path);
        float x=Width/2f,y=Height*.36f,k=Math.Min(Width,Height)*.19f;
        using var p=new Pen(ForeColor,2.2f){StartCap=LineCap.Round,EndCap=LineCap.Round,LineJoin=LineJoin.Round};
        if(kind=="pc"){g.DrawRectangle(p,x-k,y-k*.7f,k*2,k*1.4f);g.DrawLine(p,x,y+k*.7f,x,y+k);g.DrawLine(p,x-k*.55f,y+k,x+k*.55f,y+k);}
        else if(kind=="find"){g.DrawEllipse(p,x-k,y-k,k*1.5f,k*1.5f);g.DrawLine(p,x+k*.25f,y+k*.25f,x+k,y+k);}
        else if(kind=="dictation"){g.DrawRectangle(p,x-k*.35f,y-k,k*.7f,k*1.4f);g.DrawArc(p,x-k*.75f,y-k*.35f,k*1.5f,k*1.25f,0,180);g.DrawLine(p,x,y+k*.9f,x,y+k*1.2f);}
        else if(kind=="gesture"){g.DrawLines(p,new[]{new PointF(x-k*.8f,y),new PointF(x-k*.8f,y-k*.35f),new PointF(x-k*.4f,y-k*.2f),new PointF(x-k*.4f,y-k),new PointF(x,y-k),new PointF(x,y-k*.3f),new PointF(x+k*.4f,y-k*.65f),new PointF(x+k*.8f,y-k*.3f),new PointF(x+k*.8f,y+k*.35f),new PointF(x+k*.35f,y+k),new PointF(x-k*.3f,y+k),new PointF(x-k*.8f,y)});}
        else {for(int i=0;i<4;i++){float sx=i%2==0?-1:1,sy=i/2==0?-1:1;g.DrawLines(p,new[]{new PointF(x+sx*k*.45f,y+sy*k),new PointF(x+sx*k,y+sy*k),new PointF(x+sx*k,y+sy*k*.45f)});}
            if(kind=="screen")g.DrawEllipse(p,x-k*.45f,y-k*.45f,k*.9f,k*.9f);
            else{g.DrawLine(p,x-k*.45f,y-k*.5f,x+k*.45f,y-k*.5f);g.DrawLine(p,x,y-k*.5f,x,y+k*.5f);}}
        TextRenderer.DrawText(g,Text,Font,new Rectangle(2,(int)(Height*.64),Math.Max(1,Width-4),Math.Max(1,(int)(Height*.33))),ForeColor,TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.EndEllipsis);
    }
    protected override void OnMouseEnter(EventArgs e){base.OnMouseEnter(e);Invalidate();}
    protected override void OnMouseLeave(EventArgs e){base.OnMouseLeave(e);Invalidate();}
}
