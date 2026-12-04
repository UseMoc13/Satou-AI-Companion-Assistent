using System;
using System.IO;
using System.Globalization;
using System.Text;
namespace Satou.Desktop;

internal readonly record struct CapriLivingPreferences(bool Startup,bool Speech,bool Expression,int MinMinutes,int MaxMinutes)
{
    internal static CapriLivingPreferences Default=>new(true,false,false,10,30);
    internal static CapriLivingPreferences SafeOff=>new(false,false,false,10,30);
    internal bool Valid=>MinMinutes is >=3 and <=60 && MaxMinutes>=MinMinutes && MaxMinutes<=120;
    internal string Format()=>FormattableString.Invariant($"{(Startup?1:0)},{(Speech?1:0)},{(Expression?1:0)},{MinMinutes},{MaxMinutes}");
    internal static bool TryParse(string? value,out CapriLivingPreferences p)
    {
        p=SafeOff;
        if(value==null || value.Length>32)return false;
        var v=value.Split(',');
        if(v.Length!=5 || v[0] is not ("0" or "1") || v[1] is not ("0" or "1") ||
            v[2] is not ("0" or "1") ||
            !int.TryParse(v[3],NumberStyles.None,CultureInfo.InvariantCulture,out int min) ||
            !int.TryParse(v[4],NumberStyles.None,CultureInfo.InvariantCulture,out int max))return false;
        var next=new CapriLivingPreferences(v[0]=="1",v[1]=="1",v[2]=="1",min,max);
        if(!next.Valid)return false;p=next;return true;
    }
    internal static string PathFor(string root)=>Path.Combine(root,"workspace","avatar","capri-living-v1.txt");
    internal static CapriLivingPreferences Load(string? root)
    {
        if(string.IsNullOrWhiteSpace(root))return SafeOff;
        try
        {
            string path=PathFor(root);
            if(!CapriHeadPatPreferences.SafePath(path))return SafeOff;
            using var stream=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read);
            if(stream.Length is <1 or >32)return SafeOff;
            var bytes=new byte[(int)stream.Length];stream.ReadExactly(bytes);
            return TryParse(Encoding.ASCII.GetString(bytes),out var value)?value:SafeOff;
        }
        catch(FileNotFoundException){return Default;}
        catch(DirectoryNotFoundException){return Default;}
        catch(Exception ex) when(ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
        {return SafeOff;}
    }
    internal static bool Save(string? root,CapriLivingPreferences p)=>
        !string.IsNullOrWhiteSpace(root) && p.Valid && CapriHeadPatPreferences.SaveText(PathFor(root),p.Format());
}
internal enum CapriLivingEvent { None, Startup, Speech, Expression }
internal sealed class CapriLivingSchedule
{
    private bool readySeen;
    private long startupAt=-1,startupEnd=-1,lastTick=-1;
    internal long DueAt {get;private set;}=-1;
    internal bool StartupPending=>startupAt>=0;
    internal string StartupState {get;private set;}="waiting-ready";
    // Call only after the session, explicit activity, mode and surface gates.
    // Startup already has a two-second ready settle; ambient events still
    // require native input quiet at both dispatch and playback.
    internal static bool InputAllows(bool startup,Func<bool> quiet)=>startup || quiet();
    internal static int AmbientIdleThresholdMs(int mischiefIdleSeconds)=>Math.Clamp(mischiefIdleSeconds,5,30)*1000;
    internal CapriLivingPreferences Preferences {get;private set;}=CapriLivingPreferences.SafeOff;
    internal void Configure(CapriLivingPreferences p)
    {
        Preferences=p.Valid?p:CapriLivingPreferences.SafeOff;DueAt=-1;
        if(!Preferences.Startup && StartupPending){startupAt=startupEnd=-1;StartupState="disabled";}
    }
    private static long Add(long now,long delay)=>now>long.MaxValue-delay?long.MaxValue:now+delay;
    internal void Ready(long now,bool capri)
    {
        if(readySeen || now<0)return;readySeen=true;
        if(capri && Preferences.Startup){startupAt=Add(now,2000);startupEnd=Add(now,90000);StartupState="pending";}
        else StartupState=capri?"disabled":"inactive-at-ready";
    }
    internal void Stop(){if(StartupPending)StartupState="stopped";startupAt=startupEnd=DueAt=-1;}
    internal CapriLivingEvent Tick(long now,bool active,bool eligible,bool expressionAvailable,int waitRoll,int kindRoll,bool speechAvailable=true)
    {
        if(now<0 || now<lastTick)return CapriLivingEvent.None;lastTick=now;
        if(!active){Stop();return CapriLivingEvent.None;}
        if(startupAt>=0 && now>=startupEnd){startupAt=startupEnd=-1;StartupState="expired";}
        if(startupAt>=0)
        {
            if(!eligible || now<startupAt)return CapriLivingEvent.None;
            startupAt=startupEnd=-1;DueAt=-1;StartupState="selected";return CapriLivingEvent.Startup;
        }
        bool speech=Preferences.Speech && speechAvailable,expression=Preferences.Expression && expressionAvailable;
        if(!eligible || (!speech && !expression)){DueAt=-1;return CapriLivingEvent.None;}
        if(DueAt<0)
        {
            long span=(Preferences.MaxMinutes-Preferences.MinMinutes)*60000L;
            DueAt=Add(now,Preferences.MinMinutes*60000L+Math.Clamp((long)waitRoll,0,span));
            return CapriLivingEvent.None;
        }
        if(now<DueAt)return CapriLivingEvent.None;
        DueAt=-1;return expression && (!speech || (kindRoll&1)==1)?CapriLivingEvent.Expression:CapriLivingEvent.Speech;
    }
    // Local clock only, no location, network, or persisted user schedule.
    internal static string StartupCue(int hour,int roll)
    {
        if(hour<0 || hour>23 || (roll&1)==1)
            return Cue(CapriLivingEvent.Startup,null,roll,"");
        return hour is >=5 and <11?"living-start-morning":
            hour is >=11 and <15?"living-start-afternoon":
            hour is >=15 and <19?"living-start-evening":"living-start-night";
    }
    internal static string Cue(CapriLivingEvent kind,CapriMood? mood,int roll,string previous)
    {
        string[] list=kind switch {
            CapriLivingEvent.Startup=>new[]{"living-start-a","living-start-b","living-start-c"},
            CapriLivingEvent.Speech when mood==CapriMood.Playful || mood==CapriMood.Happy=>new[]{
                "living-talk-odd-idea","living-talk-plot-twist","living-talk-small-win",
                "living-talk-soundtrack","living-talk-playful","living-talk-c","living-talk-e"},
            CapriLivingEvent.Speech when mood==CapriMood.Sleepy=>new[]{
                "living-talk-breather","living-talk-soundtrack","living-talk-small-win",
                "living-talk-sleepy","living-talk-b","living-talk-d"},
            CapriLivingEvent.Speech=>new[]{
                "living-talk-small-win","living-talk-curiosity","living-talk-plot-twist",
                "living-talk-breather","living-talk-a","living-talk-b","living-talk-c","living-talk-d","living-talk-e"},
            _=>Array.Empty<string>()};
        if(list.Length==0)return "";
        int i=(roll&int.MaxValue)%list.Length;return list[i]==previous?list[(i+1)%list.Length]:list[i];
    }
    internal static string Expression(CapriMood? mood,int roll,string previous)
    {
        string[] list=mood==CapriMood.Sleepy?new[]{"face-sleepy","face-blink"}:
            mood==CapriMood.Playful?new[]{"face-smug","face-wink","face-laugh"}:
            new[]{"face-smile","face-wink","face-blink"};
        int i=(roll&int.MaxValue)%list.Length;return list[i]==previous?list[(i+1)%list.Length]:list[i];
    }
}
