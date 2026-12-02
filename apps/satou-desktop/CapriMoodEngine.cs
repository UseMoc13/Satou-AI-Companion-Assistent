using System;
using System.Globalization;
using System.IO;
using System.Text;

namespace Satou.Desktop;

// Session-only simulated presentation state. No authorization or model inputs.
internal enum CapriMood { Calm, Happy, Playful, Curious, Focused, Sleepy }
internal enum CapriMoodEvent { AcceptedPat, AcceptedRub, RecordingStarted, ProcessingStarted }
// Persist preferences only, never current weights, event counters or timestamps.
internal readonly record struct CapriMoodTuning(bool StartupEnabled,bool AmbientEnabled,int Sensitivity,
    int DecayIntervalMs,int EventCooldownMs,int PatBoost,int RubBoost,int RecordingBoost,int ProcessingBoost)
{
    internal static CapriMoodTuning Default => new(false,true,100,2000,3000,40,40,30,30);
    internal bool Valid => Sensitivity is >=50 and <=200 && DecayIntervalMs is >=500 and <=10000 &&
        EventCooldownMs is >=1000 and <=10000 && PatBoost is >=0 and <=100 &&
        RubBoost is >=0 and <=100 && RecordingBoost is >=0 and <=100 && ProcessingBoost is >=0 and <=100;
    internal int Scale(int boost) => Math.Clamp((boost*Sensitivity+50)/100,0,100);
    internal string Format() => FormattableString.Invariant(
        $"{(StartupEnabled?1:0)},{(AmbientEnabled?1:0)},{Sensitivity},{DecayIntervalMs},{EventCooldownMs},{PatBoost},{RubBoost},{RecordingBoost},{ProcessingBoost}");
    internal static bool TryParse(string text,out CapriMoodTuning tuning)
    {
        tuning=Default;
        if(text.Length is <1 or >96) return false;
        var p=text.Split(',');
        if(p.Length!=9 || p[0] is not ("0" or "1") || p[1] is not ("0" or "1")) return false;
        var values=new int[7];
        for(int i=0;i<values.Length;i++)
            if(!int.TryParse(p[i+2],NumberStyles.None,CultureInfo.InvariantCulture,out values[i])) return false;
        var parsed=new CapriMoodTuning(p[0]=="1",p[1]=="1",values[0],values[1],values[2],values[3],values[4],values[5],values[6]);
        if(!parsed.Valid) return false;
        tuning=parsed; return true;
    }
    internal static string PathFor(string root) => Path.Combine(root,"workspace","avatar","capri-mood-v1.txt");
    internal static CapriMoodTuning Load(string? root)
    {
        if(string.IsNullOrWhiteSpace(root)) return Default;
        try
        {
            string path=PathFor(root);
            if(!CapriHeadPatPreferences.SafePath(path)) return Default;
            using var stream=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read);
            if(stream.Length is <1 or >96) return Default;
            var bytes=new byte[(int)stream.Length];
            stream.ReadExactly(bytes);
            return TryParse(Encoding.ASCII.GetString(bytes),out var parsed)?parsed:Default;
        }
        catch(Exception ex) when(ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
        { return Default; }
    }
    internal static bool Save(string? root,CapriMoodTuning tuning) =>
        !string.IsNullOrWhiteSpace(root) && tuning.Valid && CapriHeadPatPreferences.SaveText(PathFor(root),tuning.Format());
}
internal sealed class CapriMoodEngine
{
    internal const int MaxWeight=100, EventBoost=40, DecayMs=2000, CooldownMs=3000;
    private readonly int[] weights=new int[6];
    private long lastDecay=-1,lastEvent=-1;
    internal bool Enabled {get;private set;}
    internal CapriMoodTuning Tuning {get;private set;}=CapriMoodTuning.Default;
    internal bool AmbientInfluence => Enabled && Tuning.AmbientEnabled;
    internal int LocalEventCount {get;private set;}
    internal CapriMoodEvent? LastLocalEvent {get;private set;}
    internal int Weight(CapriMood mood) => Enum.IsDefined(mood) ?
        (mood==CapriMood.Calm ? 20 : weights[(int)mood]) : 0;
    internal CapriMood Dominant
    {
        get
        {
            CapriMood best=CapriMood.Calm;
            for(int i=1;i<weights.Length;i++)
                if(weights[i]>Weight(best)) best=(CapriMood)i;
            return best;
        }
    }
    // Session identity is independent of HWND visibility, selected Settings
    // page, pose, overlay occlusion and pending character-switch requests.
    internal static bool SessionActive(bool companion,bool capriPack,bool capriCharacter,bool closing) =>
        companion && capriPack && capriCharacter && !closing;
    internal void ReconcileSession(bool active,long now)
    {
        if(!active) SetEnabled(false,now);
        else Tick(now);
    }
    private bool CanConfigure(CapriMoodTuning tuning,long now) =>
        tuning.Valid && now>=0 && now>=lastDecay && now>=lastEvent;

    // UI thread only: validate before touching disk, then apply exactly the
    // persisted tuning. No partial runtime update on a failed local write.
    internal string SaveConfiguration(string? root,CapriMoodTuning tuning,long now)
    {
        if(!CanConfigure(tuning,now)) return "INVALID";
        if(!CapriMoodTuning.Save(root,tuning)) return "SAVE_FAILED";
        return Configure(tuning,now) ? "SAVED" : "INVALID";
    }
    internal bool Configure(CapriMoodTuning tuning,long now)
    {
        if(!CanConfigure(tuning,now)) return false;
        Tick(now);
        if(Tuning.DecayIntervalMs!=tuning.DecayIntervalMs) lastDecay=now;
        Tuning=tuning;
        return true;
    }
    // Startup preference is applied only by the new avatar session constructor.
    internal void Initialize(CapriMoodTuning tuning,bool active,long now)
    {
        if(!Configure(tuning,now)) return;
        SetEnabled(active && tuning.StartupEnabled,now);
    }
    internal void SetEnabled(bool enabled,long now)
    {
        if(Enabled==enabled) return;
        Enabled=enabled;
        Reset(now);
    }
    internal void Reset(long now)
    {
        Array.Clear(weights);
        lastDecay=Math.Max(0,now);
        lastEvent=-1;
        LocalEventCount=0;
        LastLocalEvent=null;
    }
    internal void Tick(long now)
    {
        if(!Enabled || now<0) return;
        if(lastDecay<0) { lastDecay=now; return; }
        if(now<lastDecay) return;
        long steps=(now-lastDecay)/Tuning.DecayIntervalMs;
        if(steps==0) return;
        int loss=(int)Math.Min(MaxWeight,steps);
        for(int i=1;i<weights.Length;i++) weights[i]=Math.Max(0,weights[i]-loss);
        lastDecay+=steps*Tuning.DecayIntervalMs;
    }
    // Shared bounded cooldown: preview and trusted local events cannot stack
    // without limit. No model text, tool result or inferred user emotion.
    internal bool Preview(CapriMood mood,long now) => Boost(mood,EventBoost,now);
    internal static CapriMoodEvent? PhaseEvent(string previous,string next,bool ownPatVoice) =>
        ownPatVoice || previous==next ? null : next switch
        {
            "recording"=>CapriMoodEvent.RecordingStarted,
            "processing"=>CapriMoodEvent.ProcessingStarted,
            _=>null
        };
    internal bool ApplyLocal(CapriMoodEvent kind,long now)
    {
        var (mood,boost)=kind switch
        {
            CapriMoodEvent.AcceptedPat=>(CapriMood.Happy,Tuning.PatBoost),
            CapriMoodEvent.AcceptedRub=>(CapriMood.Playful,Tuning.RubBoost),
            CapriMoodEvent.RecordingStarted=>(CapriMood.Curious,Tuning.RecordingBoost),
            CapriMoodEvent.ProcessingStarted=>(CapriMood.Focused,Tuning.ProcessingBoost),
            _=>(CapriMood.Calm,0)
        };
        if(!Boost(mood,boost,now)) return false;
        LastLocalEvent=kind;
        if(LocalEventCount<int.MaxValue) LocalEventCount++;
        return true;
    }
    private bool Boost(CapriMood mood,int boost,long now)
    {
        if(!Enabled || now<0 || !Enum.IsDefined(mood) || mood==CapriMood.Calm ||
            boost<=0 || now<lastDecay || (lastEvent>=0 && now-lastEvent<Tuning.EventCooldownMs)) return false;
        Tick(now);
        int i=(int)mood;
        weights[i]=Math.Min(MaxWeight,weights[i]+Tuning.Scale(boost));
        lastEvent=now;
        return true;
    }
    // Invariant snapshot only; no native resource, voice or OS permission test.
    internal string LifecycleIssue(bool sessionActive)
    {
        if(!Tuning.Valid) return "invalid-tuning";
        if(Enabled && !sessionActive) return "inactive-session";
        if(weights[0]!=0) return "calm-storage";
        for(int i=1;i<weights.Length;i++)
            if(weights[i]<0 || weights[i]>MaxWeight) return "weight-bound";
        if(LocalEventCount<0 || (LocalEventCount==0)!=(LastLocalEvent==null) ||
            (LastLocalEvent.HasValue && !Enum.IsDefined(LastLocalEvent.Value))) return "event-counter";
        if(!Enabled)
        {
            if(LocalEventCount!=0 || lastEvent!=-1) return "off-event-state";
            for(int i=1;i<weights.Length;i++)
                if(weights[i]!=0) return "off-weight-state";
        }
        if(Enabled && lastDecay<0) return "missing-decay-clock";
        if(LocalEventCount>0 && lastEvent<0) return "missing-event-clock";
        return "";
    }
    internal string HealthSnapshot(bool sessionActive)
    {
        string issue=LifecycleIssue(sessionActive);
        return $"Mood lifecycle: {(issue.Length==0?"OK":issue)}\r\n"+
            $"Sesi={(sessionActive?"Capri":"inactive")} · Mood={(Enabled?"ON":"OFF")} · Startup={(Tuning.StartupEnabled?"ON":"OFF")}\r\n"+
            $"Ambient bias={(sessionActive && AmbientInfluence?"ON":"OFF")} · Tuning={(Tuning.Valid?"valid":"invalid")}\r\n"+
            $"Sensitivity={Tuning.Sensitivity}% · Decay={Tuning.DecayIntervalMs}ms · Cooldown={Tuning.EventCooldownMs}ms";
    }
    internal string Snapshot()
    {
        if(!Enabled) return "OFF · simulasi mood sesi.";
        return $"ON · Simulasi lokal: {Dominant}\r\nCalm={Weight(CapriMood.Calm)} · Happy={Weight(CapriMood.Happy)} · Playful={Weight(CapriMood.Playful)}\r\nCurious={Weight(CapriMood.Curious)} · Focused={Weight(CapriMood.Focused)} · Sleepy={Weight(CapriMood.Sleepy)}\r\nEvent lokal: {LocalEventCount} · terakhir: {LastLocalEvent?.ToString() ?? "-"}";
    }
}
