using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;

namespace Satou.Desktop;

// Playback drives visual state only, never actual audio or OS movement.
internal static class CapriMusicEnjoymentPolicy
{
    internal static string Mode(bool enabled,bool playing,bool blocked,bool seated,string pose,bool floating,bool perchClip)
    {
        if(!enabled||!playing||blocked)return "";
        if(seated&&pose=="perch"&&perchClip)return "perch";
        if(!seated&&pose=="idle"&&floating)return "float";
        return "";
    }
    internal static PointF FloatAccent(long age,int height)
    {
        double seconds=Math.Max(0,age)/1000.0;
        double blend=Math.Min(1,seconds/.55);
        float scale=Math.Clamp(height/200f,.4f,2.5f);
        return new PointF((float)(Math.Sin(seconds*2*Math.PI/2.4)*3.5*scale*blend),
            (float)(-Math.Sin(seconds*2*Math.PI/1.2)*2.6*scale*blend));
    }
    internal static float NotePhase(long age,int index) =>
        (Math.Max(0,age)+index*600L)%2400/2400f;
}

internal sealed class CapriMusicNotes:IDisposable
{
    private static readonly string[] Names={"01-eighth-cyan.png","02-beamed-lime.png",
        "03-quarter-pink.png","04-sixteenth-violet.png"};
    private readonly Bitmap?[] notes=new Bitmap?[4];
    internal CapriMusicNotes(string? root)
    {
        if(root==null)return;
        var folder=Path.Combine(root,"workspace","avatar","packs","capri-desktop",
            "third_party","capri-desktop","assets","other");
        try
        {
            for(var part=new DirectoryInfo(Path.GetFullPath(folder));part!=null;part=part.Parent)
                if(part.Exists&&(part.Attributes&FileAttributes.ReparsePoint)!=0)return;
            for(int i=0;i<Names.Length;i++)
            {
                var file=new FileInfo(Path.Combine(folder,Names[i]));
                if(!file.Exists||file.Length>2*1024*1024||(file.Attributes&FileAttributes.ReparsePoint)!=0)continue;
                try
                {
                    using var image=Image.FromFile(file.FullName);
                    if(image.Width==256&&image.Height==256)notes[i]=new Bitmap(image);
                }
                catch(Exception ex) when(ex is IOException or UnauthorizedAccessException or ArgumentException or
                    InvalidOperationException or OutOfMemoryException or System.Runtime.InteropServices.ExternalException){}
            }
        }
        catch(Exception ex) when(ex is IOException or UnauthorizedAccessException or ArgumentException){}
    }
    internal void Draw(Graphics g,Rectangle body,Size client,long age)
    {
        if(body.IsEmpty||client.Width<20||client.Height<20)return;
        int size=Math.Clamp((int)Math.Round(body.Height*.19),16,48);
        size=Math.Min(size,Math.Min(client.Width,client.Height));
        using var attrs=new ImageAttributes();
        for(int i=0;i<notes.Length;i++)
        {
            if(notes[i] is not Bitmap note)continue;
            float t=CapriMusicEnjoymentPolicy.NotePhase(age,i);
            float alpha=Math.Clamp(Math.Min(t*5,(1-t)*5),0,1)*.9f;
            if(alpha<.02f)continue;
            int sign=i%2==0?-1:1;
            float cx=body.Left+body.Width*.5f;
            float spread=body.Width*.30f+size*(.45f+t*.45f);
            int x=Math.Clamp((int)(cx+sign*spread+Math.Sin(t*Math.PI*2+i)*size*.14-size*.5),0,client.Width-size);
            int y=Math.Clamp((int)(body.Top+body.Height*.19f-t*size*1.5f+(i/2)*size*.35f),0,client.Height-size);
            attrs.SetColorMatrix(new ColorMatrix{Matrix33=alpha});
            g.DrawImage(note,new Rectangle(x,y,size,size),0,0,note.Width,note.Height,GraphicsUnit.Pixel,attrs);
        }
    }
    public void Dispose(){foreach(var note in notes)note?.Dispose();}
}
