using System;
using System.Collections.Generic;
using System.Drawing;
using System.Globalization;

namespace Satou.Desktop;

internal readonly record struct CapriAceWindow(IntPtr Handle,uint Pid,uint Thread,string App,Rectangle Bounds);
internal static class CapriAcePossessionPolicy
{
    internal const int ListLifetimeMs=60000, SelectionTimeoutMs=20000, MaxCandidates=64;
    internal const int ReactionSettleMs=450, ReactionCooldownMs=5000, FollowDwellMs=8000, FollowCooldownMs=60000;
    internal const int ActivationTimeoutMs=8000;
    internal static string ActivationStep(string state,bool focused,bool permitted,bool restored,bool focusRequested)
    {
        if(state is not ("normal" or "maximized" or "minimized"))return "invalid";
        if((restored || focusRequested) && !permitted)return "permission";
        if(state!="minimized" && focused)return "ready";
        if(!permitted)return "permission";
        if(state=="minimized")return focusRequested?"invalid":restored?"wait":"restore";
        return focusRequested?"wait":"focus";
    }
    internal static bool ActivationContextStable(IntPtr origin,IntPtr target,IntPtr foreground)=>
        target!=IntPtr.Zero && (foreground==origin || foreground==target || foreground==IntPtr.Zero);
    // A restored exact target can count as an OS success even when the
    // visual anchor is not safe. Do not continue on user focus changes,
    // cancellation, permission loss, invalid identity, or failed restore.
    internal static bool BulkRestoreVisualRecovery(string reason,string state,bool focused)=>
        focused && state is ("normal" or "maximized") && reason is ("NO_SAFE_BOUNDS" or "ACTIVATION_TIMEOUT");
    internal static string SelectionLabel(CapriAceWindow w)=>w.Bounds.IsEmpty?"minimized":
        $"{w.Bounds.Width}×{w.Bounds.Height} · ({w.Bounds.X},{w.Bounds.Y})";
    internal static bool TransferRoute(bool visible,bool sourceExposed,bool destinationExposed,bool safe,Rectangle from,Rectangle to)=>
        visible && sourceExposed && destinationExposed && safe && from.Width>0 && from.Height>0 &&
        to.Width>0 && to.Height>0 && CapriPossessionPolicy.Center(from)!=CapriPossessionPolicy.Center(to);
    internal static string WindowReaction(Rectangle prior,Rectangle current,bool wasFocused,bool focused)
    {
        if(prior.IsEmpty || current.IsEmpty)return "";
        if(prior.Size!=current.Size)return "resize";
        if(prior.Location!=current.Location)return "move";
        return !wasFocused && focused?"focus":"";
    }
    internal static int ReactionKind(string change,bool multi,bool peek,bool border)=>
        change is "move" or "resize"?border?3:peek?2:multi?1:0:
        change=="focus"?peek?2:multi?1:border?3:0:0;
    internal static bool ReactionReady(long now,long changedAt,long nextAllowed)=>
        changedAt>=0 && now>=changedAt && now-changedAt>=ReactionSettleMs && now>=nextAllowed;
    internal static bool FollowReady(bool enabled,bool safe,bool sameCandidate,long now,long since,long nextAllowed)=>
        enabled && safe && sameCandidate && since>=0 && now>=since && now-since>=FollowDwellMs && now>=nextAllowed;
    internal static string Normalize(string name)
    {
        string value=name.Trim().ToLowerInvariant();
        if(value.EndsWith(".exe",StringComparison.Ordinal))value=value[..^4];
        value=value switch {"file explorer"=>"explorer","windows explorer"=>"explorer","google chrome"=>"chrome","microsoft edge"=>"msedge","kalkulator"=>"calculatorapp","calculator"=>"calculatorapp","visual studio code"=>"code","vs code"=>"code",_=>value};
        if(value.Length is <1 or >48)return "";
        foreach(char c in value)if(!(c>='a'&&c<='z'||c>='0'&&c<='9'||c is '-' or '_'))return "";
        if(value is "semua" or "all" or "ini" or "aktif" or "jendela" or "window" or "capri" or "satou" or "satou-desktop" or "system" or "dwm" or "winlogon" or "csrss" or "lsass" or "services" or "sihost" or "shellexperiencehost" or "startmenuexperiencehost" or "searchhost" or "applicationframehost" or "lockapp" or "securityhealthsystray" or "taskmgr")return "";
        return value;
    }
    internal static bool TryWire(string? wire)
    {
        if(wire is "possess-list" or "possess-active" or "possess-previous")return true;
        if(wire==null)return false;
        if(wire.StartsWith("possess-app:",StringComparison.Ordinal))
        {string name=wire[12..];return name.Length>0 && Normalize(name)==name;}
        if(wire.StartsWith("possess-index:",StringComparison.Ordinal))
        {string raw=wire[14..];return raw.Length is >=1 and <=2 && int.TryParse(raw,NumberStyles.None,CultureInfo.InvariantCulture,out int n)&&n>=1&&n<=MaxCandidates;}
        return false;
    }
    internal static bool TryParse(string? text,out string wire)
    {
        wire="";
        if(string.IsNullOrWhiteSpace(text)||text.Length>160)return false;
        foreach(char c in text)if(char.IsControl(c))return false;
        string value=text.Trim().ToLowerInvariant();
        if(value.StartsWith("/avatar possess-",StringComparison.Ordinal))
        {wire=value[8..];return TryWire(wire);}
        if(!value.StartsWith("capri,",StringComparison.Ordinal)&&!value.StartsWith("capri ",StringComparison.Ordinal))return false;
        value=value[6..].Trim().TrimEnd('.').Trim();
        if(value is "rasuki jendela aktif" or "rasuki foreground"){wire="possess-active";return true;}
        if(value is "kembali ke jendela sebelumnya" or "pindah ke jendela sebelumnya"){wire="possess-previous";return true;}
        foreach(string prefix in new[]{"pindah ke aplikasi ","pindah ke jendela ","pindah ke ","transfer ke "})
        {
            if(!value.StartsWith(prefix,StringComparison.Ordinal))continue;
            string transferApp=Normalize(value[prefix.Length..]);
            if(transferApp.Length==0 || transferApp is "body" or "face" or "mode" or "sebelumnya")return false;
            wire="possess-app:"+transferApp;return true;
        }
        if(value is "daftar jendela" or "daftar target possession"){wire="possess-list";return true;}
        if(!value.StartsWith("rasuki ",StringComparison.Ordinal))return false;
        string target=value[7..].Trim();
        if(target.StartsWith("nomor ",StringComparison.Ordinal))
        {wire="possess-index:"+target[6..];return TryWire(wire);}
        string app=Normalize(target);
        if(app.Length==0)return false;
        wire="possess-app:"+app;return true;
    }
    internal static int[] Matches(CapriAceWindow[] windows,string app)
    {
        var indices=new List<int>();
        for(int i=0;i<windows.Length;i++)if(windows[i].App==app)indices.Add(i);
        return indices.ToArray();
    }
    internal static string Resolution(bool complete,int matches)
    {
        if(!complete)return "INCOMPLETE";
        return matches switch {0=>"MISSING",1=>"UNIQUE",_=>"MULTIPLE"};
    }
    internal static bool Same(CapriAceWindow expected,CapriAceWindow current)=>
        expected.Handle!=IntPtr.Zero && expected.Handle==current.Handle && expected.Pid!=0 && expected.Pid==current.Pid &&
        expected.Thread!=0 && expected.Thread==current.Thread && expected.App==current.App;
    internal static bool ListFresh(long now,long at)=>at>=0 && now>=at && now-at<ListLifetimeMs;
}
