using System;
using System.Globalization;

namespace Satou.Desktop;

// Session-only simulated presentation state. No authorization or model inputs.
internal enum CapriMood { Calm, Happy, Playful, Curious, Focused, Sleepy }
internal enum CapriMoodEvent { AcceptedPat, AcceptedRub, RecordingStarted, ProcessingStarted }
internal sealed class CapriMoodEngine
{
    internal const int MaxWeight=100, EventBoost=40, DecayMs=2000, CooldownMs=3000;
    private readonly int[] weights=new int[6];
    private long lastDecay=-1,lastEvent=-1;
    internal bool Enabled {get;private set;}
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
        long steps=(now-lastDecay)/DecayMs;
        if(steps==0) return;
        int loss=(int)Math.Min(MaxWeight,steps);
        for(int i=1;i<weights.Length;i++) weights[i]=Math.Max(0,weights[i]-loss);
        lastDecay+=steps*DecayMs;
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
            CapriMoodEvent.AcceptedPat=>(CapriMood.Happy,40),
            CapriMoodEvent.AcceptedRub=>(CapriMood.Playful,40),
            CapriMoodEvent.RecordingStarted=>(CapriMood.Curious,30),
            CapriMoodEvent.ProcessingStarted=>(CapriMood.Focused,30),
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
            now<lastDecay || (lastEvent>=0 && now-lastEvent<CooldownMs)) return false;
        Tick(now);
        int i=(int)mood;
        weights[i]=Math.Min(MaxWeight,weights[i]+boost);
        lastEvent=now;
        return true;
    }
    internal string Snapshot()
    {
        if(!Enabled) return "OFF · simulasi mood sesi.";
        return $"ON · Simulasi lokal: {Dominant}\r\nCalm={Weight(CapriMood.Calm)} · Happy={Weight(CapriMood.Happy)} · Playful={Weight(CapriMood.Playful)}\r\nCurious={Weight(CapriMood.Curious)} · Focused={Weight(CapriMood.Focused)} · Sleepy={Weight(CapriMood.Sleepy)}\r\nEvent lokal: {LocalEventCount} · terakhir: {LastLocalEvent?.ToString() ?? "-"}";
    }
}
