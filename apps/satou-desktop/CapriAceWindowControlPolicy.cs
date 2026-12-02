using System;
using System.IO;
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
        if(parts.Length!=3 || parts[1] is not ("maximize" or "minimize" or "restore" or "close"))return false;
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
