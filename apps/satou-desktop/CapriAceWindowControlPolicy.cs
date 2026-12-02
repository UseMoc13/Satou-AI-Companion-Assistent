using System;
using System.IO;
using System.Drawing;
using System.Globalization;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

// Commands are constrained to the currently attached window; no fuzzy search
// over other processes, arbitrary handles, or executable paths.
internal static class CapriAceWindowControlPolicy
{
    internal const int TimeoutMs=8000;
    internal static string App(string name)=>CapriAcePossessionPolicy.Normalize(name.Trim().ToLowerInvariant() switch
        {"notpad" or "noteped"=>"notepad","fire fox"=>"firefox",_=>name});
    internal static bool TryWire(string? wire,out string action,out string app)
    {
        action=app="";
        if(string.IsNullOrEmpty(wire)||wire.Length>80||!wire.StartsWith("window:",StringComparison.Ordinal))return false;
        var parts=wire.Split(':');
        if(parts.Length!=3 || (parts[1] is not ("maximize" or "minimize" or "restore" or "close") && !IsGeometry(parts[1])))return false;
        if(parts[2]!="current" && (parts[2].Length==0 || App(parts[2])!=parts[2]))return false;
        action=parts[1];app=parts[2];return true;
    }
    internal static bool TryParse(string? text,out string wire)
    {
        wire="";
        if(string.IsNullOrWhiteSpace(text)||text.Length>160)return false;
        foreach(char c in text)if(char.IsControl(c))return false;
        string value=text.Trim().ToLowerInvariant();
        if(value.StartsWith("/avatar window:",StringComparison.Ordinal))
        {wire=value[8..];return TryWire(wire,out _,out _);}
        if(value.EndsWith("?"))return false;
        if(value.StartsWith("capri,")||value.StartsWith("capri "))value=value[6..].Trim();
        foreach(string prefix in new[]{"bisa tolong ","tolong ","mohon ","coba "})
            if(value.StartsWith(prefix,StringComparison.Ordinal)){value=value[prefix.Length..].Trim();break;}
        value=Regex.Replace(value.TrimEnd('.','!').Trim(),@" +"," ");
        foreach(string suffix in new[]{" dong"," ya"," please"})
            if(value.EndsWith(suffix,StringComparison.Ordinal)){value=value[..^suffix.Length].Trim();break;}
        string geometry=value switch
        {
            "geser jendela ke kiri" or "geser ke kiri" => "move-left",
            "geser jendela ke kanan" or "geser ke kanan" => "move-right",
            "geser jendela ke atas" or "geser ke atas" => "move-up",
            "geser jendela ke bawah" or "geser ke bawah" => "move-down",
            "snap kiri" or "snap jendela ke kiri" => "snap-left",
            "snap kanan" or "snap jendela ke kanan" => "snap-right",
            "tengahkan jendela" or "pusatkan jendela" => "center",
            _ => ""
        };
        if(geometry.Length==0)
        {
            var size=Regex.Match(value,@"^(?:ubah ukuran jendela|resize jendela) (?:jadi |ke )?([0-9]{3,4}) *x *([0-9]{3,4})$");
            if(size.Success)geometry="resize-"+size.Groups[1].Value+"x"+size.Groups[2].Value;
        }
        if(geometry.Length>0)
        {
            wire="window:"+geometry+":current";
            return TryWire(wire,out _,out _);
        }
        var match=Regex.Match(value,@"^(kembalikan ukuran|ukuran normal|perbesar|besarkan|maximize|maksimalkan|kecilkan|perkecil|minimize|minimalkan|restore|tutup|close)(?: (.+))?$");
        if(!match.Success)return false;
        string action=match.Groups[1].Value switch
        {"perbesar" or "besarkan" or "maximize" or "maksimalkan"=>"maximize",
         "kecilkan" or "perkecil" or "minimize" or "minimalkan"=>"minimize",
         "kembalikan ukuran" or "ukuran normal" or "restore"=>"restore",_=>"close"};
        string target=match.Groups[2].Value.Trim();
        string app=target is "" or "jendela" or "jendelanya" or "jendela ini" or "window" or "window ini" or "aplikasinya" or "aplikasi ini" or "yang ini" or "yang kamu rasuki" or "jendela yang kamu rasuki" ? "current":"";
        if(app.Length==0)
        {
            foreach(string prefix in new[]{"jendela ","aplikasi ","window "})
                if(target.StartsWith(prefix,StringComparison.Ordinal)){target=target[prefix.Length..];break;}
            app=App(target);
        }
        if(app.Length==0)return false;
        wire="window:"+action+":"+app;return TryWire(wire,out _,out _);
    }
    internal static bool IsGeometry(string action)=>action is "move-left" or "move-right" or "move-up" or "move-down" or "snap-left" or "snap-right" or "center" || TrySize(action,out _,out _);
    private static bool TrySize(string action,out int width,out int height)
    {
        width=height=0;
        var m=Regex.Match(action,@"^resize-([1-9][0-9]{2,3})x([1-9][0-9]{2,3})$");
        return m.Success && int.TryParse(m.Groups[1].Value,NumberStyles.None,CultureInfo.InvariantCulture,out width) &&
            int.TryParse(m.Groups[2].Value,NumberStyles.None,CultureInfo.InvariantCulture,out height) &&
            width>=320 && width<=3840 && height>=240 && height<=2160;
    }
    internal static bool TryGeometry(string action,Rectangle current,Rectangle work,out Rectangle target)
    {
        target=Rectangle.Empty;
        if(!IsGeometry(action) || current.Width<=0 || current.Height<=0 || work.Width<320 || work.Height<240)return false;
        int x=current.X,y=current.Y,w=current.Width,h=current.Height;
        switch(action)
        {
            case "move-left": x-=100;break;
            case "move-right": x+=100;break;
            case "move-up": y-=100;break;
            case "move-down": y+=100;break;
            case "snap-left": w=work.Width/2;h=work.Height;x=work.Left;y=work.Top;break;
            case "snap-right": w=work.Width-work.Width/2;h=work.Height;x=work.Left+work.Width/2;y=work.Top;break;
            case "center": x=work.Left+(work.Width-w)/2;y=work.Top+(work.Height-h)/2;break;
            default: if(!TrySize(action,out w,out h))return false;break;
        }
        if(w<320 || h<240 || w>work.Width || h>work.Height)return false;
        x=Math.Clamp(x,work.Left,work.Right-w);y=Math.Clamp(y,work.Top,work.Bottom-h);
        target=new Rectangle(x,y,w,h);
        return work.Contains(target);
    }
    internal static bool GeometryMatches(Rectangle actual,Rectangle expected)=>
        !actual.IsEmpty && !expected.IsEmpty && Math.Abs((long)actual.X-expected.X)<=4 &&
        Math.Abs((long)actual.Y-expected.Y)<=4 && Math.Abs((long)actual.Width-expected.Width)<=4 &&
        Math.Abs((long)actual.Height-expected.Height)<=4;
    internal static bool Matches(string app,string current)=>app=="current"||app==current;
    internal static bool Satisfied(string action,string state)=>action switch
    {"maximize"=>state=="maximized","minimize"=>state=="minimized","restore"=>state=="normal","close"=>state=="closed",_=>false};
    internal static string PathFor(string root)=>Path.Combine(root,"workspace","avatar","capri-possessed-window-control-v1.txt");
    internal static bool Load(string? root)
    {
        if(string.IsNullOrWhiteSpace(root))return false;
        try
        {
            string path=PathFor(root);
            return CapriHeadPatPreferences.SafePath(path) && File.Exists(path) &&
                new FileInfo(path).Length==4 && File.ReadAllText(path)=="true";
        }
        catch(Exception ex) when(ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException){return false;}
    }
    internal static bool Save(string? root,bool enabled)=>!string.IsNullOrWhiteSpace(root) &&
        CapriHeadPatPreferences.SaveText(PathFor(root),enabled?"true":"false");
}
