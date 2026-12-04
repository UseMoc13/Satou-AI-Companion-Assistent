using System;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

// Pure local classification. AUMID is not necessarily an executable name.
// Never interpret it as a command, path to open, or website identity.
internal static class CapriMediaPolicy
{
    internal static string Kind(string? id)
    {
        var s=(id??"").Trim().ToLowerInvariant();
        if(s.Length==0)return "";
        if(s=="spotify"||s=="spotify.exe"||s.StartsWith("spotifyab.spotifymusic_"))return "Spotify";
        if(s=="308046b0af4a39cb")return "Firefox";
        if(Regex.IsMatch(s,@"\A[0-9a-f]{16}\z"))return "Browser media";
        foreach(var name in new[]{"firefox","chrome","msedge","brave","opera","vivaldi","waterfox","chromium"})
            if(s==name||s==name+".exe"||s.StartsWith(name+".")||s.StartsWith(name+"-")||
                s.StartsWith(name+"_")||s.StartsWith("mozilla."+name)||s.StartsWith("microsoft."+name))
                return name switch {"msedge"=>"Edge","firefox"=>"Firefox","chrome"=>"Chrome","brave"=>"Brave","opera"=>"Opera","vivaldi"=>"Vivaldi",_=>"Browser media"};
        if(s.Contains("zunemusic")||s.Contains("windowsmediaplayer"))return "Media Player";
        if(s=="vlc.exe"||s.StartsWith("videolan.vlc"))return "VLC";
        if(s=="itunes.exe"||s.Contains("appleinc.itunes"))return "iTunes";
        return "Windows media";
    }
    internal static bool Permits(string? id,DockPreferences p)
    {
        if(!p.MusicEnabled)return false;
        return Kind(id) switch {
            ""=>false,"Spotify"=>p.MusicSpotify,
            "Firefox" or "Chrome" or "Edge" or "Brave" or "Opera" or "Vivaldi" or "Browser media"=>p.MusicBrowser,
            _=>p.MusicOther
        };
    }
    internal static long SeekTicks(long start,long end,double fraction)
    {
        if(start<0||end<=start||!double.IsFinite(fraction))return -1;
        return start+(long)((end-start)*Math.Clamp(fraction,0,1));
    }
}
