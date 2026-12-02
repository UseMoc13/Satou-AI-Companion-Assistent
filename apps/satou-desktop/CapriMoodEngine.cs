using System;
using System.Globalization;

namespace Satou.Desktop;

// Session-only simulated presentation state. No authorization or model inputs.
internal enum CapriMood { Calm, Happy, Playful, Curious, Focused, Sleepy }
internal sealed class CapriMoodEngine
{
    internal const int MaxWeight=100, EventBoost=40, DecayMs=2000, CooldownMs=3000;
    private readonly int[] weights=new int[6];
    private long lastDecay=-1,lastEvent=-1;
    internal bool Enabled {get;private set;}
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
    // Only explicit synthetic preview events in AIE-05A. Real event adapters
    // must be reviewed separately and never use untrusted model/tool text.
    internal bool Preview(CapriMood mood,long now)
    {
        if(!Enabled || now<0 || !Enum.IsDefined(mood) || mood==CapriMood.Calm ||
            now<lastDecay || (lastEvent>=0 && now-lastEvent<CooldownMs)) return false;
        Tick(now);
        int i=(int)mood;
        weights[i]=Math.Min(MaxWeight,weights[i]+EventBoost);
        lastEvent=now;
        return true;
    }
    internal string Snapshot()
    {
        if(!Enabled) return "OFF · simulasi mood sesi.";
        return $"Simulasi lokal: {Dominant}\r\nCalm={Weight(CapriMood.Calm)} · Happy={Weight(CapriMood.Happy)} · Playful={Weight(CapriMood.Playful)}\r\nCurious={Weight(CapriMood.Curious)} · Focused={Weight(CapriMood.Focused)} · Sleepy={Weight(CapriMood.Sleepy)}";
    }
}
